#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/../.."
echo "=== Prisma Standalone Tunnel & Reverse Proxy Hub ==="
ARGS=()
[ -n "${1:-}" ] && ARGS+=(--port "$1")
[ -n "${2:-}" ] && ARGS+=(--prisma-port "$2")
python3 tunnel_hub.py "${ARGS[@]}"
