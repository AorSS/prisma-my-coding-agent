#!/usr/bin/env python3
"""Prisma Smart 1-Click Auto-Installer, WebRTC Provisioner & Preflight Doctor (v304).

Works identically on Windows, macOS, and Linux using only Python stdlib before `.venv` is ready:
1. Verifies Python 3.10+ and creates/enters isolated `.venv`.
2. Installs core dependencies (`requirements.txt`) with fast SHA-256 stamp caching.
3. Auto-installs WebRTC Voice Bridge (`requirements/webrtc.txt`: aiortc, av, numpy) using
   `--prefer-binary` with graceful non-blocking fallback when binary wheels are unavailable.
4. Runs Preflight Doctor checks (config.yaml auto-init, writable workspace_memory & SQLite WAL,
   core module integrity, WebRTC readiness, and smart port 8765 resolution).
5. Launches `run.py`, polls `/api/health` until 200 OK, and opens the Web UI automatically.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_DIR = ROOT / ".venv"
STAMP_FILE = VENV_DIR / ".prisma_deps.stamp"
REQ_CORE = ROOT / "requirements.txt"
REQ_WEBRTC = ROOT / "requirements" / "webrtc.txt"
MIN_PY = (3, 10)
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


def _venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def _in_target_venv() -> bool:
    try:
        return Path(sys.executable).resolve() == _venv_python().resolve()
    except OSError:
        return False


def _compute_deps_hash(include_webrtc: bool) -> str:
    h = hashlib.sha256()
    for path in (REQ_CORE, REQ_WEBRTC if include_webrtc else None):
        if path and path.is_file():
            h.update(path.name.encode("utf-8"))
            h.update(path.read_bytes())
    h.update(f"py={sys.version_info.major}.{sys.version_info.minor}".encode("utf-8"))
    return h.hexdigest()


def ensure_venv_and_reexec(argv: list[str]) -> None:
    if sys.version_info < MIN_PY:
        print(
            f"[ERROR] Prisma requires Python {MIN_PY[0]}.{MIN_PY[1]}+ "
            f"(detected {sys.version_info.major}.{sys.version_info.minor})."
        )
        raise SystemExit(1)

    vpy = _venv_python()
    if _in_target_venv():
        return

    if not vpy.is_file():
        print(f"[1/4] Creating isolated virtual environment at {VENV_DIR} ...")
        proc = subprocess.run([sys.executable, "-m", "venv", str(VENV_DIR)], check=False)
        if proc.returncode != 0 or not vpy.is_file():
            print("[ERROR] Failed to create .venv. On Ubuntu/Debian, install python3-venv:")
            print("  sudo apt update && sudo apt install -y python3-venv python3-pip")
            raise SystemExit(1)

    # Re-execute bootstrap inside `.venv` so all imports & pip installs target `.venv`
    env = os.environ.copy()
    env["PRISMA_BOOTSTRAPPED"] = "1"
    cmd = [str(vpy), str(Path(__file__).resolve()), *argv]
    res = subprocess.run(cmd, cwd=str(ROOT), env=env)
    raise SystemExit(res.returncode)


def _read_stamp() -> dict:
    if not STAMP_FILE.is_file():
        return {}
    try:
        return json.loads(STAMP_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_stamp(data: dict) -> None:
    try:
        STAMP_FILE.parent.mkdir(parents=True, exist_ok=True)
        STAMP_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass


def install_dependencies(include_webrtc: bool = True, force: bool = False) -> dict:
    """Install core requirements (required) and WebRTC wheels (best-effort)."""
    deps_hash = _compute_deps_hash(include_webrtc)
    stamp = _read_stamp()
    if not force and stamp.get("hash") == deps_hash:
        return {
            "core_ok": True,
            "webrtc_ok": bool(stamp.get("webrtc_ok", False)),
            "cached": True,
        }

    py = sys.executable
    print("[2/4] Installing core Prisma dependencies ...")
    subprocess.run([py, "-m", "pip", "install", "-q", "--upgrade", "pip"], check=False)
    subprocess.run([py, "-m", "pip", "install", "-q", "-r", str(REQ_CORE)], check=True)

    webrtc_ok = False
    if include_webrtc and REQ_WEBRTC.is_file():
        print("[2/4] Installing WebRTC Voice Engine (aiortc + av + numpy, binary wheels) ...")
        proc = subprocess.run(
            [py, "-m", "pip", "install", "-q", "--prefer-binary", "-r", str(REQ_WEBRTC)],
            check=False,
        )
        if proc.returncode == 0:
            webrtc_ok = _check_webrtc_import()[0]
        if not webrtc_ok:
            print(
                "[WARN] WebRTC (aiortc/av) could not be installed automatically on this platform. "
                "Prisma will still run with full Direct 24kHz WebAudio voice fallback."
            )

    _write_stamp({"hash": deps_hash, "webrtc_ok": webrtc_ok, "ts": int(time.time())})
    return {"core_ok": True, "webrtc_ok": webrtc_ok, "cached": False}


def _check_webrtc_import() -> tuple[bool, str]:
    try:
        import aiortc  # type: ignore
        import av  # type: ignore

        return True, f"aiortc {getattr(aiortc, '__version__', '?')} / av {getattr(av, '__version__', '?')}"
    except Exception as exc:
        return False, f"fallback mode ({exc.__class__.__name__})"


def _is_port_open(host: str, port: int, timeout: float = 0.35) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def _is_prisma_health_ok(host: str, port: int, timeout: float = 1.0) -> bool:
    url = f"http://{host}:{port}/api/health"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8", errors="ignore")
                return "ok" in body.lower() or "prisma" in body.lower() or "status" in body.lower()
    except (urllib.error.URLError, OSError, ValueError):
        return False
    return False


def _load_port_manager():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src import port_manager
    return port_manager


def resolve_port(host: str, preferred_port: int | None = None, root: Path = ROOT) -> tuple[int, bool]:
    """Return (port, already_running_same_instance); if another Prisma folder occupies target, pick a fresh free port."""
    pm = _load_port_manager()
    target = pm.get_preferred_port("web", explicit_port=preferred_port, project_root=root, env_var="PRISMA_PORT")
    if _is_port_open(host, target):
        if pm.is_same_prisma_instance(host, target, expected_root=root):
            return target, True
    free_port = pm.find_available_port(host, target, scan_span=200)
    return free_port, False


def run_preflight_checks(root: Path = ROOT, host: str = DEFAULT_HOST, preferred_port: int | None = None) -> dict:
    """Verify config, writable memory + SQLite WAL, core modules, WebRTC, and port."""
    checks: dict[str, dict] = {}

    # 1. Python version
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    checks["python"] = {"ok": sys.version_info >= MIN_PY, "detail": f"Python {py_ver} ({platform.system()} {platform.machine()})"}

    # 2. Config file auto-bootstrap
    cfg_path = root / "config.yaml"
    example_cfg = root / "config.example.yaml"
    if not cfg_path.is_file() and example_cfg.is_file():
        shutil.copy2(example_cfg, cfg_path)
        checks["config"] = {"ok": True, "detail": "Created config.yaml from config.example.yaml"}
    elif cfg_path.is_file():
        checks["config"] = {"ok": True, "detail": "config.yaml ready"}
    else:
        checks["config"] = {"ok": False, "detail": "config.yaml missing"}

    # 3. Writable workspace_memory & SQLite WAL check
    mem_dir = root / "workspace_memory"
    try:
        mem_dir.mkdir(parents=True, exist_ok=True)
        probe_db = mem_dir / ".preflight_probe.sqlite"
        conn = sqlite3.connect(str(probe_db))
        try:
            mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()
            wal_ok = bool(mode and str(mode[0]).lower() == "wal")
        finally:
            conn.close()
            for suffix in ("", "-wal", "-shm"):
                p = Path(str(probe_db) + suffix)
                if p.exists():
                    try:
                        p.unlink()
                    except OSError:
                        pass
        checks["storage"] = {"ok": wal_ok, "detail": "workspace_memory writable + SQLite WAL OK"}
    except Exception as exc:
        checks["storage"] = {"ok": False, "detail": f"Storage error: {exc}"}

    # 4. Core module integrity check
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    try:
        from src.web.server import SERVER_VERSION

        checks["core"] = {"ok": True, "detail": f"Prisma {SERVER_VERSION} modules verified"}
    except Exception as exc:
        checks["core"] = {"ok": False, "detail": f"Core import failed: {exc}"}

    # 5. WebRTC voice bridge readiness (optional, non-blocking)
    w_ok, w_detail = _check_webrtc_import()
    checks["webrtc"] = {"ok": w_ok, "optional": True, "detail": w_detail}

    # 6. Port availability (remembered port + any-port collision fallback)
    pm = _load_port_manager()
    effective_pref = pm.get_preferred_port("web", explicit_port=preferred_port, project_root=root, env_var="PRISMA_PORT")
    port, already_running = resolve_port(host, effective_pref, root=root)
    port_msg = (
        f"Prisma already running on http://{host}:{port}"
        if already_running
        else (f"Port {port} available" if port == effective_pref else f"Port {effective_pref} busy -> switched to {port} (will remember)")
    )
    checks["port"] = {"ok": True, "port": port, "already_running": already_running, "detail": port_msg}

    required_ok = all(v["ok"] for v in checks.values() if not v.get("optional"))
    return {"ok": required_ok, "checks": checks, "port": port, "already_running": already_running}


def _print_report(report: dict) -> None:
    print("\n=== Prisma Preflight Doctor ===")
    for name, info in report["checks"].items():
        if info["ok"]:
            badge = " OK "
        elif info.get("optional"):
            badge = "OPT "
        else:
            badge = "FAIL"
        print(f"  [{badge}] {name:<8}: {info['detail']}")
    print("===============================\n")


def launch_and_open(host: str, port: int, open_browser: bool, extra_args: list[str]) -> int:
    url = f"http://{host}:{port}"
    cmd = [sys.executable, str(ROOT / "run.py"), "--host", host, "--port", str(port), *extra_args]
    print(f"[4/4] Starting Prisma Control Center at {url} ...")
    proc = subprocess.Popen(cmd, cwd=str(ROOT))

    opened = False
    deadline = time.monotonic() + 30.0
    try:
        while proc.poll() is None and time.monotonic() < deadline:
            if _is_prisma_health_ok(host, port, timeout=0.6):
                print(f"[READY] Prisma is live -> {url}")
                if open_browser:
                    webbrowser.open(url)
                opened = True
                break
            time.sleep(0.35)

        if not opened and proc.poll() is None and open_browser:
            webbrowser.open(url)

        return proc.wait()
    except KeyboardInterrupt:
        print("\nStopping Prisma server...")
        proc.terminate()
        try:
            return proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            return 1


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description="Prisma Smart 1-Click Launcher & Preflight Doctor")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=None, help="Preferred port (defaults to last remembered port or 8765)")
    parser.add_argument("--open", dest="open_browser", action="store_true", default=True)
    parser.add_argument("--no-open", dest="open_browser", action="store_false")
    parser.add_argument("--no-webrtc", action="store_true", help="Skip optional WebRTC dependency install")
    parser.add_argument("--reinstall", action="store_true", help="Force re-install dependencies")
    parser.add_argument("--check-only", "--doctor", dest="check_only", action="store_true", help="Run Preflight Doctor only and exit")
    args, extra = parser.parse_known_args(raw_argv)

    if not args.check_only:
        ensure_venv_and_reexec(raw_argv)
        install_dependencies(include_webrtc=not args.no_webrtc, force=args.reinstall)

    print("[3/4] Running Prisma Preflight Doctor ...")
    report = run_preflight_checks(ROOT, host=args.host, preferred_port=args.port)
    _print_report(report)

    if not report["ok"]:
        print("[ERROR] Preflight checks failed. Please fix the FAIL item(s) above.")
        return 1

    if args.check_only:
        return 0

    if report["already_running"]:
        url = f"http://{args.host}:{report['port']}"
        print(f"[READY] Opening existing Prisma instance at {url} ...")
        if args.open_browser:
            webbrowser.open(url)
        return 0

    pm = _load_port_manager()
    pm.save_runtime_ports(ROOT, web_port=report["port"], host=args.host)
    pm.update_config_yaml_web_port(ROOT, report["port"])
    return launch_and_open(args.host, report["port"], args.open_browser, extra)


if __name__ == "__main__":
    raise SystemExit(main())
