#!/usr/bin/env bash
set -euo pipefail
[ -f "$(dirname "$0")/../../tools/env.sh" ] && . "$(dirname "$0")/../../tools/env.sh" || true
cd "$(dirname "$0")/.."
python -m ruff check . && if [ -d web ]; then (cd web && npm run lint); fi
