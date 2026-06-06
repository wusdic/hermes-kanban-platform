# 方案演进记录：从旧方案到新方案

> 本文档记录 Hermes Kanban 多项目自动编程平台的完整演进过程，每一步的决策、踩坑和解决思路。

---

## 时间线总览

| 日期 | 阶段 | 核心问题 |
|------|------|----------|
| 2026-05-30 | 平台搭建 | 基础架构 + dispatcher 验证 |
| 2026-05-31 | 手动测试 | 多角色任务链验证成功 |
| 2026-06-01 | Flask 集成 | app.py v1-v3 迭代 |
| 2026-06-06 AM | 首次完整测试 | Dev→QA workspace 丢失 |
| 2026-06-06 PM | 方案修复 | `dir:` workspace 解决工件传递 |

---

## 阶段 1：基础架构搭建（2026-05-30）

### 目标

验证 Hermes Kanban 多角色流水线的可行性。

### 做法

1. 创建全局脚手架脚本 `scaffold/init_project.sh`
2. 手动运行 `hermes kanban create` 创建任务链
3. 手动运行 `hermes kanban dispatch` 分派任务
4. 在 `proj-proj_4be81199` board 上测试

### 成果

- CEO→PM→Dev→QA 任务链验证成功
- dispatcher 能自动分派任务
- 任务间 parent 依赖关系正确

### 关键发现

- **必须用 `hermes chat --profile platform-ceo`**（不能用 `hermes kanban swarm`，swarm 只有 worker/verifier/synthesizer 三层）
- **`-t hermes-cli` 必须加**（不加则 kanban 工具不可用）

---

## 阶段 2：Flask 集成（2026-06-01）

### 目标

通过 Web 界面触发 CEO，减少手动操作。

### 做法

修改 `flask/app.py`，在 `/start` 接口中调用：

```bash
hermes chat --profile platform-ceo --skills kanban-orchestrator -t hermes-cli -s <dir> -q --board <board>
```

### app.py v1 问题

**问题**：CEO 创建的任务没有 `--board` 参数，导致任务创建在错误的 board 上。

**原因**：`-q` 模式下 `--board` 不持久化，每次 `hermes chat` 调用是独立进程。

**修复**：在 prompt 中明确指定 `--board <board_name>`，要求 CEO 所有命令都带上。

### app.py v2 问题

**问题**：单独调用 `hermes kanban boards create <board>`，然后 board switch 不生效。

**修复**：去掉单独的 board create，改用 `hermes kanban create --board <board>` 隐式创建。

### app.py v3（最终版本）

核心修改：在 prompt 中显式指定 `--board`，并加上 `--workspace dir:` 参数。

```python
f"PM 任务：hermes kanban create \"PM: xxx\" --assignee pm --board {board_name} --workspace dir:{base_dir}/pm\n"
f"Dev 任务：hermes kanban create \"Dev: xxx\" --assignee dev --board {board_name} --workspace dir:{base_dir}/dev\n"
f"QA 任务：hermes kanban create \"QA: xxx\" --assignee qa --board {board_name} --workspace dir:{base_dir}/qa\n"
```

---

## 阶段 3：首次完整测试（test-ceo-v3，2026-06-06 AM）

### 测试目标

验证 PM→Dev→QA 完整流水线，包括工件传递。

### 测试结果

| 角色 | 状态 | 问题 |
|------|------|------|
| PM | ✅ done | - |
| Dev | ✅ done | - |
| QA | ❌ blocked | 源码不存在 |

### 根因分析

QA 的 summary 日志：
```
dev's source code and PRD no longer exist on disk (workspaces/t_907d0dbe and t_0fe221be have been cleaned up).
Cannot QA-test code that isn't there.
```

**问题**：默认 `scratch` workspace 在任务完成后被清理，Dev 的产出无法传递给 QA。

### 旧方案（失败）

| 方案 | 尝试 | 结果 |
|------|------|------|
| A. `worktree` | git worktree 分支 | 过于复杂，放弃 |
| B. 禁止 GC | 不触发 kanban gc | workspace 仍被清理 |
| C. 手动 mv | 任务结束后手动移动 | 不可靠 |

---

## 阶段 4：方案修复（2026-06-06 PM）

### 新方案：`dir:<项目目录>/<role>`

**核心思路**：每个角色使用固定的项目目录作为 workspace，任务结束后文件仍在。

### 原理

`--workspace dir:<path>` 参数让任务的工作目录指向指定路径，而不是 Kanban 默认的 `workspaces/<task-id>/`。

```
# 旧方式（scratch）
Dev workspace: workspaces/t_xxx/  →  任务结束后被清理

# 新方式（dir）
Dev workspace: ~/hermes-projects/my-project/dev/  →  任务结束后仍在
```

### 修改内容

**flask/app.py**（唯一的代码改动）：

```diff
- f"   示例：hermes kanban create \"PM: xxx\" --assignee pm --board {board_name}\n"
+ f"   PM 任务：hermes kanban create \"PM: xxx\" --assignee pm --board {board_name} --workspace dir:{base_dir}/pm\n"
+ f"   Dev 任务：hermes kanban create \"Dev: xxx\" --assignee dev --board {board_name} --workspace dir:{base_dir}/dev\n"
+ f"   QA 任务：hermes kanban create \"QA: xxx\" --assignee qa --board {board_name} --workspace dir:{base_dir}/qa\n"
```

### 测试验证（test-dir-workspace）

| 指标 | 结果 |
|------|------|
| PM workspace 持久化 | ✅ `/test-dir-workspace/pm/` |
| Dev workspace 持久化 | ✅ `/test-dir-workspace/dev/`（calculator.py、cli.py、tests/） |
| QA workspace 持久化 | ✅ `/test-dir-workspace/qa/`（test_qa_acceptance.py） |
| Dev→QA 工件传递 | ✅ QA 成功读取 dev/calculator.py |
| QA 发现真实缺陷 | ✅ 2 个（asin/acos 角度转换 + TypeError） |
| QA→Dev 反馈闭环 | ✅ QA 自动创建新 Dev 任务修复缺陷 |
| 缺陷修复任务 workspace | ✅ 仍使用 `dir:`，复用同一 dev/ 目录 |

---

## 关键决策记录

### 决策 1：用 `hermes chat --profile` 而非 `hermes kanban swarm`

**选项**：
- `hermes kanban swarm`：官方多角色方案，但只有 worker/verifier/synthesizer 三层
- `hermes chat --profile platform-ceo`：自定义多角色，通过 kanban create 分配

**选择**：platform-ceo

**理由**：PDF 方案要求 5 角色（CEO/PM/Dev/QA/Operator），swarm 无法满足。

### 决策 2：`--board` 参数不持久化的处理

**问题**：`-q` 模式下每次 `hermes chat` 是独立进程，`boards switch` 不持久化。

**选项**：
- A. 每次 prompt 显式指定 `--board`
- B. 改用交互模式（保留 session）
- C. 修改全局配置

**选择**：A（prompt 显式指定）

**理由**：Flask 是无状态的，session 模式不适用。方案 A 最简单。

### 决策 3：workspace 持久化方案

**选项**：
- A. `scratch`（默认）：任务结束后清理
- B. `worktree`：git worktree 分支，代码进 git 历史
- C. `dir:<path>`：指定固定目录

**选择**：C（`dir:<path>`）

**理由**：
- 比 worktree 简单（无需 git 操作）
- 比 scratch 可靠（代码不过期）
- 任务并发时可以用子目录隔离

### 决策 4：dispatcher 不自动轮询的处理

**问题**：dispatcher 运行但不分派新 board 的任务。

**选项**：
- A. 接受现状，手动运行 `hermes kanban dispatch`
- B. 启动独立的 dispatcher daemon
- C. 在 Flask `/start` 接口中同步调用 dispatch

**选择**：A（接受现状）

**理由**：手动 dispatch 成本低，改进方案需要更多测试。

---

## 旧方案 vs 新方案对比

| 维度 | 旧方案（scratch） | 新方案（dir） |
|------|------------------|--------------|
| workspace 类型 | `scratch`（临时） | `dir:<项目目录>/<role>` |
| Dev 产出保留 | ❌ 任务结束即清理 | ✅ 永久保留在项目目录 |
| QA 可读取源码 | ❌ 源码不存在 | ✅ 始终可读 |
| 反馈闭环 | ❌ QA blocked | ✅ QA 自动创建修复任务 |
| git 版本化 | ❌ 无持久化 | ✅ 代码在项目目录，受 git 管理 |
| 架构复杂度 | 相同 | 相同（仅 prompt 多 2 行） |
| 维护成本 | 高（QA 一直 blocked） | 低（自我改进循环正常） |

---

## 踩坑汇总

| 坑 | 现象 | 根因 | 解决 |
|----|------|------|------|
| `--board` 不持久化 | 任务创建在错误 board | `-q` 独立进程 | prompt 显式指定 |
| `-t hermes-cli` 缺失 | kanban 工具不可用 | 忘了加参数 | 始终加 `-t hermes-cli` |
| scratch workspace 清理 | QA 报源码不存在 | 任务结束自动清理 | 改用 `dir:` workspace |
| boards create 单独调用 | board switch 不生效 | 操作顺序问题 | 去掉，用 create --board 隐式创建 |
| dispatcher 不分派新 board | Spawned: 0 | dispatcher 绑定旧 board | app.py 中同步调用 dispatch |
| parent auto-promotion 失效 | PM done 后 Dev 仍 todo | Kanban auto-promotion 有时延/不触发 | 显式调用 `hermes kanban promote` |
| Dev 迭代耗尽（90/90）| Dev blocked | 完整系统开发需更多迭代 | Dev 任务加 `--goal --goal-max-turns 300` |
| Dev 任务太模糊 | 迭代浪费在调试上 | prompt 没有具体分步指令 | 重写 dev_task_body 为具体步骤 |
| 前端显示"启动"但无状态 | 用户不知道任务创建进度 | `/start` 立即返回 | 前端轮询 `/api/status/<project>` |

---

## v0.4 修复（2026-06-06）

### 核心修复
- `app.py`: CEO prompt 重写，9 个 step 明确顺序
  - Step 3: `kanban create --json`，要求 CEO 记下输出的 task ID
  - Step 4: `kanban promote <PM任务ID>`
  - Step 5: `kanban create --parent $PM_TASK --goal --goal-max-turns 300 --body <dev_task_body>`
  - Step 6: `kanban promote <Dev任务ID>`
  - Step 7: QA 任务（独立，不带 --parent，让 QA 自己判断）
  - Step 8: `kanban dispatch`
  - Step 9: 生成 proposal.md
- `app.py`: CEO 任务结束后 `subprocess.run(["hermes", "kanban", "dispatch"])` 作为兜底
- `dev_task_body`: 新增具体分步指令（Step 1-5，每步有验收标准）
- `qa_task_body`: 新增验收内容和测试命令
- `index.html`: 移除"手动运行 dispatch"提示，改为 `pollStatus()` 轮询真实状态

### 问题诊断（docs/04-AUTO_CHAIN_DIAGNOSIS.md）
- 10 个问题完整记录（0-10 号）
- 优先级：🔴3个阻断 + 🟠3个高 + 🟡4个中
- 根因分析和修复方案

