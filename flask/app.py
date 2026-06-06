#!/usr/bin/env python3
"""
Hermes Kanban 多项目自动编程平台 - Flask 后端
功能：提供 Web 界面创建项目，触发 CEO Agent 启动 Kanban 流水线
"""

import os
import json
import subprocess
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

# 全局项目根目录
PROJECTS_ROOT = Path.home() / "hermes-projects"
PROJECTS_ROOT.mkdir(exist_ok=True)

# 全局项目注册表
REGISTRY_FILE = Path.home() / ".hermes" / "projects.json"


def register_project(project_name: str, board_name: str):
    """注册项目到全局表"""
    REGISTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
    if REGISTRY_FILE.exists():
        with open(REGISTRY_FILE) as f:
            registry = json.load(f)
    else:
        registry = {}

    registry[project_name] = {
        "board": board_name,
        "created": datetime.now().isoformat(),
        "status": "created"
    }

    with open(REGISTRY_FILE, "w") as f:
        json.dump(registry, f, indent=2, ensure_ascii=False)


@app.route("/")
def index():
    """前端页面"""
    return render_template("index.html")


@app.route("/api/projects", methods=["GET"])
def list_projects():
    """列出所有项目"""
    if not REGISTRY_FILE.exists():
        return jsonify([])

    with open(REGISTRY_FILE) as f:
        registry = json.load(f)

    return jsonify([
        {"name": name, **info}
        for name, info in registry.items()
    ])


@app.route("/api/status/<project_name>", methods=["GET"])
def get_status(project_name):
    """获取项目在 Kanban board 上的状态"""
    board_name = project_name  # board slug = project name
    try:
        result = subprocess.run(
            ["hermes", "kanban", "list"],
            capture_output=True, text=True,
            timeout=10
        )
        output = result.stdout + result.stderr

        # 解析任务状态
        tasks = {}
        current_board = None
        for line in output.split("\n"):
            if "Board:" in line:
                current_board = line.split("Board:")[1].strip().split()[0]
            elif line.startswith("t_"):
                parts = line.split()
                if len(parts) >= 3:
                    task_id = parts[0]
                    status = parts[1]
                    title = " ".join(parts[2:])
                    tasks[task_id] = {"status": status, "title": title}

        # 检查当前项目 board 的任务
        result = subprocess.run(
            ["hermes", "kanban", "boards", "list"],
            capture_output=True, text=True, timeout=10
        )
        board_exists = board_name in result.stdout

        return jsonify({
            "board_exists": board_exists,
            "tasks": tasks
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/start", methods=["POST"])
def start_project():
    """
    创建新项目：
    1. 创建目录结构
    2. 写入 USER_IDEA.md
    3. 注册到全局表
    4. 启动 CEO Agent
    """
    data = request.get_json()
    if not data:
        return jsonify({"status": "error", "error": "No JSON body"}), 400

    project_name = data.get("project_name", "").strip()
    idea = data.get("idea", "").strip()

    if not project_name:
        return jsonify({"status": "error", "error": "project_name is required"}), 400
    if not idea:
        return jsonify({"status": "error", "error": "idea is required"}), 400

    # 禁止空格和特殊字符（board slug 规范）
    import re
    if not re.match(r"^[a-zA-Z0-9_-]+$", project_name):
        return jsonify({"status": "error", "error": "project_name 只能包含字母、数字、下划线和连字符"}), 400

    base_dir = PROJECTS_ROOT / project_name
    board_name = project_name

    try:
        # 1. 创建目录结构
        for subdir in ["pm", "dev", "qa", "openspec"]:
            (base_dir / subdir).mkdir(parents=True, exist_ok=True)

        # 2. 写入 USER_IDEA.md
        idea_path = base_dir / "USER_IDEA.md"
        with open(idea_path, "w", encoding="utf-8") as f:
            f.write(idea)

        # 3. 注册到全局项目表
        register_project(project_name, board_name)

        # 4. 触发 CEO agent
        # 关键参数：
        # --profile platform-ceo: CEO 人格，只分解不执行
        # --skills kanban-orchestrator: 加载 orchestrator 剧本
        # -t hermes-cli: 显式启用 kanban 工具集（不加则工具不可用）
        # -q: 抑制 banner 但保留工具调用能力
        # --board: 在 prompt 中指定（-q 模式 boards switch 不持久化）
        # --workspace dir: 持久化 workspace，任务结束后文件不丢失
        # 4. 触发 CEO agent
        # 关键参数：
        # --profile platform-ceo: CEO 人格，只分解不执行
        # --skills kanban-orchestrator: 加载 orchestrator 剧本
        # -t hermes-cli: 显式启用 kanban 工具集（不加则工具不可用）
        # -q: 抑制 banner 但保留工具调用能力
        #
        # 注意：CEO 必须按以下顺序执行，否则 parent 依赖不生效：
        #   Step 1: hermes kanban boards create <board_name>
        #   Step 2: hermes kanban boards switch <board_name>
        #   Step 3: hermes kanban create <pm_task> --assignee pm --workspace dir:.../pm
        #   Step 4: hermes kanban promote <pm_task_id>  ← 必须显式 promote，否则 Dev 不会自动 ready
        #   Step 5: hermes kanban create <dev_task> --assignee dev --parent <pm_task_id> --workspace dir:.../dev
        #   Step 6: hermes kanban create <qa_task> --assignee qa --parent <dev_task_id> --workspace dir:.../qa
        #   Step 7: hermes kanban dispatch  ← 必须手动 dispatch，否则任务不会自动执行
        # Dev 任务描述（具体、分步、有验收标准）
        dev_task_body = f"""实现 {project_name} 的 MVP 版本。

项目目录：{base_dir}
需求文档：{base_dir}/openspec/PRD.md（如果存在）

请按以下顺序执行，每完成一步输出进度：
✅ 已完成：<具体内容>
📝 已写文件：<文件路径>

Step 1: 创建项目结构：
  - backend/server.py（Flask API，端口 8765）
  - frontend/index.html（简单 HTML 页面）
  - data/（数据目录）

Step 2: 实现后端 API（必须按顺序）：
  2.1 GET /api/health — 返回 {{"ok": true}}
  2.2 GET /api/districts — 返回区县列表
  2.3 GET /api/schools — 返回学校列表
  2.4 POST /api/recommend — 接收分数+排名，返回推荐学校列表

Step 3: 启动后端服务：
  python3 backend/server.py
  验证：curl http://localhost:8765/api/health

Step 4: 实现前端页面：
  - 一个表单：输入分数、排名
  - 调用 POST /api/recommend 显示结果

Step 5: 最终验证：
  curl -X POST http://localhost:8765/api/recommend -H "Content-Type: application/json" -d '{{"score":520,"rank":1000,"year":2024,"district":"济南市"}}'
  确认返回推荐结果

输出目录：{base_dir}/dev/"""

        # QA 任务描述
        qa_task_body = f"""验收 {project_name}。

代码位置：{base_dir}/dev/
验收报告输出：{base_dir}/openspec/QA_REPORT.md

验收内容：
1. 后端 API：每个接口是否正常返回
2. 前端页面：表单是否可用
3. 核心功能：推荐算法是否返回合理结果

测试命令：
  curl http://localhost:8765/api/health
  curl http://localhost:8765/api/districts
  curl -X POST http://localhost:8765/api/recommend -H "Content-Type: application/json" -d '{{"score":520,"rank":1000,"year":2024,"district":"济南市"}}'
"""

        ceo_prompt = (
            f"项目 '{project_name}' 已创建，需求文档：{idea_path}\n"
            f"项目目录：{base_dir}\n"
            f"请按以下步骤执行（所有命令必须在 board '{board_name}' 内执行）：\n\n"
            f"Step 1: 创建 board：\n"
            f"  hermes kanban boards create {board_name}\n\n"
            f"Step 2: 切换到该 board：\n"
            f"  hermes kanban boards switch {board_name}\n\n"
            f"Step 3: 创建 PM 任务（保存输出的 JSON，找 id 字段即任务ID）：\n"
            f"  hermes kanban create \"PM: 编写 {project_name} PRD\" --assignee pm --workspace dir:{base_dir}/pm --json\n"
            f"  → 记下输出的 id（如 t_xxxxxxxx），用于后续步骤\n\n"
            f"Step 4: PM 任务创建后，立即 promote（把 <PM任务ID> 换成上一步的实际ID）：\n"
            f"  hermes kanban promote <PM任务ID>\n\n"
            f"Step 5: 创建 Dev 任务（--goal 300次迭代避免中途耗尽）：\n"
            f"  hermes kanban create \"Dev: 实现 {project_name}\" "
            f"--assignee dev --parent <PM任务ID> --workspace dir:{base_dir}/dev --goal --goal-max-turns 300 "
            f"--body '{dev_task_body}' --json\n"
            f"  → 记下 Dev 任务的 id\n\n"
            f"Step 6: Dev 任务创建后，立即 promote：\n"
            f"  hermes kanban promote <Dev任务ID>\n\n"
            f"Step 7: 创建 QA 任务：\n"
            f"  hermes kanban create \"QA: 验收 {project_name}\" "
            f"--assignee qa --workspace dir:{base_dir}/qa "
            f"--body '{qa_task_body}'\n\n"
            f"Step 8: 启动 dispatcher：\n"
            f"  hermes kanban dispatch\n\n"
            f"Step 9: 生成 proposal.md：\n"
            f"  读取 {idea_path}，在 {base_dir}/openspec/proposal.md 写入项目提案\n\n"
            f"完成所有步骤后报告状态。"
        )
        cmd = [
            "hermes", "chat",
            "--profile", "platform-ceo",
            "--skills", "kanban-orchestrator",
            "-t", "hermes-cli",
            "-q",
            ceo_prompt
        ]
        subprocess.Popen(cmd, cwd=str(base_dir))

        # 等待 CEO 创建任务，然后手动 dispatch 一次作为兜底
        import time
        time.sleep(3)
        subprocess.run(["hermes", "kanban", "dispatch"], timeout=30, capture_output=True)

        return jsonify({"status": "success", "task_id": project_name})

    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
