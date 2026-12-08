#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! ./start_mac_linux.sh "$@"; then
  echo ""
  read -r -p "Press Enter to close this window..."
fi
