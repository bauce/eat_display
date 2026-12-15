#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PORT="${APP_PORT:-8000}"
if [ -f .env ]; then
  ENV_PORT=$(grep -E '^APP_PORT=' .env | tail -n1 | cut -d= -f2- | tr -d '\r' || true)
  if [ -n "${ENV_PORT}" ]; then
    PORT="${ENV_PORT}"
  fi
fi

echo "=========================================="
echo " 特殊用餐信息展示大屏服务启动中..."
echo " 展示大屏: http://localhost:${PORT}/"
echo " 管理后台: http://localhost:${PORT}/admin"
echo " 默认账号: admin / admin123"
echo "=========================================="

exec /Users/harv3y/.local/bin/uv run uvicorn backend.main:app --host 0.0.0.0 --port "${PORT}"
