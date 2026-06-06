# 自动化链条问题诊断与修复

## 问题 0：CEO 不知道 --parent 正确用法

**严重程度**：🔴 阻断  
**发现时间**：2026-06-06 项目测试

### 现象
CEO 创建任务时，Dev 任务的 `--parent t_8a7cbfc3` 写的是 PM 任务的 ID，但 **Dev 仍然是 `todo` 状态**，不会自动升级为 `ready`。

### 根因
CEO 用 `-q` 模式调用 `hermes kanban create` 时，创建的是 **独立任务**（不在任何 board 上），`--parent` 参数可能不被识别。

### CEO 原命令（错误）
```
hermes kanban --board project_1780702442019 create "Dev: ..." \
  --parent t_8a7cbfc3    # ❌ 这个 parent 不在 board 上
```

### 正确做法
**先创建 board，再在 board 上创建任务**：

```bash
# 1. 创建 board（board 名作为 slug）
hermes kanban boards create project_1780702442019

# 2. 切换到该 board
hermes kanban boards switch project_1780702442019

# 3. 在当前 board 上创建任务（--parent 引用同 board 上的任务 ID）
hermes kanban create "PM: ..." --assignee pm --workspace dir:...
hermes kanban create "Dev: ..." --assignee dev --parent t_8a7cbfc3 --workspace dir:...
```

### 修复 app.py prompt
当前 app.py 的 prompt 让 CEO 用 `--board project_xxx create`，这是错的。改为先 `boards create`，再在 board 内用 `create --parent`。

---

## 问题 1：PM→Dev 自动升级不生效

**严重程度**：🔴 阻断  
**发现时间**：2026-06-06 项目测试

### 现象
- PM 任务 `t_8a7cbfc3` 标记为 `done`
- Dev 任务 `t_d76a6896` 仍停留在 `todo`，**没有自动升级为 `ready`**
- 必须手动执行 `hermes kanban dispatch` 才能让 Dev 变成 `running`

### 根因分析
1. CEO 创建任务时 `--parent` 参数可能无效（见问题 0）
2. 或者即使 parent 正确，`kanban-worker` profile 的 `--parent-gating` 没有配置
3. Dispatcher 不自动 promotion——它只负责 spawn running 状态的任务

### 正确的任务升级链
```
PM(todo) → PM(ready) → PM(running) → PM(done)
                                              ↓ 自动
Dev(todo) → Dev(ready) → Dev(running) → Dev(done)
                                              ↓ 自动
QA(todo) → QA(ready) → QA(running) → QA(done)
```

### 手动验证
```bash
# PM 完成后，Dev 还是 todo，手动 promote
hermes kanban promote t_d76a6896

# 然后 dispatch
hermes kanban dispatch
```

### 修复方案
需要在 CEO 的 prompt 中**显式**promote 任务，而不是依赖自动 parent gating：
```
PM 任务创建后，立即执行 hermes kanban promote <pm_task_id>
Dev 任务创建时带 --parent <pm_task_id>，等 PM done 后执行 hermes kanban promote <dev_task_id>
```

---

## 问题 2：Dev 迭代次数耗尽（90/90）导致 blocked

**严重程度**：🟠 高  
**发现时间**：2026-06-06 项目测试

### 现象
- Dev 任务跑了 2 次 run，每次都在 90 次迭代后超时
- `Iteration budget exhausted (90/90)` — task could not complete within the allowed iterations
- 第二次 run 同样耗尽，任务被 `blocked`

### 根因
- 迭代上限 90 次对于**完整前后端系统开发不够用**
- Dev 的任务是"实现完整系统"，但它在不断调试推荐算法和修复 bug
- Hermes 的 iteration 限制太严格

### 解决方向
1. **增加迭代上限**：修改 dispatcher 的 max_iterations 配置（如果可以）
2. **拆分任务**：把 Dev 拆成 Dev1（后端）、Dev2（前端），每个任务迭代次数独立
3. **优化 prompt**：让 Dev 聚焦于快速产出 MVP，不要深入调试细节

### 当前 iteration 配置（未知）
```bash
# 查找配置位置
hermes config show
cat ~/.hermes/config.yml
```

---

## 问题 3：dispatch 不自动触发（需手动执行）

**严重程度**：🟠 高  
**发现时间**：2026-06-06 项目测试

### 现象
- CEO 创建任务后，需要手动执行 `hermes kanban dispatch` 才能让任务进入 running
- 这是一个**完全阻断自动化**的问题

### 根因
Gateway 的 dispatcher 是独立进程，CEO 创建任务后 dispatcher 不会自动感知并 spawn。

### 解决方向
在 Flask `/start` 接口中，CEO 创建任务后**同步调用 dispatch**：

```python
# 在 subprocess.Popen(cmd) 之后，加一段等待和 dispatch
import time
time.sleep(5)  # 等待 CEO 创建完任务

# 然后调用 dispatch
subprocess.run(["hermes", "kanban", "dispatch"], timeout=30)
```

或者在 app.py 中让 CEO prompt 包含 dispatch 指令。

---

## 问题 4：Gateway dispatcher 未自动运行

**严重程度**：🟠 高  
**发现时间**：历史积累

### 现象
- ⚠️ 注意： 目前没有 gateway 在运行，任务会停在 ready 直到启动 gateway
- 需要手动 `hermes gateway start`

### 解决方向
Flask app.py 启动时检查 gateway 状态，如未运行则提示用户：
```python
result = subprocess.run(["hermes", "gateway", "status"], capture_output=True)
if "running" not in result.stdout.lower():
    # 提示或自动启动
    subprocess.Popen(["hermes", "gateway", "start"])
```

---

## 问题 5：PM→Dev parent gating 依赖配置

**严重程度**：🟡 中  
**发现时间**：历史积累

### 根因
Kanban 的 parent-child 依赖**默认不自动触发升级**。只有在满足以下条件时才会自动 promotion：
- parent 任务状态变为 done
- child 任务的 `status: todo` 且有 `parents: [parent_id]`
- dispatcher 的 `auto-promote` 功能开启（如果存在）

### 验证方法
```bash
hermes kanban show <child_task_id> | grep -A3 "promoted"
```

---

## 问题 6：Dev→QA workspace 工件传递未验证

**严重程度**：🟡 中  
**发现时间**：历史积累

### 现象
- Dev 在 `dir:.../dev/` 写代码
- QA 在 `dir:.../qa/` 工作
- QA 需要能读取 `../dev/` 的产出物

### 当前 app.py prompt（QA 任务描述）
```
QA: 对济南中考志愿推荐系统进行验收测试。
前置条件：Dev 任务 t_d76a6896 已完成
```

**问题**：没有告诉 QA 去哪里找代码！

### 修复
在 QA 任务描述中明确指定代码位置：
```
前置条件：Dev 任务 t_d76a6896 已完成
代码位置：/home/zcxx/hermes-projects/project_1780702442019/dev/
验收报告输出：/home/zcxx/hermes-projects/project_1780702442019/openspec/QA_REPORT.md
```

---

## 问题 7：Dev 任务内容不具体导致迭代浪费

**严重程度**：🟡 中  
**发现时间**：2026-06-06 项目测试

### 现象
Dev 花了大量时间：
- 调试推荐算法（多次修改 recommender.py）
- 调查数据库 schema
- 写临时 inspect 脚本

### 根因
Dev 的任务描述是**模糊的高层目标**，不是**具体的分步指令**。

### 当前（模糊）
```
基于 PRD.md 开发济南中考志愿推荐系统。
1. 读取 PRD.md，理解产品需求
2. 创建项目结构（前端+后端）
3. 实现核心功能
...
```

### 应该改为（具体）
```
开发任务（请按顺序执行，每步完成后标记 done）：
1. 创建 Flask 项目结构：backend/server.py, frontend/index.html
2. 实现 POST /api/recommend 接口（调用 backend/recommender.py）
3. 验证：curl localhost:8765/api/health 返回 {"ok":true}
4. 实现 GET /api/districts 接口
5. 写简单前端 index.html，只有一个表单：分数+排名 → 推荐学校
...
```

---

## 问题 8：Dev 没有阶段性 checkpoint

**严重程度**：🟡 中  
**发现时间**：2026-06-06 项目测试

### 现象
Dev 从 07:39 跑到 08:15，将近 36 分钟，一直在运行但没有任何 checkpoint 输出。

### 根因
Dev 的 prompt 中没有要求它**定期报告进度**或**创建阶段性里程碑**。

### 修复
在 Dev prompt 中要求：
```
每完成一个接口，输出：✅ 已完成：<接口名>
每写完一个文件，输出：📝 已写文件：<文件路径>
如果遇到问题无法继续，输出：⚠️ 卡住：<问题描述> 并停止
```

---

## 问题 9：Flask /start 接口返回太快

**严重程度**：🟢 低  
**发现时间**：2026-06-06 项目测试

### 现象
`/start` 返回 `"task_id": "project_xxx"` 后立即返回，但 CEO 实际还在执行。

### 影响
前端显示"项目已启动"但实际任务链还没创建完。

### 修复
让 `/start` 等待 CEO 完成，或者使用 SSE/WebSocket 实时推送状态。

---

## 问题 10：board name = project name 可能冲突

**严重程度**：🟢 低  
**发现时间**：历史积累

### 现象
Board slug 直接用 `project_1780702442019`（时间戳），不友好。

### 影响
用户看 board list 时看不到有意义的名字。

### 修复
让项目名作为 board 显示名，但 slug 用 sanitized 版本：
```python
board_slug = re.sub(r'[^a-z0-9]', '-', project_name.lower())
```

---

## 修复优先级

| # | 问题 | 严重度 | 修复方式 |
|---|------|--------|---------|
| 0 | CEO --parent 用法错误 | 🔴阻断 | 修 app.py prompt |
| 1 | PM→Dev 自动升级不生效 | 🔴阻断 | app.py + 手动 promote |
| 3 | dispatch 不自动触发 | 🔴阻断 | app.py 中同步调用 dispatch |
| 2 | Dev 迭代耗尽 | 🟠高 | 拆分任务 + 优化 prompt |
| 4 | Gateway 未自动运行 | 🟠高 | app.py 启动时检查 |
| 6 | QA 不知道代码位置 | 🟡中 | 修 QA prompt |
| 7 | Dev 任务不具体 | 🟡中 | 修 Dev prompt |
| 8 | Dev 无 checkpoint | 🟡中 | 修 Dev prompt |
| 5 | parent gating 依赖 | 🟡中 | 观察修复后是否改善 |
| 9 | /start 返回太快 | 🟢低 | 优化前端 UX |
| 10 | board name 不友好 | 🟢低 | sanitized slug |
