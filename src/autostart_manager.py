"""Selectable Auto-Start Manager for Prisma (In-App Services + OS Boot User Services)."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any


DEFAULT_AUTOSTART_FLAGS: dict[str, bool] = {
    "auto_start_telegram": True,
    "auto_start_cron": True,
    "auto_start_hot_reload": True,
    "auto_start_tunnel": False,
    "auto_bind_webhooks": False,
    "auto_start_standalone_hub": True,
}


class AutostartManager:
    """Manages selectable in-app auto-start flags and user-level OS boot services (no sudo needed)."""

    def __init__(
        self,
        state_path: str | Path,
        project_root: str | Path,
        workspace_root: str | Path | None = None,
        config_path: str | Path | None = None,
        web_port: int = 8765,
        hub_port: int = 8000,
    ) -> None:
        self.state_path = Path(state_path)
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.project_root = Path(project_root).resolve()
        self.workspace_root = Path(workspace_root).resolve() if workspace_root else self.project_root
        self.config_path = Path(config_path).resolve() if config_path else (self.project_root / "config.yaml")
        self.web_port = int(web_port or 8765)
        self.hub_port = int(hub_port or 8000)
        self._lock = threading.RLock()
        self.flags: dict[str, bool] = dict(DEFAULT_AUTOSTART_FLAGS)
        self.load()

    def load(self) -> dict[str, bool]:
        with self._lock:
            if self.state_path.exists():
                try:
                    data = json.loads(self.state_path.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        for k in DEFAULT_AUTOSTART_FLAGS:
                            if k in data:
                                self.flags[k] = bool(data[k])
                except Exception:
                    pass
            return dict(self.flags)

    def save(self) -> None:
        with self._lock:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(
                json.dumps(self.flags, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def update_flags(self, updates: dict[str, Any]) -> dict[str, bool]:
        with self._lock:
            for k in DEFAULT_AUTOSTART_FLAGS:
                if k in updates and updates[k] is not None:
                    self.flags[k] = bool(updates[k])
            self.save()
            return dict(self.flags)

    def get_flag(self, key: str) -> bool:
        with self._lock:
            return bool(self.flags.get(key, DEFAULT_AUTOSTART_FLAGS.get(key, False)))

    # --- User-level OS Boot Auto-Start (Linux systemd --user / macOS LaunchAgent / Windows Startup) ---

    @staticmethod
    def _os_kind() -> str:
        s = platform.system().lower()
        if "linux" in s:
            return "linux"
        if "darwin" in s:
            return "macos"
        if "windows" in s:
            return "windows"
        return s

    def _service_file_path(self, service: str) -> Path:
        os_k = self._os_kind()
        home = Path.home()
        if os_k == "linux":
            unit_name = "prisma-web.service" if service == "prisma_web" else "prisma-tunnel-hub.service"
            return home / ".config" / "systemd" / "user" / unit_name
        if os_k == "macos":
            plist_name = "com.prisma.web.plist" if service == "prisma_web" else "com.prisma.tunnelhub.plist"
            return home / "Library" / "LaunchAgents" / plist_name
        # Windows Startup folder
        bat_name = "PrismaWebAutoStart.bat" if service == "prisma_web" else "PrismaTunnelHubAutoStart.bat"
        return home / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / bat_name

    def _build_exec_cmd(self, service: str) -> list[str]:
        py = sys.executable or "python3"
        if service == "prisma_web":
            return [
                py,
                str(self.project_root / "run.py"),
                "--web",
                "--port",
                str(self.web_port),
                "--workspace",
                str(self.workspace_root),
                "--config",
                str(self.config_path),
            ]
        return [
            py,
            str(self.project_root / "tunnel_hub.py"),
            "--port",
            str(self.hub_port),
            "--prisma-port",
            str(self.web_port),
            "--tunnel",
        ]

    def _render_service_content(self, service: str) -> str:
        os_k = self._os_kind()
        cmd = self._build_exec_cmd(service)
        desc = "Prisma Multi-Agent AI Web Control Center" if service == "prisma_web" else "Prisma Standalone Tunnel & Reverse Proxy Hub"
        if os_k == "linux":
            exec_line = " ".join(f'"{c}"' if " " in c else c for c in cmd)
            return (
                "[Unit]\n"
                f"Description={desc}\n"
                "After=network-online.target\n"
                "Wants=network-online.target\n\n"
                "[Service]\n"
                "Type=simple\n"
                f"WorkingDirectory={self.project_root}\n"
                f"ExecStart={exec_line}\n"
                "Restart=on-failure\n"
                "RestartSec=4\n\n"
                "[Install]\n"
                "WantedBy=default.target\n"
            )
        if os_k == "macos":
            label = "com.prisma.web" if service == "prisma_web" else "com.prisma.tunnelhub"
            args_xml = "\n".join(f"    <string>{c}</string>" for c in cmd)
            return (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                '<plist version="1.0"><dict>\n'
                f"  <key>Label</key><string>{label}</string>\n"
                f"  <key>WorkingDirectory</key><string>{self.project_root}</string>\n"
                f"  <key>ProgramArguments</key><array>\n{args_xml}\n  </array>\n"
                "  <key>RunAtLoad</key><true/>\n"
                "  <key>KeepAlive</key><true/>\n"
                "</dict></plist>\n"
            )
        # Windows Startup .bat
        quoted = " ".join(f'"{c}"' for c in cmd)
        return f'@echo off\ncd /d "{self.project_root}"\nstart "" /B {quoted}\n'

    def get_os_autostart_status(self) -> dict[str, Any]:
        os_k = self._os_kind()
        services: dict[str, Any] = {}
        for svc in ("prisma_web", "tunnel_hub"):
            fp = self._service_file_path(svc)
            services[svc] = {
                "installed": fp.exists(),
                "path": str(fp),
            }
        return {
            "os": os_k,
            "services": services,
        }

    def set_os_autostart(self, service: str, enable: bool) -> tuple[bool, str, dict[str, Any]]:
        if service not in ("prisma_web", "tunnel_hub"):
            return False, f"ไม่รู้จักบริการ '{service}' (รองรับ prisma_web และ tunnel_hub)", self.get_os_autostart_status()
        os_k = self._os_kind()
        fp = self._service_file_path(service)
        unit_name = fp.name
        try:
            if enable:
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(self._render_service_content(service), encoding="utf-8")
                note = f"สร้างไฟล์ Auto-Start แล้วที่ {fp}"
                if os_k == "linux" and shutil.which("systemctl"):
                    r1 = subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, text=True, timeout=5)
                    r2 = subprocess.run(["systemctl", "--user", "enable", unit_name], capture_output=True, text=True, timeout=5)
                    if r1.returncode == 0 and r2.returncode == 0:
                        note = f"เปิดใช้งาน systemd user service ({unit_name}) อัตโนมัติตอนเปิดเครื่องเรียบร้อยแล้ว"
                    else:
                        note += f" (รันคำสั่ง: systemctl --user daemon-reload && systemctl --user enable --now {unit_name})"
                return True, note, self.get_os_autostart_status()
            else:
                if os_k == "linux" and shutil.which("systemctl"):
                    subprocess.run(["systemctl", "--user", "disable", "--now", unit_name], capture_output=True, text=True, timeout=5)
                if fp.exists():
                    fp.unlink()
                if os_k == "linux" and shutil.which("systemctl"):
                    subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, text=True, timeout=5)
                return True, f"ปิดและลบ Auto-Start ตอนเปิดเครื่องสำหรับ {service} แล้ว", self.get_os_autostart_status()
        except Exception as exc:
            return False, f"ตั้งค่า OS Auto-Start ไม่สำเร็จ: {exc}", self.get_os_autostart_status()

    def get_full_status(self) -> dict[str, Any]:
        return {
            "flags": self.load(),
            "os_autostart": self.get_os_autostart_status(),
        }
