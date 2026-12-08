"""Self-Management, Cross-Session/Channel Recall & Auto Self-Improvement Toolset."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from src.mcp.mcp_client import MCPServerConfig
from src.translators import list_translators




class ChannelsAndMcpAdminMixin:
    def manage_mcp(
        self,
        action: str,
        name: str = "",
        transport: str = "http",
        target: str = "",
    ) -> str:
        mgr = getattr(self.orch, "mcp_manager", None)
        if mgr is None:
            return "ERROR: MCPManager is not initialized."
        act = action.strip().lower()
        if act == "list":
            return json.dumps(mgr.list_servers(), ensure_ascii=False, indent=2)
        if act == "add":
            if not name or not target:
                return "ERROR: 'name' and 'target' (URL or command) are required."
            cfg = MCPServerConfig(
                name=name.strip(),
                transport=transport.strip().lower(),
                enabled=True,
                url=target if transport.strip().lower() == "http" else "",
                command=target if transport.strip().lower() == "stdio" else "",
            )
            mgr.add_server(cfg)
            return f"OK: Added MCP server '{cfg.name}' ({cfg.transport}). Call manage_mcp('sync') to load tools."
        if act == "enable":
            return mgr.set_enabled(name, True)
        if act == "disable":
            return mgr.set_enabled(name, False)
        if act == "sync":
            res = mgr.sync_tools_into_registry(self.orch.registry)
            return json.dumps(res, ensure_ascii=False, indent=2)
        return f"ERROR: Unknown MCP action '{action}'. Use: list, add, enable, disable, sync."

    def manage_channel(
        self,
        action: str,
        name: str = "",
        channel_type: str = "telegram",
        default_role: str = "",
        enabled: bool = True,
        bot_token: str = "",
        mode: str = "",
        public_base_url: str = "",
        channel_secret: str = "",
        verify_token: str = "",
    ) -> str:
        bridge = getattr(self.orch, "bot_bridge", None)
        if bridge is None:
            return "ERROR: BotBridgeManager is not initialized."
        act = action.strip().lower()
        active_prof = getattr(self.orch, "active_profile", "prisma") or "prisma"

        def _save_channel_yaml(ch_name: str, ch_obj: Any) -> None:
            if self.config_path and self.config_path.exists():
                data = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
                data.setdefault("channels", {})[ch_name] = {
                    "type": ch_obj.type,
                    "enabled": ch_obj.enabled,
                    "bot_token": ch_obj.bot_token,
                    "bot_token_env": ch_obj.bot_token_env,
                    "channel_secret": ch_obj.channel_secret,
                    "verify_token": ch_obj.verify_token,
                    "default_role": ch_obj.default_role,
                    "mode": ch_obj.mode,
                    "public_base_url": ch_obj.public_base_url,
                }
                self.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

        if act == "list":
            return json.dumps(bridge.list_channels(), ensure_ascii=False, indent=2)

        if act == "diagnose":
            target = (name or "").strip()
            if not target:
                # Auto-pick channel bound to active profile, else first telegram channel
                for cname, ccfg in bridge.channels.items():
                    if ccfg.type == "telegram" and (ccfg.default_role or "").lower() == active_prof.lower():
                        target = cname
                        break
                target = target or next((k for k, v in bridge.channels.items() if v.type == "telegram"), "telegram")
            return json.dumps(bridge.diagnose_telegram(target), ensure_ascii=False, indent=2)

        if act == "delete":
            if not name:
                return "ERROR: channel name is required to delete."
            existed = bridge.remove_channel(name)
            if self.config_path and self.config_path.exists():
                data = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
                if isinstance(data.get("channels"), dict) and name in data["channels"]:
                    data["channels"].pop(name, None)
                    self.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
            return f"OK: Deleted channel '{name}'." if existed else f"ERROR: Channel '{name}' not found."

        if act == "start_polling":
            target = (name or f"tg_{active_prof}").strip()
            if target in bridge.channels:
                bridge.channels[target].enabled = True
                bridge.channels[target].mode = "polling"
                _save_channel_yaml(target, bridge.channels[target])
            ok, msg = bridge.start_telegram_polling(target)
            return msg if ok else f"ERROR: {msg}"

        if act == "stop_polling":
            target = (name or f"tg_{active_prof}").strip()
            bridge.stop_telegram_polling(target)
            return f"OK: Stopped Telegram polling for '{target}'."

        if act == "restart_polling":
            target = (name or f"tg_{active_prof}").strip()
            bridge.stop_telegram_polling(target)
            if target in bridge.channels:
                bridge.channels[target].enabled = True
                bridge.channels[target].mode = "polling"
            ok, msg = bridge.start_telegram_polling(target)
            return msg if ok else f"ERROR: {msg}"

        if act == "restart_all":
            bridge.stop_all_telegram_pollers()
            started = bridge.start_all_telegram_pollers()
            return json.dumps({"ok": True, "restarted_channels": started, "count": len(started)}, ensure_ascii=False, indent=2)

        if act == "set_webhook":
            target = (name or f"tg_{active_prof}").strip()
            ok, msg, wh_url = bridge.set_telegram_webhook(target, public_base_url)
            if ok and target in bridge.channels:
                _save_channel_yaml(target, bridge.channels[target])
            return json.dumps({"ok": ok, "message": msg, "webhook_url": wh_url}, ensure_ascii=False, indent=2)

        if act in ("configure", "enable", "disable"):
            # Auto-bind to currently active profile if default_role is omitted or points to legacy missing 'orchestrator'
            resolved_role = (default_role or "").strip()
            if not resolved_role or (
                resolved_role == "orchestrator"
                and not (getattr(self.orch, "profiles_dir", Path("profiles")) / "orchestrator.md").exists()
            ):
                resolved_role = active_prof

            # Auto-name per profile (e.g. tg_prisma, tg_coder) so multiple profiles never overwrite each other!
            ch_name = re.sub(r"[^a-zA-Z0-9_-]+", "", (name or "").strip())
            if not ch_name:
                ch_name = f"tg_{resolved_role}" if (channel_type or "telegram").strip().lower() == "telegram" else f"bot_{resolved_role}"

            existing = bridge.channels.get(ch_name)
            flag = True if act == "enable" else (False if act == "disable" else bool(enabled))
            ch_type = (channel_type or (existing.type if existing else "telegram")).strip().lower()
            ch_mode = (mode or (existing.mode if existing else "polling")).strip().lower()
            if ch_mode not in ("polling", "webhook"):
                ch_mode = "polling"

            # Check duplicate Telegram token collision BEFORE saving/starting!
            effective_token = (bot_token or "").strip() or (existing.resolved_token() if existing else "")
            if ch_type == "telegram" and flag and effective_token:
                conflicts = bridge.find_token_conflicts(ch_name, effective_token)
                if conflicts:
                    c_txt = ", ".join(f"{c['channel']} (@{c['default_role']})" for c in conflicts)
                    return (
                        f"ERROR: Token นี้ถูกใช้งานอยู่แล้วโดยช่องทาง {c_txt} — "
                        "ใน Telegram 1 บอท (1 Token) ใช้ได้ 1 โปรไฟล์เท่านั้น กรุณาสร้างบอทแยกจาก @BotFather "
                        "หรือ disable/delete ช่องทางเดิมก่อนครับ"
                    )

            upd_payload: dict[str, Any] = {
                "type": ch_type,
                "default_role": resolved_role,
                "enabled": flag,
                "mode": ch_mode,
            }
            if bot_token and bot_token.strip():
                upd_payload["bot_token"] = bot_token.strip()
                # Clear stale bot_token_env so OS env var never silently overrides the newly supplied token!
                upd_payload["bot_token_env"] = ""
            if public_base_url:
                upd_payload["public_base_url"] = public_base_url.strip().rstrip("/")
            if channel_secret:
                upd_payload["channel_secret"] = channel_secret
            if verify_token:
                upd_payload["verify_token"] = verify_token

            updated_ch = bridge.update_channel(ch_name, upd_payload)
            _save_channel_yaml(ch_name, updated_ch)

            # LIVE ACTIVATION & VERIFICATION (v67): actually start/stop Telegram polling or bind webhook!
            runtime_note = ""
            if updated_ch.type == "telegram":
                if updated_ch.enabled:
                    if (updated_ch.mode or "polling").lower() == "webhook":
                        bridge.stop_telegram_polling(ch_name)
                        if updated_ch.public_base_url:
                            wh_ok, wh_msg, wh_url = bridge.set_telegram_webhook(ch_name, updated_ch.public_base_url)
                            runtime_note = f" | webhook={wh_ok} ({wh_msg})"
                        else:
                            runtime_note = " | webhook mode enabled (ใส่ public_base_url แล้วเรียก set_webhook เพื่อผูกกับ Tunnel)"
                    else:
                        p_ok, p_msg = bridge.start_telegram_polling(ch_name)
                        runtime_note = f" | polling_started={p_ok} ({p_msg})"
                else:
                    bridge.stop_telegram_polling(ch_name)
                    runtime_note = " | polling_stopped=True"

            return (
                f"OK: Channel '{ch_name}' updated & saved "
                f"(type={updated_ch.type}, role=@{updated_ch.default_role}, mode={updated_ch.mode}, enabled={updated_ch.enabled})"
                f"{runtime_note}"
            )
        if act == "register_commands":
            ok, msg = bridge.register_telegram_commands(name or f"tg_{active_prof}")
            return msg if ok else f"ERROR: {msg}"
        return (
            f"ERROR: Unknown channel action '{action}'. "
            "Use: list, configure, enable, disable, diagnose, start_polling, stop_polling, set_webhook, register_commands, delete."
        )

    def telegram_action(
        self,
        action: str,
        bot_name: str = "",
        chat_id: str = "",
        text: str = "",
        file_path: str = "",
        caption: str = "",
        title: str = "",
        message_id: int | None = None,
        limit: int = 20,
    ) -> str:
        bridge = getattr(self.orch, "bot_bridge", None)
        if bridge is None:
            return "ERROR: BotBridgeManager is not initialized."
        res = bridge.telegram_api_action(
            action=action,
            bot_name=bot_name,
            chat_id=chat_id or None,
            text=text,
            file_path=file_path,
            caption=caption,
            title=title,
            message_id=message_id,
            limit=limit,
        )
        return json.dumps(res, ensure_ascii=False, indent=2)

