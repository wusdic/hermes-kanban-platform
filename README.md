# Hermes Kanban 多项目自动编程平台

基于 Hermes Agent v0.15.1 + Kanban 的多角色自动化开发平台。

## 核心能力

```
用户 → Flask Web → CEO Agent → Kanban Board → PM → Dev → QA → 自我改进循环
```

- **多角色流水线**：CEO(需求分解) → PM(产品设计) → Dev(代码实现) → QA(测试验证)
- **持久化工件**：每个角色使用 `dir:<项目目录>/<role>` workspace，代码不过期
- **自我改进**：QA 发现缺陷自动创建 Dev 修复任务，形成闭环
- **Git 版本化**：代码持久化在项目目录，自然受 git 管理

## 项目结构

```
hermes-kanban-platform/
├── docs/
│   ├── 01-SOP.md              # 从零开始 Step by Step 操作手册
│   ├── 02-CHANGELOG.md        # 方案演进过程（旧方案→新方案）
│   └── 03-ARCHITECTURE.md     # 架构设计文档
├── flask/
│   ├── app.py                 # Flask 后端服务
│   └── templates/index.html   # 前端界面
├── profiles/                   # 各角色人格定义
│   ├── platform-ceo/
│   ├── platform-pm/
│   ├── platform-dev/
│   └── platform-qa/
├── scripts/
│   ├── setup.sh               # 全局初始化脚本
│   └── init_project.sh        # 单项目初始化
├── SOUL.md                    # 全局人格（根目录）
└── tests/
    └── e2e.sh                 # 端到端冒烟测试
```

## 快速启动（5 分钟）

### 1. 初始化（仅首次）

```bash
cd hermes-kanban-platform
bash scripts/setup.sh
```

### 2. 启动 Flask 服务

```bash
cd flask
python3 app.py
# 浏览器打开 http://localhost:8080
```

### 3. 创建第一个项目

在 Flask 界面填写：
- **项目名称**：`my-first-project`
- **需求描述**：`用 Python 写一个计算器`

点击「创建」，平台自动完成：
1. CEO 分解需求 → 创建 PM/Dev/QA 任务
2. PM 编写 PRD
3. Dev 实现代码（持久化到 `~/hermes-projects/my-first-project/dev/`）
4. QA 测试验证
5. 如有缺陷自动创建修复任务

## 核心文件说明

| 文件 | 作用 |
|------|------|
| `flask/app.py` | Web 入口，调用 `hermes chat --profile platform-ceo` 启动 CEO |
| `flask/templates/index.html` | 简洁的单页前端 |
| `scripts/setup.sh` | 安装依赖、创建目录、注册全局人格 |
| `profiles/platform-ceo/SOUL.md` | CEO 人格：只分解不执行，通过 `hermes kanban create` 分配任务 |
| `profiles/platform-pm/SOUL.md` | PM 人格：产品需求文档专家 |
| `profiles/platform-dev/SOUL.md` | Dev 人格：代码实现 + 单元测试 |
| `profiles/platform-qa/SOUL.md` | QA 人格：验收测试 + 缺陷报告 |
| `SOUL.md`（根目录） | 全局人格：项目根级别行为规范 |
| `docs/01-SOP.md` | **完整操作手册**，含故障排查 |
| `docs/02-CHANGELOG.md` | 方案演进记录，理解为什么这样设计 |
| `docs/03-ARCHITECTURE.md` | 技术架构、依赖关系、扩展指南 |

## 手动命令（不使用 Web 界面时）

```bash
# 创建项目目录
mkdir -p ~/hermes-projects/my-project
echo "需求描述" > ~/hermes-projects/my-project/USER_IDEA.md

# 启动 CEO（交互模式）
hermes chat --profile platform-ceo --skills kanban-orchestrator -t hermes-cli

# 在 CEO 对话框中粘贴（替换项目名和目录）：
# 项目 my-project 已创建在 /home/xxx/hermes-projects/my-project。
# 请执行以下步骤（所有命令带 --board my-project）：
# 1. 读取 USER_IDEA.md
# 2. 创建任务链（PM→Dev→QA），示例：
#    hermes kanban create "PM: xxx" --assignee pm --board my-project --workspace dir:~/hermes-projects/my-project/pm
#    hermes kanban create "Dev: xxx" --assignee dev --board my-project --workspace dir:~/hermes-projects/my-project/dev
#    hermes kanban create "QA: xxx" --assignee qa --board my-project --workspace dir:~/hermes-projects/my-project/qa
# 3. 生成 openspec/proposal.md

# 手动分派任务（dispatcher 不自动轮询新 board 时）
hermes kanban dispatch
```

## 已知问题 & 解决

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| dispatcher 不自动分派新 board 的任务 | dispatcher 绑定在旧 board | 手动运行 `hermes kanban dispatch` |
| QA 测试时源码不存在 | 默认 `scratch` workspace 运行完被清理 | 使用 `dir:<项目目录>/<role>` workspace |
| `--board` 参数不持久化 | `-q` 模式每次调用是独立进程 | prompt 中显式指定 `--board <name>` |

## 依赖

- Hermes Agent ≥ v0.15.1
- Python 3.10+
- Flask（`pip install flask flask-cors`）
- Git（用于代码版本化）
