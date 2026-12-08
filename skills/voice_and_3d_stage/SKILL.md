---
name: voice_and_3d_stage
description: Control Voice Mode, AEC audio, visualizers, 3D Stage, and Present boards
enabled: true
---

# Skill: Voice Mode, AEC Audio & 3D Stage Control

Load this skill when the user asks to configure Voice Mode, audio/echo cancellation, voice visualizers, 3D Map, 3D CAD Studio, or Present Board.

## 1. Voice Mode & Quick Settings
- **Open Voice Screens**: `manage_all_settings(action="open_ui", target="voice_mode"|"voice_chat"|"voice_present"|"voice_quick_settings"|"voice_aec"|"voice_new_menu"|"voice"|"voice_asr"|"voice_keys"|"visualizer")`.
- **Update Voice & Audio Live**:
  - `manage_all_settings(action="set_ui", data_json='{"visualizer_style": "classic"|"prism"|"orb"|"crystal"|"mesh"|"halo", "speaker_boost": true, "raw_mic": true, "webrtc_aec3": true}')`.
  - Fill Quick Settings / AEC sliders live: `manage_all_settings(action="fill_ui", target="voice_quick_settings", data_json='{"fields": {"vqs_voice_name": "Kore", "vqs_voice_lang": "th", "aec_enabled": true, "aec_strength": 85, "aec_ai_delay": 180, "aec_mic_delay": 40}}')`.

## 2. 3D Stage Board, CAD Studio & Present Board
- **Open Stage Views**: `manage_all_settings(action="open_ui", target="stage_board"|"stage_3d_map"|"stage_3d_inspector"|"stage_3d_model"|"model3d_more"|"stage_present"|"stage_activity")`.
- **Filter & Control Stage UI**: Use `fill_ui` with `stage_auto_follow`, `stage_mode`, `stage_profile_filter`, `stage_3d_search`, `model3d_preset`, `model3d_style`.
- **Edit 3D Scenes & Present Content**: Use `edit_3d_scene` for incremental Three.js CAD edits and `manage_stage_board` for rich Present Board diagrams, charts, or HTML/Markdown views.

- **Presenting Images or Notes on Present Board**: When the user explicitly asks to show an image, gallery, or note on the Present Board, call `manage_stage_board(action='present_add', title=..., kind='image'|'html'|'markdown', content=..., user_pin=True)`. Always check the tool's `OK:` return value before telling the user it is displayed.
