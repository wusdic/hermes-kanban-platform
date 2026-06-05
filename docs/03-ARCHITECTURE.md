# Hermes Kanban 多项目自动编程平台 — 架构设计

---

## 1. 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户/浏览器                               │
│                    http://localhost:8080                        │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP POST /start
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Flask Web 服务                             │
│  app.py: /start 接口                                            │
│  1. 创建项目目录 + USER_IDEA.md                                 │
│  2. 注册到全局项目表（projects.json）                            │
│  3. 启动 CEO Agent（subprocess.Popen）                          │
└────────────────────────────┬────────────────────────────────────┘
                             │ hermes chat --profile platform-ceo
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Hermes CEO Agent                              │
│  - 读取 USER_IDEA.md                                            │
│  - 读取 SOUL.md（人格规范）                                      │
│  - 调用 hermes kanban create 创建任务链                          │
│    （每个任务带 --board 和 --workspace dir: 参数）               │
│  - 生成 openspec/proposal.md                                     │
└────────────────────────────┬────────────────────────────────────┘
                             │ kanban create
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Hermes Kanban Store                          │
│  SQLite: ~/.hermes/kanban/boards/<board>/kanban.db             │
│  任务状态机: todo → ready → running → done/blocked               │
│  dispatcher: 读取 ready 状态任务，spawn worker 进程              │
└────────────────────────────┬────────────────────────────────────┘
                             │ hermes kanban dispatch
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                 各角色 Worker（独立进程）                        │
│                                                                  │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐  │
│  │   CEO    │───▶│   PM     │───▶│   Dev    │───▶│   QA     │  │
│  │  (todo)  │    │ (todo)   │    │ (todo)   │    │  (todo)  │  │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘  │
│       │              │                │                │        │
│       ▼              ▼                ▼                ▼        │
│  proposal.md      PRD.md        代码（.py）      TEST_REPORT.md  │
│                                                                  │
│  workspace:      workspace:      workspace:       workspace:       │
│  dir:<proj>/pm  dir:<proj>/pm  dir:<proj>/dev  dir:<proj>/qa    │
└─────────────────────────────────────────────────────────────────┘
                             │
                             ▼（QA 发现缺陷时）
              ┌──────────────────────────────────┐
              │     自我改进循环                  │
              │  QA → 新 Dev 任务（修复缺陷）     │
              │  → 新 QA 任务（复测）             │
              │  → 循环直到通过                   │
              └──────────────────────────────────┘
```

---

## 2. 核心组件

### 2.1 Flask Web 服务（app.py）

**职责**：
- 提供 Web 界面（`/`）
- 提供 `/start` 接口创建项目
- 管理全局项目注册表（`projects.json`）

**关键逻辑**：

```python
# 1. 创建项目目录
base_dir = f"~/hermes-projects/{project_name}"
os.makedirs(f"{base_dir}/pm", exist_ok=True)
os.makedirs(f"{base_dir}/dev", exist_ok=True)
os.makedirs(f"{base_dir}/qa", exist_ok=True)

# 2. 写 USER_IDEA.md
with open(f"{base_dir}/USER_IDEA.md", "w") as f:
    f.write(idea)

# 3. 启动 CEO Agent
cmd = [
    "hermes", "chat",
    "--profile", "platform-ceo",
    "--skills", "kanban-orchestrator",
    "-t", "hermes-cli",
    "-q",
    f"项目 {project_name} 已创建在 {base_dir}。\n"
    f"请执行以下步骤（所有命令带 --board {board_name}）：\n"
    f"1. 读取 {idea_path}\n"
    f"2. 创建任务链（PM→Dev→QA）\n"
    f"   PM 任务：... --workspace dir:{base_dir}/pm\n"
    f"   Dev 任务：... --workspace dir:{base_dir}/dev\n"
    f"   QA 任务：... --workspace dir:{base_dir}/qa\n"
    f"3. 生成 openspec/proposal.md\n"
]
subprocess.Popen(cmd, cwd=base_dir)
```

**端口**：8080

---

### 2.2 CEO Agent（platform-ceo profile）

**SOUL.md 核心职责**：
- 只分解不执行
- 不写代码、不运行命令
- 通过 `hermes kanban create` 创建任务链
- 每个任务带 `--board <board>` 和 `--workspace dir:<path>`
- 任务之间通过 `--parent` 建立依赖关系
- 生成 `openspec/proposal.md`

**任务创建模板**：
```bash
hermes kanban create "PM: <任务名>" \
  --assignee pm \
  --board <board_name> \
  --workspace dir:<项目目录>/pm \
  --parent <上一个任务ID>

hermes kanban create "Dev: <任务名>" \
  --assignee dev \
  --board <board_name> \
  --workspace dir:<项目目录>/dev \
  --parent <PM任务ID>

hermes kanban create "QA: <任务名>" \
  --assignee qa \
  --board <board_name> \
  --workspace dir:<项目目录>/qa \
  --parent <Dev任务ID>
```

---

### 2.3 PM Agent（platform-pm profile）

**职责**：
- 读取父任务（CEO）的 proposal.md
- 编写产品需求文档（PRD）
- 输出：`openspec/PRD.md`

**工作流程**：
1. 读取 `<项目目录>/openspec/proposal.md`
2. 编写详细的 PRD（功能列表、用户故事、验收标准）
3. 写入 `<项目目录>/pm/openspec/PRD.md`（通过 `write_file` 工具）
4. 标记任务完成

---

### 2.4 Dev Agent（platform-dev profile）

**职责**：
- 读取父任务（PM）的 PRD
- 实现功能代码
- 编写单元测试
- 自我测试通过后标记完成

**工作目录**：`dir:<项目目录>/dev`

**工作流程**：
1. 读取 `<项目目录>/pm/openspec/PRD.md`
2. 创建 `src/` 目录，实现功能
3. 创建 `tests/` 目录，编写单元测试
4. 运行 `pytest` 验证
5. 标记任务完成

---

### 2.5 QA Agent（platform-qa profile）

**职责**：
- 读取 Dev 的产出代码
- 执行验收测试
- 如发现缺陷，创建修复任务（反馈闭环）
- 输出：`openspec/TEST_REPORT.md`

**工作目录**：`dir:<项目目录>/qa`

**工作流程**：
1. 读取 `<项目目录>/dev/` 下的代码
2. 编写验收测试脚本
3. 运行测试，记录结果
4. 如有缺陷：
   - 创建新 Dev 任务（`--assignee dev`）修复
   - 创建新 QA 任务（`--assignee qa`）复测
5. 如无缺陷：写入 `openspec/TEST_REPORT.md`，标记完成

---

### 2.6 Dispatcher

**职责**：读取 Kanban store，将 ready 状态的任务分派给对应 profile 的 worker。

**运行方式**：
```bash
hermes kanban dispatch
```

**行为**：
- 扫描所有 board 的 ready 状态任务
- 如有任务 claim 锁则跳过
- spawn 新的 worker 进程
- worker 进程独立运行，状态变更写入 SQLite

**已知限制**：dispatcher 不自动轮询新 board，需要手动触发。

---

## 3. 数据流

### 3.1 项目目录结构

```
~/hermes-projects/<project_name>/
├── USER_IDEA.md              # 用户原始需求（输入）
├── openspec/
│   ├── proposal.md            # CEO 产出（需求分析）
│   ├── PRD.md                # PM 产出（产品需求）
│   └── TEST_REPORT.md        # QA 产出（测试报告）
├── pm/                       # PM workspace（持久化）
│   └── openspec/
│       └── PRD.md
├── dev/                      # Dev workspace（持久化）
│   ├── src/                  # 源代码
│   │   └── *.py
│   └── tests/                # 单元测试
│       └── test_*.py
└── qa/                       # QA workspace（持久化）
    └── openspec/
        └── TEST_REPORT.md
```

### 3.2 Kanban 数据模型

**任务（Task）**：
```
id:           string  # 唯一ID（t_xxx）
title:        string  # 任务标题
status:       enum    # todo/ready/running/done/blocked
assignee:     string  # profile 名称（pm/dev/qa/platform-ceo）
workspace:    string  # workspace 类型和路径
parent:       string[] # 父任务ID列表
children:     string[] # 子任务ID列表
created_at:   datetime
started_at:   datetime
completed_at: datetime
```

**Board**：
```
slug:  string  # URL-safe name
name:  string  # 显示名称
tasks: Task[]  # 任务列表
```

---

## 4. 关键设计决策

### 4.1 为什么用 `dir:` workspace 而不是 `scratch`？

`scratch` workspace 在任务完成后会被清理，代码无法传递给下游角色。

`dir:<path>` workspace 直接在指定目录工作，任务结束后文件仍在。

### 4.2 为什么用 `subprocess.Popen` 而不是 `subprocess.run`？

`subprocess.Popen` 异步启动 CEO Agent，不阻塞 Flask 请求。

CEO Agent 是长时间运行的进程（可能需要 5-10 分钟），用 `run` 会导致 Flask 请求超时。

### 4.3 为什么不用交互式 session？

Flask 是无状态的，交互式 session 需要持久化连接，不适合 Web 服务。

用 `-q` 模式 + prompt 指定所有参数，模拟了一次性完整指令。

### 4.4 为什么不用 `hermes kanban swarm`？

swarm 只有 worker/verifier/synthesizer 三层角色，无法满足 PDF 要求的 5 角色（CEO/PM/Dev/QA/Operator）分工。

用 `hermes chat --profile platform-ceo` 可以自定义完整的多角色体系。

---

## 5. 扩展指南

### 5.1 添加新角色（如 Operator）

1. 创建 profile 目录：`~/.hermes/profiles/platform-operator/`
2. 编写 `SOUL.md`
3. 在 CEO 的 prompt 中加上 `--assignee operator`
4. 创建任务时指定：`--workspace dir:<项目目录>/operator`

### 5.2 添加持续集成

在 Dev 任务完成后自动运行 CI：

```python
# 在 app.py 的 /start 中，或在 Dev 的 SOUL.md 中调用
subprocess.run([
    "bash", "-c",
    "cd ~/hermes-projects/<project>/dev && pytest tests/ -v"
])
```

### 5.3 添加 Git 集成

在 Dev 任务完成后自动 commit：

```bash
cd ~/hermes-projects/<project>/dev
git add .
git commit -m "Dev 完成"
git push
```

### 5.4 多项目并行

Flask `/start` 每次创建独立的 board，互不干扰，可以同时运行多个项目。

---

## 6. 依赖关系图

```
Flask app.py
  └─> hermes chat (CEO)
        └─> hermes kanban create (PM/Dev/QA)
              └─> kanban SQLite store
                    └─> dispatcher
                          └─> worker (PM/Dev/QA)
                                └─> 产出写磁盘
                                      └─> 下一个 worker 读取
```

---

## 7. 安全性考虑

| 风险 | 缓解措施 |
|------|----------|
| 恶意代码执行 | Dev workspace 在 `~/hermes-projects/` 下，有权限隔离 |
| 项目间干扰 | 每个项目独立 board，workspace 在独立目录 |
| 磁盘写满 | 无配额限制，但项目目录在用户 home 下，有系统级限制 |
| Token 泄露 | 不在 prompt 中包含密钥或敏感信息 |
