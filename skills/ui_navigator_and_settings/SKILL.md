---
name: ui_navigator_and_settings
description: Navigate UI screens, fill forms, and update settings
enabled: true
---

# Skill: Universal UI Navigator & Live Settings Control

Load this skill only when the user asks to open/show any UI screen, find where a setting is, fill values into a form, or change system/profile/voice/appearance settings.

## 1. Core Tool: `manage_all_settings`
- **Inspect everything**: `manage_all_settings(action="read_all")` returns current timezone, flow, limits, security, self-evolution, voice config, avatar, saved models, capability loops, and `ui_targets`.
- **Discover all 80+ targets & field IDs**: `manage_all_settings(action="list_ui_targets")` returns `_UI_TARGET_MAP`, `_UI_FIELD_CATALOG`, and `_UI_FIELD_ALIASES`.

## 2. Open & Highlight Any UI Screen (`open_ui`)
- Call `manage_all_settings(action="open_ui", target="<target_name_or_css_selector>")`.
- **Settings Panes & Sub-Cards**: `models`, `easy_setup`, `quick_setup`, `saved_models`, `clone_profile`, `key_vault`, `capability_loops`, `rotation_mode`, `cooldown`, `fallback`, `key_stats`, `profiles`, `new_profile`, `profile_cron`, `avatar`, `voice`, `voice_asr`, `voice_keys`, `visualizer`, `bots`, `telegram`, `new_bot`, `mcp`, `new_mcp`, `tunnel`, `proxy`, `new_proxy_route`, `tunnel_logs`, `autostart`, `notifications`, `cron`, `self_evolution`, `security`, `token_budget`, `api_tokens`, `yaml`, `translators`, `update`, `dev_mode`, `timezone`, `language`, `backup`, `cloud_update`, `manual_update`, `settings_logs`, `about`, `docs`, `settings_scope`, `global_update_bar`, `saved_models_clone`, `os_autostart`.
- **App-Wide Modals, Drawers, Popovers & Tabs**: `chat`, `new_session`, `session_search`, `session_filters`, `voice_mode`, `voice_chat`, `voice_present`, `voice_quick_settings`, `voice_aec`, `wallpaper`, `avatar_modal`, `rooms`, `group_invite`, `global_search`, `cmd_palette`, `onboarding`, `cron_creator`, `stage_board`, `stage_3d_map`, `stage_3d_inspector`, `stage_3d_model`, `stage_present`, `stage_activity`, `drawer_queue`, `drawer_memory`, `memory_anchors`, `drawer_ckpt`, `knowledge_graph`, `drawer_logs`, `live_exec`, `notifications_popover`, `running_jobs`, `more_menu`, `skills`, `skill_create`, `skill_import`, `skill_copy`, `skill_editor`, `plan`, `logs`, `audit_logs`, `exec_logs`, `verify_logs`, `voice_new_menu`, `model3d_more`, `preview_modal`, `approval_modal`, `polish_modal`, `raw_logs_drawer`, `room_prompt_btn`, `sidebar_sessions`.
- **Direct CSS Selector**: Pass `target="#anyElementId"` and the frontend auto-reveals its enclosing modal, tab, drawer, or `<details>` accordion.

## 3. Fill Any Form Field Live (`fill_ui` or `open_ui` + `fields`)
- Pass `data_json='{"fields": {"<alias_or_#id>": <value>}}'` to `fill_ui` (or together with `open_ui` to open and pre-fill in one step).
- **Supported Controls**: Text/password/number/URL inputs, `<textarea>`, checkboxes, radio buttons, `<input type="range">` sliders, color pickers, `<select>` dropdowns (with smart fuzzy label matching), and safe non-destructive toggle pills.
- **Common Friendly Aliases**: `provider`, `protocol`, `base_url`, `api_key`, `model`, `model_label`, `timezone`, `dev_mode`, `github_repo`, `gdrive_folder`, `max_request_tokens`, `max_context_tokens`, `compact_pct`, `keep_recent_turns`, `flow_timeout`, `allow_external_read`, `allow_external_write`, `auto_approve_shell`, `voice_mode`, `voice_lang`, `voice_name`, `visualizer`, `speaker_boost`, `auto_speak`, `barge_in`, `aec_strength`, `aec_ai_delay`, `aec_mic_delay`, `wallpaper_prompt`, `wallpaper_opacity`, `wallpaper_blur`, `avatar_emoji`, `avatar_color`, `evo_mode`, `cron_name`, `cron_prompt`, `chat_input`, `voice_chat_input`, `ob_api_key`, `ob_model`, `settings_scope_profile`, `adv_mode_toggle`, `clone_source_profile`, `chat_model`, `stage_mode`, `model3d_preset`, `profile_editor`, `plan_goal`.

## 3b. Trigger Safe UI Buttons & Toggles (`click_ui`)
- Call `manage_all_settings(action="click_ui", target="<click_alias_or_#buttonId>")` to click safe non-destructive buttons/tabs/filters (e.g. `easy_mode`, `advanced_mode`, `save_all_loops`, `check_cloud_update`, `voice_toggle_mic`, `voice_aec_auto`, `stage_3d_spin_toggle`, `skills_filter_private`, `toggle_sidebar`, `scroll_chat_bottom`).

## 4. Direct Backend, Media & Appearance Actions
- `set_system`: Update `config.yaml` (`section`, `key`, `value`, or `data_json`) with instant hot-reload.
- `set_profile_avatar`: Set profile avatar via `image_path`, `image_data_url`, `emoji`, or `color`.
- `set_wallpaper`: Set chat wallpaper via `image_path`, `image_data_url`, `opacity`, `blur`, or `clear=true`.
- `set_ui`: Toggle `theme` (`light`/`dark`), `lang`, `dev_mode`, `visualizer_style`, `speaker_boost`, `raw_mic`, or `webrtc_aec3`.

## 5. Hard Safety Rule
- **Factory Reset / Restore Defaults is STRICTLY FORBIDDEN for AI.** Never attempt to trigger `#btnResetProfCfg`, `resetProfileDefaults`, `factory_reset`, `restore_defaults`, or destructive wipe/delete controls. Instruct the user to click `Reset to Backend Defaults` manually if they ever request a reset.
