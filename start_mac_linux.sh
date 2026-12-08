#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "============================================================"
echo "  Prisma AI Control Center — 1-Click Smart Launcher"
echo "============================================================"

find_python() {
  for candidate in \
    /opt/homebrew/bin/python3.12 \
    /opt/homebrew/bin/python3 \
    /usr/local/bin/python3.12 \
    /usr/local/bin/python3 \
    python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      if "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
        echo "$candidate"
        return 0
      fi
    fi
  done
  return 1
}

PY_BIN="$(find_python || true)"

if [ -z "$PY_BIN" ]; then
  if [ "$(uname -s)" = "Darwin" ] && command -v brew >/dev/null 2>&1; then
    echo "[INFO] Python 3.10+ not found. Installing python@3.12 via Homebrew..."
    brew install python@3.12 || true
    PY_BIN="$(find_python || true)"
  fi
fi

if [ -z "$PY_BIN" ]; then
  echo "[ERROR] Python 3.10+ is required."
  echo "  macOS:  brew install python@3.12  (or https://www.python.org/downloads/)"
  echo "  Ubuntu: sudo apt update && sudo apt install -y python3 python3-venv"
  exit 1
fi

exec "$PY_BIN" scripts/bootstrap.py --open "$@"
