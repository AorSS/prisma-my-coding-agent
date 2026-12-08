---
name: cron_and_automation
description: Configure AI Cron Jobs, Notifications, Auto-Start, and Self-Evolution
enabled: true
---

# Skill: AI Cron Jobs, Notifications, Auto-Start & Self-Evolution

Load this skill when the user asks to schedule recurring AI tasks, configure OS/Voice notifications, manage Auto-Start services, or adjust Self-Evolution mode.

## 1. AI Cron Jobs
- **Backend Tool**: Use `manage_cron` to create, list, run, pause, or delete scheduled AI tasks.
- **Open & Fill Cron UI**: `manage_all_settings(action="open_ui", target="cron"|"cron_creator"|"profile_cron")` and `fill_ui` with `cron_name`, `cron_type`, `cron_value`, `cron_weekdays`, `cron_notify_channel`, `cron_notify_chat`, `cron_prompt`.

## 2. Notifications, Auto-Start & Self-Evolution
- **Notifications**: Open `"notifications"` (`#settingsNotificationCard`) or `"notifications_popover"` and fill `os_notifications`, `noti_sound`, `noti_voice`, `noti_voice_template`.
- **Auto-Start & OS Boot Service**: Use `manage_autostart` or open `"autostart"` / `"os_autostart"` and fill `autostart_telegram`, `autostart_cron`, `autostart_hot_reload`, `autostart_tunnel`, `autostart_webhook`, `autostart_hub`.
- **Self-Evolution**: Open `"self_evolution"` and fill `evo_mode` (`off`|`prompt`|`background`), `evo_interval`, `evo_group`.
