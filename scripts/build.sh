#!/usr/bin/env bash
set -euo pipefail
[ -f "$(dirname "$0")/../../tools/env.sh" ] && . "$(dirname "$0")/../../tools/env.sh" || true
cd "$(dirname "$0")/.."
pip install -e ".[dev]" && if [ -d web ]; then (cd web && npm ci && npm run build); fi
