#!/usr/bin/env bash
# Start Studio's cloud backend with a lightweight Python environment.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
# Match deploy.sh: optional repo-root .env (git-ignored) for H3_BACKEND / cloud keys.
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi
STATE_DIR=${H3_STATE_DIR:-$ROOT/.studio}
PYTHON=$STATE_DIR/bootstrap/bin/python
if ! "$PYTHON" -c 'import aiohttp; from PIL import Image; import av' >/dev/null 2>&1; then
  python3 -m venv "$STATE_DIR/bootstrap"
  "$PYTHON" -m pip install 'aiohttp>=3.10,<4' 'Pillow>=10,<13' 'av>=12,<20'
fi
if [ "${1:-}" != --prepare-only ]; then
  export H3_BACKEND=${H3_BACKEND:-cloud}
  if [[ "$H3_BACKEND" != cloud ]]; then
    printf 'Use deploy.sh for the local GPU backend.\n' >&2
    exit 1
  fi
  exec "$PYTHON" "$ROOT/server/app.py"
fi
