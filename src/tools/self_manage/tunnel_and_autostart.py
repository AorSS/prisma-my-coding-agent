"""Self-Management, Cross-Session/Channel Recall & Auto Self-Improvement Toolset."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from src.mcp.mcp_client import MCPServerConfig
from src.translators import list_translators




class TunnelAndAutostartAdminMixin:
    def manage_tunnel(
        self,
        action: str = "status",
        mode: str = "",
        provider: str = "",
        public_base_url: str = "",
        cloudflared_token: str = "",
        token: str = "",
        ngrok_domain: str = "",
        standalone_port: int = 0,
        prisma_port: int = 0,
        ports: list[int] | None = None,
        route_name: str = "",
        path_prefix: str = "",
        target_url: str = "",
        strip_prefix: bool = True,
        enabled: bool = True,
        description: str = "",
    ) -> str:
        tm = getattr(self.orch, "tunnel_manager", None)
        if tm is None:
            return "ERROR: TunnelProxyManager is not initialized."
        act = (action or "status").strip().lower()
        if act == "status":
            return json.dumps(tm.get_status(), ensure_ascii=False, indent=2)
        if act == "check_ports":
            import socket as _sock
            check_list = [int(p) for p in (ports or [tm.prisma_port, tm.standalone_port, 8080, 3000, 5678]) if 1 <= int(p) <= 65535]
            results = []
            for port_num in check_list:
                s = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
                s.settimeout(0.35)
                try:
                    in_use = s.connect_ex(("127.0.0.1", port_num)) == 0
                finally:
                    s.close()
                results.append({"port": port_num, "status": "listening" if in_use else "free"})
            return json.dumps({"ok": True, "ports": results}, ensure_ascii=False, indent=2)
        if act == "configure":
            upd: dict[str, Any] = {}
            if mode:
                upd["mode"] = mode
            if provider:
                upd["provider"] = provider
            if public_base_url:
                upd["public_base_url"] = public_base_url
            eff_tok = cloudflared_token or token
            if eff_tok:
                upd["cloudflared_token"] = eff_tok
            if ngrok_domain:
                upd["ngrok_domain"] = ngrok_domain
            if standalone_port and int(standalone_port) > 0:
                upd["standalone_port"] = int(standalone_port)
            if prisma_port and int(prisma_port) > 0:
                upd["prisma_port"] = int(prisma_port)
            st = tm.update_config(upd)
            return json.dumps({"ok": True, "status": st}, ensure_ascii=False, indent=2)
        if act == "start":
            ok, msg, url = tm.start_tunnel()
            return json.dumps({"ok": ok, "message": msg, "public_url": url, "status": tm.get_status()}, ensure_ascii=False, indent=2)
        if act == "stop":
            ok, msg = tm.stop_tunnel()
            return json.dumps({"ok": ok, "message": msg}, ensure_ascii=False, indent=2)
        if act == "restart":
            tm.stop_tunnel()
            ok, msg, url = tm.start_tunnel()
            return json.dumps({"ok": ok, "message": msg, "public_url": url, "status": tm.get_status()}, ensure_ascii=False, indent=2)
        if act == "add_route":
            ok, msg, _ = tm.upsert_route(
                name=route_name,
                target_url=target_url,
                path_prefix=path_prefix,
                strip_prefix=strip_prefix,
                enabled=enabled,
                description=description,
            )
            return json.dumps({"ok": ok, "message": msg, "routes": tm.get_status()["routes"]}, ensure_ascii=False, indent=2)
        if act == "delete_route":
            ok = tm.delete_route(route_name)
            return f"OK: Deleted route '{route_name}'." if ok else f"ERROR: Route '{route_name}' not found."
        if act == "bind_all_telegram_webhooks":
            base = (public_base_url or tm.active_public_url()).strip().rstrip("/")
            if not base.startswith("https://"):
                return "ERROR: ยังไม่มี HTTPS Public URL — กรุณาเปิด Tunnel หรือระบุ public_base_url (https://...) ก่อนครับ"
            bridge = getattr(self.orch, "bot_bridge", None)
            if bridge is None:
                return "ERROR: BotBridgeManager is not initialized."
            results = []
            for cname, cfg in list(bridge.channels.items()):
                if cfg.type == "telegram" and cfg.enabled:
                    ok, msg, wh = bridge.set_telegram_webhook(cname, base)
                    results.append({"channel": cname, "ok": ok, "message": msg, "webhook_url": wh})
            return json.dumps({"ok": True, "public_base_url": base, "results": results}, ensure_ascii=False, indent=2)
        return f"ERROR: Unknown tunnel action '{action}'. Use: status, configure, start, stop, add_route, delete_route, bind_all_telegram_webhooks."

    def manage_autostart(
        self,
        action: str = "status",
        auto_start_telegram: bool | None = None,
        auto_start_cron: bool | None = None,
        auto_start_hot_reload: bool | None = None,
        auto_start_tunnel: bool | None = None,
        auto_bind_webhooks: bool | None = None,
        auto_start_standalone_hub: bool | None = None,
        os_service: str = "",
        os_enable: bool = True,
    ) -> str:
        am = getattr(self.orch, "autostart_manager", None)
        if am is None:
            return "ERROR: AutostartManager is not initialized."
        act = (action or "status").strip().lower()
        if act == "status":
            return json.dumps(am.get_full_status(), ensure_ascii=False, indent=2)
        if act == "configure":
            upd = {
                "auto_start_telegram": auto_start_telegram,
                "auto_start_cron": auto_start_cron,
                "auto_start_hot_reload": auto_start_hot_reload,
                "auto_start_tunnel": auto_start_tunnel,
                "auto_bind_webhooks": auto_bind_webhooks,
                "auto_start_standalone_hub": auto_start_standalone_hub,
            }
            flags = am.update_flags(upd)
            return json.dumps({"ok": True, "flags": flags}, ensure_ascii=False, indent=2)
        if act == "set_os_autostart":
            ok, msg, st = am.set_os_autostart(os_service, bool(os_enable))
            return json.dumps({"ok": ok, "message": msg, "os_autostart": st}, ensure_ascii=False, indent=2)
        if act == "restart_server":
            cb = getattr(self.orch, "_server_restart_callback", None)
            if callable(cb):
                cb()
                return json.dumps({"ok": True, "message": "กำลังรีสตาร์ท Prisma Server อย่างปลอดภัยใน 1 วินาที..."}, ensure_ascii=False)
            return json.dumps({"ok": False, "message": "โหมดปัจจุบันไม่ได้รันผ่าน Web Server จึงไม่สามารถสั่งรีสตาร์ทอัตโนมัติได้"}, ensure_ascii=False)
        return f"ERROR: Unknown autostart action '{action}'. Use: status, configure, set_os_autostart."

