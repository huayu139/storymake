#!/usr/bin/env bash
# 幂等确保 Story Lab web 查看器在 0.0.0.0:8899 常驻运行。
#
# 用法：bash scripts/ensure-web.sh
# 行为：
#   1. 健康检查通过 → 直接返回 0（不重复启动）
#   2. 未运行 → setsid nohup 后台启动，并轮询 health 直到就绪
#   3. 端口被非 webview 进程占用 → 报错退出 1，不误杀其他服务
#
# 环境变量（可选）：STORY_WEB_HOST / STORY_WEB_PORT / STORY_WEB_PYTHON / STORY_WEB_LOG
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${STORY_WEB_PYTHON:-/home/jaskon139/tools/miniconda3/bin/python3}"
HOST="${STORY_WEB_HOST:-0.0.0.0}"
PORT="${STORY_WEB_PORT:-8899}"
LOG="${STORY_WEB_LOG:-/tmp/opencode/webview.log}"
ENTRY="$ROOT/.opencode/skill/story-workbench/scripts/webview.py"

health_ok() {
  curl -fsS -m 2 "http://127.0.0.1:${PORT}/api/health" >/dev/null 2>&1
}

if health_ok; then
  echo "web 已在运行：http://${HOST}:${PORT}（health OK）"
  exit 0
fi

# health 不通但本项目 webview 进程还在（可能卡死）：只回收这一条进程，不动其他服务
if pgrep -f "${PY} ${ENTRY}" >/dev/null 2>&1; then
  pkill -f "${PY} ${ENTRY}" || true
  sleep 1
fi

mkdir -p "$(dirname "$LOG")"
cd "$ROOT" || exit 1
setsid nohup "$PY" "$ENTRY" --host "$HOST" --port "$PORT" >>"$LOG" 2>&1 &
pid=$!

for _ in $(seq 1 40); do
  if health_ok; then
    echo "web 已启动：http://${HOST}:${PORT}（pid ${pid}，日志 ${LOG}）"
    exit 0
  fi
  sleep 0.25
done

echo "web 启动失败，请查看日志：${LOG}" >&2
tail -n 20 "$LOG" >&2 2>/dev/null || true
exit 1
