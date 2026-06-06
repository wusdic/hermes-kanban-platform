# 从零开始 Step by Step 操作手册

> 本文档详细说明如何从零搭建并使用 Hermes Kanban 多项目自动编程平台。

---

## 目录

1. [环境准备](#1-环境准备)
2. [安装依赖](#2-安装依赖)
3. [目录初始化](#3-目录初始化)
4. [人格配置](#4-人格配置)
5. [启动 Flask 服务](#5-启动-flask-服务)
6. [创建第一个项目](#6-创建第一个项目)
7. [监控流水线状态](#7-监控流水线状态)
8. [验证产出物](#8-验证产出物)
9. [故障排查](#9-故障排查)

---

## 1. 环境准备

### 检查 Hermes 版本

```bash
hermes version
```

**要求**：≥ v0.15.1

如需升级：
```bash
hermes update
```

### 检查 Python 版本

```bash
python3 --version
```

**要求**：Python 3.10+

---

## 2. 安装依赖

```bash
# 安装 Flask（Web 服务）
pip install flask flask-cors

# 检查 hermes kanban 可用
hermes kanban boards list
```

---

## 3. 目录初始化

### 全局项目根目录

所有项目会创建在此目录下（自定义路径均可，以下以 `~/hermes-projects` 为例）：

```bash
mkdir -p ~/hermes-projects
```

### 克隆或创建本仓库

```bash
# 如果已有仓库
git clone <repo-url> ~/hermes-kanban-platform

# 如果从零创建
mkdir -p ~/hermes-kanban-platform
```

### 初始化脚本（仅首次执行）

```bash
cd ~/hermes-kanban-platform
bash scripts/setup.sh
```

脚本内容说明：
- 创建 `~/.hermes/profiles/platform-ceo/` 等角色目录
- 复制人格文件到 profiles 目录
- 创建全局 SOUL.md

---

## 4. 人格配置

### 检查 profiles 是否存在

```bash
ls ~/.hermes/profiles/
```

应有：
- `platform-ceo/`
- `platform-pm/`
- `platform-dev/`
- `platform-qa/`

### 各角色 SOUL.md 内容概要

#### platform-ceo（CEO）

```
角色：总架构师，只分解不执行
职责：
  - 读取 USER_IDEA.md
  - 调用 hermes kanban create 创建任务链
  - 每个任务必须带 --board <board_name> --workspace dir:<项目目录>/<role>
  - 生成 openspec/proposal.md
禁止：直接写代码、直接执行命令
```

#### platform-pm（PM）

```
角色：产品经理
职责：
  - 读取需求，编写 PRD（产品需求文档）
  - 输出路径：openspec/PRD.md
  - 关注：用户故事、功能列表、非功能性要求
```

#### platform-dev（Dev）

```
角色：全栈开发
职责：
  - 从父任务读取 PRD
  - 实现功能代码（路径：项目目录/dev/）
  - 编写单元测试（路径：项目目录/dev/tests/）
  - 自我测试通过后再提交 QA
```

#### platform-qa（QA）

```
角色：质量保障
职责：
  - 读取 Dev 产出（项目目录/dev/）
  - 执行验收测试
  - 如发现缺陷：创建新 Dev 任务修复（形成反馈闭环）
  - 输出：openspec/TEST_REPORT.md
```

### 全局 SOUL.md（根目录）

将全局行为规范放在 `~/.hermes/SOUL.md`，内容包含：
- 工具调用规范
- 安全准则（不执行破坏性命令）
- 错误处理流程

---

## 5. 启动 Flask 服务

### 方式 A：后台运行（推荐生产环境）

```bash
cd ~/hermes-kanban-platform/flask
python3 app.py &
# 服务运行在 http://localhost:8080
```

### 方式 B：systemd 服务（可选）

创建 `/etc/systemd/system/hermes-platform.service`：
```ini
[Unit]
Description=Hermes Kanban Platform
After=network.target

[Service]
Type=simple
User=zcxx
WorkingDirectory=/home/zcxx/hermes-projects/hermes-kanban-platform/flask
ExecStart=/home/zcxx/.hermes/hermes-agent/venv/bin/python3 app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable hermes-platform
sudo systemctl start hermes-platform
```

---

## 6. 创建第一个项目

### 通过 Web 界面（最简单）

1. 打开浏览器访问 `http://localhost:8080`
2. 填写表单：
   - **项目名称**：`calculator`
   - **需求描述**：`用 Python 写一个计算器，支持加减乘除和三角函数`
3. 点击「创建项目」
4. 等待约 3-5 分钟，刷新页面查看状态

### 通过命令行

```bash
# 1. 创建项目目录和需求文件
PROJECT_DIR=~/hermes-projects/my-calculator
mkdir -p $PROJECT_DIR
echo "用 Python 写一个计算器，支持加减乘除和三角函数" > $PROJECT_DIR/USER_IDEA.md

# 2. 启动 CEO Agent
hermes chat --profile platform-ceo --skills kanban-orchestrator -t hermes-cli

# 3. 在 AI 对话框中输入（替换实际路径）：
/start
项目 my-calculator 已创建在 /home/zcxx/hermes-projects/my-calculator。
请执行以下步骤（所有命令带 --board my-calculator）：
1. 读取 USER_IDEA.md
2. 作为 CEO 在 Kanban Board 'my-calculator' 上创建任务链（PM→Dev→QA）
   PM 任务：hermes kanban create "PM: 编写计算器 PRD" --assignee pm --board my-calculator --workspace dir:/home/zcxx/hermes-projects/my-calculator/pm
   Dev 任务：hermes kanban create "Dev: 实现计算器" --assignee dev --board my-calculator --workspace dir:/home/zcxx/hermes-projects/my-calculator/dev
   QA 任务：hermes kanban create "QA: 测试计算器" --assignee qa --board my-calculator --workspace dir:/home/zcxx/hermes-projects/my-calculator/qa
3. 生成 openspec/proposal.md
开始工作。

# 4. 手动分派任务（新 board dispatcher 不自动轮询时）
hermes kanban dispatch

# 5. 持续分派直到完成
watch -n 30 hermes kanban dispatch
```

---

## 7. 监控流水线状态

### 查看所有 board

```bash
hermes kanban boards list
```

### 查看当前 board 任务

```bash
hermes kanban list
```

### 切换 board

```bash
hermes kanban boards switch <board-name>
```

### 查看任务详情

```bash
hermes kanban show <task-id>
```

### 查看任务日志

```bash
hermes kanban tail <task-id>
```

### 手动分派任务

dispatcher 默认不自动分派新 board 任务，需要定期触发：

```bash
# 单次
hermes kanban dispatch

# 自动循环（每 60 秒）
while true; do hermes kanban dispatch; sleep 60; done
```

### 查看任务依赖关系

```bash
hermes kanban list --board <board-name> | grep "parents\|children"
```

---

## 8. 验证产出物

### 项目目录结构（正常完成后）

```
~/hermes-projects/<project-name>/
├── USER_IDEA.md              # 用户原始需求
├── openspec/
│   ├── proposal.md           # CEO 生成的提案
│   ├── PRD.md                # PM 输出的产品需求文档
│   └── TEST_REPORT.md        # QA 输出的测试报告
├── pm/                       # PM workspace（工件）
├── dev/                      # Dev workspace（代码）
│   ├── *.py                  # 实现代码
│   └── tests/                # 单元测试
└── qa/                       # QA workspace（测试）
    └── test_*.py             # 验收测试
```

### 手动验证代码

```bash
# 进入 Dev 目录
cd ~/hermes-projects/<project>/dev

# 运行测试
python3 -m pytest tests/ -v

# 手动运行程序
python3 main.py
```

---

## 9. 故障排查

### 问题：dispatcher 不分派新任务

**症状**：`hermes kanban dispatch` 显示 `Spawned: 0`

**原因**：dispatcher 绑定在旧 board，不自动轮询新 board

**解决**：
1. 确认当前 board 是目标 board：`hermes kanban boards list` 中有 `●` 标记
2. 切换到目标 board：`hermes kanban boards switch <board-name>`
3. 再运行 `hermes kanban dispatch`

### 问题：QA 报 "source code not found"

**症状**：QA blocked，日志显示 `workspaces/t_xxx/ does not exist`

**原因**：使用了默认 `scratch` workspace，任务完成后被清理

**解决**：重新创建项目，CEO 创建任务时必须带 `--workspace dir:<项目目录>/<role>`

### 问题：Flask 启动失败

**症状**：`ModuleNotFoundError: No module named 'flask'`

**解决**：
```bash
pip install flask flask-cors
```

### 问题：hermes chat 工具不可用

**症状**：AI 回复 "当前 session 工具集中没有 kanban 相关工具"

**原因**：缺少 `-t hermes-cli` 参数

**解决**：命令必须加 `-t hermes-cli`

### 问题：任务创建在错误 board

**症状**：任务在其他 board 上

**原因**：`-q` 模式下 `--board` 参数不持久化

**解决**：在 prompt 中明确指定 `--board <board-name>`，或者先 `hermes kanban boards switch <board>` 再调用

### 问题：Git push 失败

**症状**：`Permission denied (publickey)` 或 `fatal: not a git repository`

**解决**：
```bash
cd ~/hermes-kanban-platform
git init
git remote add origin git@github.com:<user>/hermes-kanban-platform.git
git add .
git commit -m "Initial commit"
git branch -M main
git push -u origin main
```

---

## 附录：常用命令速查

```bash
# 项目操作
hermes kanban boards list                           # 列出所有 board
hermes kanban boards switch <name>                  # 切换 board
hermes kanban list                                  # 查看当前 board 任务
hermes kanban show <task-id>                        # 任务详情
hermes kanban tail <task-id>                        # 实时日志

# 分派操作
hermes kanban dispatch                              # 触发分派
hermes kanban claim <task-id>                       # 认领任务
hermes kanban complete <task-id>                    # 标记完成

# 创建任务（CEO 专用）
hermes kanban create "PM: xxx" --assignee pm --board <name> --workspace dir:<path>/pm
hermes kanban create "Dev: xxx" --assignee dev --board <name> --workspace dir:<path>/dev
hermes kanban create "QA: xxx" --assignee qa --board <name> --workspace dir:<path>/qa

# 工作区
ls ~/hermes-projects/<project>/dev/                # 查看 Dev 产出
ls ~/hermes-projects/<project>/qa/                  # 查看 QA 产出
```

---

## 附录：已知问题与修复（2026-06-06 更新）

### 🔴 阻断性问题

**Q1: Dev 一直停留在 `todo`，不会自动变成 `ready`**

根因：`--parent` 的 children 在 parent done 后**不一定自动 promote**。

解决：CEO 创建任务后**显式调用 `promote`**：
```bash
hermes kanban promote <pm_task_id>   # PM 完成后
hermes kanban promote <dev_task_id>   # Dev 完成后
```

**Q2: CEO 创建任务后任务不自动执行**

根因：dispatcher 不会自动感知新创建的任务。

解决：app.py 在 CEO 创建任务后自动调用 `hermes kanban dispatch`。

**Q3: Dev 任务运行到一半被 blocked（90/90 iterations）**

根因：Dev 的 `--goal-max-turns` 默认只有 20-90 次，对于完整系统开发不够。

解决：Dev 任务用 `--goal --goal-max-turns 300` 获得足够多迭代次数。

### 🟠 高优先级问题

**Q4: Dev 任务内容太模糊，导致迭代浪费**

表现：Dev 花大量时间调试、调查、写临时脚本，而不是产出功能代码。

解决：Dev prompt 改为**具体分步指令**，每步有明确的验收标准，每完成一步输出进度标记。

**Q5: Dev 长时间运行无 checkpoint，无法追踪进度**

表现：36 分钟运行没有任何输出。

解决：Dev prompt 要求每完成一步输出：
```
✅ 已完成：POST /api/recommend
📝 已写文件：backend/recommender.py
⚠️ 卡住：<问题>
```

**Q6: Dev 任务太大，一次迭代完不成**

表现：Dev 需要实现完整前后端系统，90 次迭代不够。

解决：拆分 Dev 为 Dev1（后端 API）+ Dev2（前端），或用 `--goal --goal-max-turns 300`。

### 🟡 中优先级问题

**Q7: QA 不知道代码在哪里**

表现：QA workspace 是 `dir:.../qa/`，但代码实际在 `../dev/`。

解决：QA prompt 中明确告知代码位置。

**Q8: 前端显示"启动成功"但任务链还没创建完**

表现：`/start` 返回后 CEO 还在执行。

解决：前端轮询 `/api/status/<project>` 直到看到任务 ID。

**Q9: board slug 是时间戳（`project_1780702442019`），不友好**

解决：用项目名 sanitized 作为 board slug。

**Q10: PM 完成后 Dev 没有自动升级为 ready**

根因：Kanban parent gating 的 auto-promotion 在实践中不生效。

解决：依赖显式 `promote` 调用（见 Q1）。
