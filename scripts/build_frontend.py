"""Frontend build, validation, and production deployment pipeline for Prisma."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
JS_DIR = ROOT / "src" / "web" / "static" / "js"


def check_js_modules() -> bool:
    node = shutil.which("node")
    if not node:
        print("[build] node not found; skipping JS syntax check")
        return True
    files = sorted(JS_DIR.rglob("*.js"))
    for f in files:
        res = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[build] JS syntax error in {f}: {res.stderr}", file=sys.stderr)
            return False
    print(f"[build] Verified {len(files)} runtime JS modules OK")
    return True


def build_react_spa(*, install_deps: bool = False) -> bool:
    npm = shutil.which("npm")
    if not npm:
        print("[build] npm not found; skipping Vite SPA build (runtime UI remains active)")
        return True
    if not FRONTEND_DIR.exists():
        print("[build] frontend/ directory not found", file=sys.stderr)
        return False
    if install_deps or not (FRONTEND_DIR / "node_modules").exists():
        subprocess.run([npm, "install"], cwd=str(FRONTEND_DIR), check=True)
    subprocess.run([npm, "run", "build"], cwd=str(FRONTEND_DIR), check=True)
    print("[build] Vite production bundle built -> src/web/static/dist/")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Prisma Frontend Build & Deploy Tool")
    parser.add_argument("--install", action="store_true", help="Run npm install before Vite build")
    parser.add_argument("--skip-spa", action="store_true", help="Skip React+Vite build")
    args = parser.parse_args()

    if not check_js_modules():
        return 1
    if not args.skip_spa and not build_react_spa(install_deps=args.install):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
