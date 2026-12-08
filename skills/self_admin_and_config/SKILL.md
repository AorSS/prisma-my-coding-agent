---
name: self_admin_and_config
description: Self-configure API providers, models, token limits, flow mode/depth, timeout, security, and bots
enabled: true
---

# Skill: Full Self-Administration (Web-UI Parity)
- Use `manage_config` to inspect (`read`) or update (`set_flow`, `set_tokens`, `set_security`, `set_provider`, `set_value`) any setting in `config.yaml` with instant live Hot-Reload.
- Use `switch_model` to change models per role or profile, and `manage_channel` to configure or bind profiles to Telegram/LINE/Facebook/Custom bots.
- Use `manage_tunnel` (including `check_ports`, `add_route`, `start`, `stop`, `bind_all_telegram_webhooks`) to manage ports, Cloudflare/ngrok Tunnels, and Reverse Proxy routes.
- Use `manage_autostart` to configure selectable in-app Auto-Start flags and OS boot services (`prisma_web` / `tunnel_hub`).
- For navigating any UI screen, filling live forms, or setting avatar/wallpaper, load `ui_navigator_and_settings` and use `manage_all_settings`.
