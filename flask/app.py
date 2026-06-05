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
        cmd = [
            "hermes", "chat",
            "--profile", "platform-ceo",
            "--skills", "kanban-orchestrator",
            "-t", "hermes-cli",
            "-q",
            f"项目 {project_name} 已创建在 {base_dir}。\n"
            f"请执行以下步骤（注意：所有 hermes kanban 命令必须带 --board {board_name}）：\n"
            f"1. 读取 {idea_path}\n"
            f"2. 作为 CEO 在 Kanban Board '{board_name}' 上创建任务链（PM→Dev→QA）\n"
            f"   PM 任务：hermes kanban create \"PM: 编写产品需求文档\" --assignee pm --board {board_name} --workspace dir:{base_dir}/pm\n"
            f"   Dev 任务：hermes kanban create \"Dev: 实现功能\" --assignee dev --board {board_name} --workspace dir:{base_dir}/dev\n"
            f"   QA 任务：hermes kanban create \"QA: 测试验证\" --assignee qa --board {board_name} --workspace dir:{base_dir}/qa\n"
            f"3. 生成 openspec/proposal.md\n"
            f"开始工作。"
        ]
        subprocess.Popen(cmd, cwd=str(base_dir))

        return jsonify({"status": "success", "task_id": project_name})

    except Exception as e:
        return jsonify({"status": "error", "error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
