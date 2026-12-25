#!/usr/bin/env bash
set -euo pipefail
[ -f "$(dirname "$0")/../../tools/env.sh" ] && . "$(dirname "$0")/../../tools/env.sh" || true
cd "$(dirname "$0")/.."

python -m uvicorn copilot.api.app:app --port 8081 &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true' EXIT

cd web && npm run dev
