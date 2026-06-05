#!/usr/bin/env bash
#
# Hermes Kanban Platform 端到端冒烟测试
# 测试完整流程：创建项目 → CEO → PM → Dev → QA
#

set -e

BOARD_NAME="e2e-test-$(date +%s)"
PROJECT_DIR="$HOME/hermes-projects/$BOARD_NAME"

echo "=== E2E 冒烟测试 ==="
echo "Board: $BOARD_NAME"
echo "Project: $PROJECT_DIR"
echo ""

# 清理函数
cleanup() {
    echo ""
    echo "清理测试环境..."
    hermes kanban boards switch default 2>/dev/null || true
}

trap cleanup EXIT

# 1. 创建项目目录
echo "[1/7] 创建项目目录..."
mkdir -p "$PROJECT_DIR"/{pm,dev,qa}
echo "需求：用 Python 写一个加法函数" > "$PROJECT_DIR/USER_IDEA.md"
echo "✅ 目录创建完成"

# 2. 启动 CEO
echo ""
echo "[2/7] 启动 CEO Agent..."
hermes chat --profile platform-ceo --skills kanban-orchestrator -t hermes-cli -q \
    "项目 $BOARD_NAME 已创建在 $PROJECT_DIR。
    请执行以下步骤（所有命令带 --board $BOARD_NAME）：
    1. 读取 $PROJECT_DIR/USER_IDEA.md
    2. 作为 CEO 创建任务链（PM→Dev→QA），每个带 --workspace dir:$PROJECT_DIR/<role>
    3. 生成 openspec/proposal.md
    开始工作。" &
CEO_PID=$!

# 等待 CEO 创建任务
sleep 60

# 3. 确认 board 创建
echo ""
echo "[3/7] 确认 Board 创建..."
hermes kanban boards list | grep "$BOARD_NAME" || { echo "❌ Board 未创建"; exit 1; }
echo "✅ Board 存在"

# 4. 切换 board 并 dispatch
echo ""
echo "[4/7] 分派 PM 任务..."
hermes kanban boards switch "$BOARD_NAME"
hermes kanban dispatch
sleep 60

# 5. 检查 PM 完成
echo ""
echo "[5/7] 检查 PM 状态..."
STATUS=$(hermes kanban list 2>&1 | grep -c "done.*pm" || true)
if [ "$STATUS" -gt 0 ]; then
    echo "✅ PM 已完成"
else
    echo "⚠️ PM 尚未完成，继续等待..."
    sleep 60
fi

# 6. Dispatch Dev
echo ""
echo "[6/7] 分派 Dev 任务..."
hermes kanban dispatch
sleep 60

# 7. Dispatch QA
echo ""
echo "[7/7] 分派 QA 任务..."
hermes kanban dispatch
sleep 60

# 最终状态
echo ""
echo "=== 最终状态 ==="
hermes kanban list

# 验证产出物
echo ""
echo "=== 产出物验证 ==="
echo "- 项目目录: $PROJECT_DIR"
ls -la "$PROJECT_DIR/" 2>/dev/null || true
echo "- Dev 目录: $PROJECT_DIR/dev"
ls -la "$PROJECT_DIR/dev/" 2>/dev/null || true

echo ""
echo "=== 测试完成 ==="
