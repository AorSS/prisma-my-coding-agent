#!/usr/bin/env python3
"""One-Command Launcher & Quick Setup Wizard (Cross-OS: Windows / macOS / Linux)."""

from __future__ import annotations

import argparse
import subprocess
import sys
import webbrowser
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def check_dependencies() -> bool:
    missing: list[str] = []
    for mod, pkg in (("yaml", "pyyaml"), ("httpx", "httpx"), ("rich", "rich")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"ยังขาดไลบรารีที่จำเป็น: {', '.join(missing)}")
        print("แนะนำให้รันผ่านตัวช่วยอัตโนมัติ (สร้าง .venv ให้เอง ไม่ติด error externally-managed-environment):")
        print("  Linux / macOS (Web UI): ./start_mac_linux.sh")
        print("  Linux / macOS (TUI):    ./start_tui.sh")
        print("  Windows:                start_windows.bat หรือ start_tui_windows.bat")
        return False
    return True


def resolve_workspace(raw_ws: str) -> str:
    """Validate workspace path safely; avoid PermissionError if placeholder '/path/to/project' was pasted."""
    ws = Path(raw_ws).expanduser()
    if raw_ws.strip() in ("/path/to/project", "/path/to/your/project"):
        print("[Notice] ตรวจพบค่าตัวอย่าง '/path/to/project' — เปลี่ยนมาใช้โฟลเดอร์ปัจจุบัน (.) อัตโนมัติครับ")
        return str(Path.cwd().resolve())
    try:
        ws.mkdir(parents=True, exist_ok=True)
        return str(ws.resolve())
    except OSError as exc:
        print(f"[Notice] ไม่สามารถเข้าถึงโฟลเดอร์ '{raw_ws}' ({exc}) — เปลี่ยนมาใช้โฟลเดอร์ปัจจุบัน (.) แทนครับ")
        return str(Path.cwd().resolve())


def run_setup_wizard(config_path: Path) -> int:
    import yaml

    print("=== Quick Setup: Transparent Multi-Agent Coding Tool ===")
    print("กด Enter เพื่อใช้ค่าเริ่มต้นได้เลยครับ\n")

    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    providers = data.setdefault("providers", {})

    print("เลือก Provider / Proxy หลัก:")
    print("  1 = Gemini Native (Google API)")
    print("  2 = Custom Proxy / OpenAI-Compatible (รองรับ Proxy ภายนอก, OpenRouter, DeepSeek, Groq, Local Proxy)")
    print("  3 = Anthropic Claude")
    print("  4 = Ollama (Local)")
    choice = input("เลือก [1-4] (1): ").strip() or "1"
    prov_map = {"1": "gemini_native", "2": "local_proxy", "3": "anthropic", "4": "ollama"}
    selected = prov_map.get(choice, "gemini_native")
    data["default_provider"] = selected

    default_urls = {
        "gemini_native": "https://generativelanguage.googleapis.com/v1beta",
        "local_proxy": providers.get("local_proxy", {}).get("base_url", "http://127.0.0.1:8080/v1"),
        "anthropic": "https://api.anthropic.com/v1",
        "ollama": "http://127.0.0.1:11434",
    }
    default_models = {
        "gemini_native": "gemini-3.5-flash-lite",
        "local_proxy": "gemini-3.5-flash-lite",
        "anthropic": "claude-sonnet-4-20250514",
        "ollama": "qwen2.5-coder:7b",
    }

    base_url = input(f"Endpoint / Base URL ({default_urls[selected]}): ").strip() or default_urls[selected]
    model_name = input(f"ชื่อโมเดลเริ่มต้น ({default_models[selected]}): ").strip() or default_models[selected]

    prov_entry = providers.setdefault(selected, {})
    prov_entry["base_url"] = base_url
    if selected != "ollama":
        api_key = input(f"ใส่ API Key สำหรับ {selected} (เว้นว่างถ้าจะใช้ Environment Variable): ").strip()
        if api_key:
            prov_entry["api_key"] = api_key

    for role in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor"):
        data.setdefault("models", {}).setdefault(role, {})
        if isinstance(data["models"][role], dict):
            data["models"][role]["provider"] = selected
            data["models"][role]["model"] = model_name
        else:
            data["models"][role] = {"provider": selected, "model": model_name}

    from src.port_manager import DEFAULT_WEB_PORT, get_preferred_port, save_runtime_ports
    cur_port = get_preferred_port("web", project_root=PROJECT_ROOT)
    raw_port = input(f"พอร์ตหน้าเว็บของชุดติดตั้งนี้ ({cur_port}, เว้นว่างใช้ค่าเดิมหรือสลับอัตโนมัติถ้าชน): ").strip()
    if raw_port.isdigit() and 1 <= int(raw_port) <= 65535:
        chosen_port = int(raw_port)
    else:
        chosen_port = cur_port or DEFAULT_WEB_PORT
    data.setdefault("web", {})["port"] = chosen_port
    data["web"].setdefault("host", "127.0.0.1")
    save_runtime_ports(PROJECT_ROOT, web_port=chosen_port, host=str(data["web"]["host"]))

    config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"\nบันทึกการตั้งค่าลง {config_path.name} เรียบร้อยแล้ว!")
    print(f"  Provider : {selected}")
    print(f"  Endpoint : {base_url}")
    print(f"  Model    : {model_name}")
    print("\nเริ่มใช้งานได้เลยด้วย: ./start_mac_linux.sh (Web) หรือ ./start_tui.sh (TUI)")
    return 0


def main() -> int:
    if not check_dependencies():
        return 1

    DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"
    parser = argparse.ArgumentParser(description="One-Command Launcher for Zero Black-Box Multi-Agent Coding Tool")
    parser.add_argument("--workspace", type=str, default=".", help="โฟลเดอร์โปรเจกต์เป้าหมาย (ค่าเริ่มต้นคือโฟลเดอร์ปัจจุบัน)")
    parser.add_argument("--port", type=int, default=None, help="พอร์ตของหน้าเว็บ (ค่าเริ่มต้น: ใช้พอร์ตล่าสุดที่จำไว้ หรือ 8765 และสลับอัตโนมัติถ้าชน)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host ของหน้าเว็บ")
    parser.add_argument("--config", type=str, default=str(DEFAULT_CONFIG), help="ไฟล์ config.yaml")
    parser.add_argument("--tui", action="store_true", help="เปิดใช้งานในโหมด TUI (เลื่อนเมาส์ + ล็อก Dashboard + คีย์ลัด)")
    parser.add_argument("--cli", action="store_true", help="เปิดใช้งานในโหมด TUI / Rich Terminal")
    parser.add_argument("--plain-cli", action="store_true", help="เปิดโหมด CLI พื้นฐานแบบไม่ใช้ TUI")
    parser.add_argument("--setup", action="store_true", help="เปิดวิซาร์ดตั้งค่า Endpoint / API Key / โมเดล")
    parser.add_argument("--test", action="store_true", help="รันชุดทดสอบอัตโนมัติทั้งหมด")
    parser.add_argument("--update", type=str, default="", help="อัปเดตเฉพาะโค้ดจากไฟล์ .zip หรือโฟลเดอร์เวอร์ชันใหม่ (ไม่ทับ config/ความจำ/โปรไฟล์)")
    parser.add_argument("--api-only", action="store_true", help="รันเป็น Headless Core API 100% (สำหรับเชื่อมต่อกับแอปมือถือ/เว็บแอปภายนอก)")
    parser.add_argument("--open", action="store_true", help="เปิดเบราว์เซอร์ให้อัตโนมัติ")
    args = parser.parse_args()

    if args.setup:
        return run_setup_wizard(Path(args.config))

    if args.update:
        from src.updater import apply_safe_update
        res = apply_safe_update(PROJECT_ROOT, source_path=args.update)
        print(res['message'])
        if res.get('backup_path'):
            print(f"Backup saved at: {res['backup_path']}")
        return 0

    if args.test:
        return subprocess.call([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=str(PROJECT_ROOT))

    safe_ws = resolve_workspace(args.workspace)

    if args.plain_cli:
        from src.main import main as cli_main
        return cli_main(["--workspace", safe_ws, "--config", args.config])

    if args.tui or args.cli:
        from src.tui import main as tui_main
        return tui_main(["--workspace", safe_ws, "--config", args.config])

    from src.web.server import main as web_main
    web_argv = ["--workspace", safe_ws, "--config", args.config, "--host", args.host]
    if args.port is not None:
        web_argv.extend(["--port", str(args.port)])
    if args.open:
        web_argv.append("--open")
    if args.api_only:
        web_argv.append("--api-only")
    return web_main(web_argv)


if __name__ == "__main__":
    sys.exit(main())
