#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/../.."
echo "=== Zero Black-Box Multi-Agent TUI (macOS / Linux) ==="

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] ไม่พบ python3 กรุณาติดตั้ง Python 3.10+"
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "กำลังสร้าง Virtual Environment (.venv) เพื่อป้องกัน error externally-managed-environment..."
  python3 -m venv .venv
fi

echo "กำลังตรวจสอบและติดตั้งไลบรารี (รวม textual สำหรับโหมด TUI)..."
.venv/bin/python -m pip install -q -r requirements.txt

exec .venv/bin/python run.py --tui "$@"
