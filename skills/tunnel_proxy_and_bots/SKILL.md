---
name: tunnel_proxy_and_bots
description: Manage local ports, Cloudflare/ngrok Tunnels, Reverse Proxy routes for Prisma & unrelated apps, Multi-Profile Telegram bots, and Selectable Auto-Start end-to-end.
---

# Tunnel, Ports, Reverse Proxy & Multi-Bot Operations Playbook

Use this skill whenever the user asks you to check/configure ports, expose services via Cloudflare Tunnel or ngrok, set up Reverse Proxy routes for other apps (e.g. n8n, Hermes, local web apps), connect Telegram bots per profile, or enable Auto-Start.

## 1. Inspect Current State & Ports First
1. Call `manage_tunnel(action="status")` to see current mode (`none`/`builtin`/`standalone`/`external`), provider, active `https://` Public URL, Watchdog status, installed binaries (`cloudflared`/`ngrok`), Standalone Hub status, and existing Reverse Proxy routes.
2. Call `manage_tunnel(action="check_ports", ports=[8765, 8000, 8080, 3000, 5678])` (or any custom ports the user mentions) to verify which local ports are listening or free before binding routes or changing `standalone_port` / `prisma_port`.

## 2. Configure & Run Tunnels (Single Free Tunnel for the Whole Machine)
- **Cloudflare Quick Tunnel (free, zero domain)**:
  `manage_tunnel(action="configure", mode="builtin", provider="cloudflared_quick")` → `manage_tunnel(action="start")`
- **Cloudflare Named Tunnel (permanent domain via Token)**:
  `manage_tunnel(action="configure", mode="builtin", provider="cloudflared_token", cloudflared_token="<TOKEN>", public_base_url="https://<your-domain>")` → `manage_tunnel(action="start")`
- **ngrok (supports 1 Free Static Domain)**:
  `manage_tunnel(action="configure", mode="builtin", provider="ngrok", ngrok_domain="<your.ngrok-free.app>")` → `manage_tunnel(action="start")`
- **Standalone Zero-Downtime Gateway (`tunnel_hub.py` on port 8000)**:
  Set `mode="standalone"`, `standalone_port=8000`, `prisma_port=8765`. Unrelated apps stay online even when Prisma restarts.
- **BYO External Domain / Existing Tunnel**:
  `manage_tunnel(action="configure", mode="external", provider="external", public_base_url="https://<existing-domain>")`

## 3. Reverse Proxy Routes for Unrelated Local Apps / Webhooks
- Add or update any local app route via:
  `manage_tunnel(action="add_route", route_name="n8n", path_prefix="/proxy/n8n", target_url="http://127.0.0.1:5678", strip_prefix=true, description="n8n webhook")`
- Always verify the target port is listening (`check_ports`) and report the full public URL (`https://<domain>/proxy/<name>`) back to the user.

## 4. Multi-Profile Telegram Bots (1 Bot per Profile)
- When the user gives a Telegram Bot Token, call:
  `manage_channel(action="configure", channel_type="telegram", bot_token="<TOKEN>", enabled=true, mode="polling")`
  - Leaving `default_role` empty automatically binds to your currently active profile; leaving `name` empty auto-names it `tg_<profile>`.
  - Always follow up with `manage_channel(action="diagnose", name="<channel_name>")` to verify `@bot_username` (`getMe`), `getWebhookInfo`, duplicate-token conflicts (HTTP 409), and live polling status before telling the user it is ready!
- To switch all enabled Telegram bots to Webhook mode using the active Tunnel URL:
  `manage_tunnel(action="bind_all_telegram_webhooks")`

## 5. Selectable Auto-Start (In-App & OS Boot)
- Configure in-app auto-boot toggles via:
  `manage_autostart(action="configure", auto_start_telegram=true, auto_start_tunnel=true, auto_bind_webhooks=true, auto_start_standalone_hub=false, auto_start_cron=true, auto_start_hot_reload=true)`
- Enable/disable user-level OS boot services (no `sudo` required) via:
  `manage_autostart(action="set_os_autostart", os_service="prisma_web", os_enable=true)` or `os_service="tunnel_hub"`.

## 6. Clean Restart & Recovery Tools
- Restart a stuck Telegram bot poller: `manage_channel(action="restart_polling", name="tg_<profile>")` or restart all Telegram bots at once: `manage_channel(action="restart_all")`.
- Restart the managed Cloudflare/ngrok Tunnel: `manage_tunnel(action="restart")`.
- Cleanly restart the Prisma Web Server itself (saves session, stops pollers/tunnel, re-execs cleanly): `manage_autostart(action="restart_server")`.

## 7. Full Telegram Multimodal & Bot Control (`telegram_action`)
- Incoming Telegram **photos**, **documents (PDF/DOCX/XLSX/TXT/code)**, **voice notes**, **audio**, and **videos** are automatically downloaded and archived under `workspace_memory/uploads/telegram/<bot>/<chat_id>/`.
- Use `telegram_action` to control the Telegram chat directly:
  - Rename room/group: `telegram_action(action="rename_room", title="<new name>")`
  - Recall old files/photos/voice notes from this chat: `telegram_action(action="list_files")` (then read any saved file with `read_file`)
  - Send files/photos/voice/audio back to the user on Telegram: `telegram_action(action="send_document", file_path="...", caption="...")`, `send_photo`, `send_voice`, `send_audio`
  - Pin/unpin messages or inspect chat info: `pin_message`, `unpin_message`, `get_chat_info`, `set_description`
