"""Full Settings, Profile Media (Avatar/Wallpaper), UI Navigation & Safety Guard Mixin."""

from __future__ import annotations

import base64
import json
import logging
import mimetypes
from pathlib import Path
from typing import Any

import yaml


_FORBIDDEN_RESET_TOKENS = {
    "factory_reset",
    "reset_defaults",
    "reset_profile_defaults",
    "restore_factory",
    "restore_defaults",
    "reset_all",
    "wipe_all",
    "hard_reset",
    "restore_backend_defaults",
    "btnresetprofcfg",
    "resetprofiledefaults",
}

_UI_TARGET_MAP: dict[str, dict[str, str]] = {
    # Settings Modal: AI Models & Key Vault
    "models": {"pane": "models", "selector": "#sm-pane-models"},
    "ai_models": {"pane": "models", "selector": "#sm-pane-models"},
    "easy_setup": {"pane": "models", "selector": "#easyProviderCards"},
    "quick_setup": {"pane": "models", "selector": "#quickApiKey"},
    "saved_models": {"pane": "models", "selector": "#savedModelsCard"},
    "clone_profile": {"pane": "models", "selector": "#cloneProfileBar"},
    "key_vault": {"pane": "models", "selector": "#kvVaultAcc"},
    "capability_loops": {"pane": "models", "selector": "#kvCapabilityLoopsContainer"},
    "loops": {"pane": "models", "selector": "#kvCapabilityLoopsContainer"},
    "key_rotation": {"pane": "models", "selector": "#kvCapabilityLoopsContainer"},
    "rotation_mode": {"pane": "models", "selector": "#kvRotModeGroup"},
    "cooldown": {"pane": "models", "selector": "#kvCd429"},
    "fallback": {"pane": "models", "selector": "#kvFallbackAcc"},
    "key_stats": {"pane": "models", "selector": "#kvStatsAcc"},
    # Settings Modal: Profiles & Voice
    "profiles": {"pane": "profiles", "selector": "#sm-pane-profiles"},
    "new_profile": {"pane": "profiles", "selector": "#newProfName"},
    "profile_cron": {"pane": "profiles", "selector": "#profileCronList"},
    "avatar": {"pane": "profiles", "selector": "#settingsAvatarCard"},
    "voice": {"pane": "voice", "selector": "#voiceSettingsCard"},
    "voice_asr": {"pane": "voice", "selector": "#voiceAsrDedicatedBox"},
    "voice_keys": {"pane": "voice", "selector": "#kvVoiceAcc"},
    "visualizer": {"pane": "voice", "selector": "#voiceVizSettingsBox"},
    "voice_viz": {"pane": "voice", "selector": "#voiceVizSettingsBox"},
    "voice_viz_picker": {"pane": "voice", "selector": "#voiceVizStylePicker"},
    # Settings Modal: Bots, MCP, Tunnel & Proxy
    "bots": {"pane": "bots", "selector": "#botsList"},
    "telegram": {"pane": "bots", "selector": "#botChannelName"},
    "new_bot": {"pane": "bots", "selector": "#botChannelName"},
    "mcp": {"pane": "mcp", "selector": "#mcpList"},
    "new_mcp": {"pane": "mcp", "selector": "#mcpName"},
    "tunnel": {"pane": "tunnel", "selector": "#tunnelHubCard"},
    "proxy": {"pane": "tunnel", "selector": "#proxyRoutesList"},
    "new_proxy_route": {"pane": "tunnel", "selector": "#proxyRouteName"},
    "tunnel_logs": {"pane": "tunnel", "selector": "#tunnelLogsWrap"},
    # Settings Modal: Automation, Notifications & Cron
    "autostart": {"pane": "autostart", "selector": "#autostartCard"},
    "automation": {"pane": "autostart", "selector": "#sm-pane-autostart"},
    "notifications": {"pane": "notifications", "selector": "#settingsNotificationCard"},
    "cron": {"pane": "autostart", "selector": "#allCronJobsCard"},
    "self_evolution": {"pane": "autostart", "selector": "#evoModeSelect"},
    # Settings Modal: Security, Tokens, Limits & YAML
    "security": {"pane": "security", "selector": "#cfg-sub-security"},
    "quota": {"pane": "security", "selector": "#cfg-sub-tokens"},
    "token_budget": {"pane": "security", "selector": "#cfg-sub-tokens"},
    "api_tokens": {"pane": "security", "selector": "#smMountTokens"},
    "yaml": {"pane": "security", "selector": "#configEditor"},
    "translators": {"pane": "security", "selector": "#translatorsTable"},
    # Settings Modal: Updates, Dev Mode, Timezone, Backup & About
    "update": {"pane": "update", "selector": "#sm-pane-update"},
    "dev_mode": {"pane": "update", "selector": "#settingsDevModeCard"},
    "timezone": {"pane": "update", "selector": "#settingsTimezoneCard"},
    "time": {"pane": "update", "selector": "#settingsTimezoneCard"},
    "language": {"pane": "update", "selector": "#prismaI18nBackupCard"},
    "backup": {"pane": "update", "selector": "#prismaBackupList"},
    "cloud_update": {"pane": "update", "selector": "#cloudAutoUpdateCard"},
    "manual_update": {"pane": "update", "selector": "#cfg-sub-update"},
    "settings_logs": {"pane": "update", "selector": "#smMountLogs"},
    "about": {"pane": "about", "selector": "#smAboutBrandCard"},
    "docs": {"pane": "about", "selector": "#smAboutDocsCard"},
    # App-wide Modals, Popovers, Drawers, Boards & Views
    "chat": {"pane": "app_chat", "selector": "#chatInput"},
    "new_session": {"pane": "app_chat", "selector": "#newSessTitle"},
    "session_search": {"pane": "app_chat", "selector": "#sessSearch"},
    "session_filters": {"pane": "app_chat", "selector": "#sessFiltersBox"},
    "voice_mode": {"pane": "app_voice_mode", "selector": "#prismaVoiceModal"},
    "voice_chat": {"pane": "app_voice_mode", "selector": "#voiceChatOverlay"},
    "voice_present": {"pane": "app_voice_present", "selector": "#voiceVisualPanel"},
    "voice_quick_settings": {"pane": "voice_quick_settings", "selector": "#voiceQuickSettings"},
    "voice_aec": {"pane": "voice_quick_settings", "selector": "#vqsAdvancedDetails"},
    "wallpaper": {"pane": "wallpaper", "selector": "#chatWallpaperModal"},
    "chat_wallpaper": {"pane": "wallpaper", "selector": "#chatWallpaperModal"},
    "avatar_modal": {"pane": "app_avatar_modal", "selector": "#prismaAvatarModal"},
    "rooms": {"pane": "app_rooms", "selector": "#prismaRoomsModal"},
    "group_rooms": {"pane": "app_rooms", "selector": "#prismaRoomsModal"},
    "group_invite": {"pane": "app_chat", "selector": "#groupInviteSelect"},
    "global_search": {"pane": "app_global_search", "selector": "#topGlobalSearchModal"},
    "search": {"pane": "app_global_search", "selector": "#topGlobalSearchModal"},
    "cmd_palette": {"pane": "app_cmd_palette", "selector": "#prismaCmdPalette"},
    "onboarding": {"pane": "app_onboarding", "selector": "#prismaOnboardingOverlay"},
    "cron_creator": {"pane": "app_cron_creator", "selector": "#cronJobName"},
    "stage_board": {"pane": "app_stage_board", "selector": "#prismaStageBoard"},
    "stage_3d_map": {"pane": "app_stage_3d_map", "selector": "#prisma3DCanvas"},
    "stage_3d_inspector": {"pane": "app_stage_3d_map", "selector": "#prismaFileInspector"},
    "stage_3d_model": {"pane": "app_stage_3d_model", "selector": "#prismaModel3DCanvas"},
    "stage_present": {"pane": "app_stage_present", "selector": "#prismaPresentPane"},
    "stage_activity": {"pane": "app_stage_activity", "selector": "#prismaActivityPane"},
    "inspector": {"pane": "app_drawer_queue", "selector": "#drawer-queue"},
    "drawer_queue": {"pane": "app_drawer_queue", "selector": "#drawer-queue"},
    "drawer_memory": {"pane": "app_drawer_memory", "selector": "#drawer-memory"},
    "memory_inspector": {"pane": "app_drawer_memory", "selector": "#drawer-memory"},
    "memory_anchors": {"pane": "app_drawer_memory", "selector": "#memAnchorInput"},
    "drawer_ckpt": {"pane": "app_drawer_ckpt", "selector": "#drawer-ckpt"},
    "knowledge_graph": {"pane": "app_drawer_ckpt", "selector": "#kgFeed"},
    "drawer_logs": {"pane": "app_drawer_logs", "selector": "#drawer-logs"},
    "live_exec": {"pane": "app_live_exec", "selector": "#liveExecBar"},
    "notifications_popover": {"pane": "app_noti_pop", "selector": "#prismaNotifyPop"},
    "running_jobs": {"pane": "app_running_jobs", "selector": "#runningJobsPop"},
    "more_menu": {"pane": "app_more_menu", "selector": "#moreMenuPop"},
    "skills": {"pane": "app_skills", "selector": "#tab-skills"},
    "skill_create": {"pane": "app_skill_create", "selector": "#skillCreateDrawer"},
    "skill_import": {"pane": "app_skill_import", "selector": "#skillImportDrawer"},
    "skill_copy": {"pane": "app_skill_copy", "selector": "#skillCopyDrawer"},
    "skill_editor": {"pane": "app_skills", "selector": "#skillEditorPane"},
    "plan": {"pane": "app_plan", "selector": "#tab-plan"},
    "logs": {"pane": "app_logs", "selector": "#tab-logs"},
    "audit_logs": {"pane": "app_logs", "selector": "#sysAuditTable"},
    "exec_logs": {"pane": "app_logs", "selector": "#sysExecLogPre"},
    "verify_logs": {"pane": "app_logs", "selector": "#sysVerifyLogPre"},
    "settings_scope": {"pane": "models", "selector": "#cfgScopeBar"},
    "global_update_bar": {"pane": "models", "selector": "#globalCoreSystemBar"},
    "saved_models_clone": {"pane": "models", "selector": "#savedModelsCloneRow"},
    "os_autostart": {"pane": "autostart", "selector": "#osAutostartBox"},
    "voice_new_menu": {"pane": "app_voice_new_menu", "selector": "#voiceNewMenuPop"},
    "model3d_more": {"pane": "app_model3d_more", "selector": "#model3dMorePop"},
    "preview_modal": {"pane": "auto", "selector": "#previewModal"},
    "approval_modal": {"pane": "auto", "selector": "#approvalModal"},
    "polish_modal": {"pane": "auto", "selector": "#prismaPolishModal"},
    "raw_logs_drawer": {"pane": "app_drawer_logs", "selector": "#drawerRawLogPre"},
    "room_prompt_btn": {"pane": "app_chat", "selector": "#btnRoomPrompt"},
    "sidebar_sessions": {"pane": "app_chat", "selector": "#sessionList"},
}

_UI_TARGET_ALIASES: dict[str, str] = {
    "เวลา": "timezone",
    "โซนเวลา": "timezone",
    "รูปโปรไฟล์": "avatar_modal",
    "โปรไฟล์": "profiles",
    "สร้างโปรไฟล์": "new_profile",
    "พื้นหลัง": "wallpaper",
    "วอลเปเปอร์": "wallpaper",
    "เสียง": "voice",
    "โหมดเสียง": "voice_mode",
    "แชทเสียง": "voice_chat",
    "ตั้งค่าเสียงด่วน": "voice_quick_settings",
    "กันเสียงสะท้อน": "voice_aec",
    "ภาพเสียง": "visualizer",
    "โมเดล": "models",
    "ตั้งค่าง่าย": "easy_setup",
    "คลังโมเดล": "saved_models",
    "โคลนโปรไฟล์": "clone_profile",
    "คลังคีย์": "key_vault",
    "ลูป": "capability_loops",
    "สลับคีย์": "capability_loops",
    "คูลดาวน์": "cooldown",
    "สำรองโมเดล": "fallback",
    "สถิติคีย์": "key_stats",
    "บอท": "bots",
    "เทเลแกรม": "telegram",
    "เพิ่มบอท": "new_bot",
    "เพิ่มmcp": "new_mcp",
    "อุโมงค์": "tunnel",
    "พร็อกซี": "proxy",
    "เพิ่มพร็อกซี": "new_proxy_route",
    "ความปลอดภัย": "security",
    "โควต้า": "token_budget",
    "โทเคน": "token_budget",
    "คีย์api": "api_tokens",
    "อัปเดต": "update",
    "อัพเดท": "update",
    "อัปเดตคลาวด์": "cloud_update",
    "โหมดนักพัฒนา": "dev_mode",
    "ภาษา": "language",
    "สำรองข้อมูล": "backup",
    "แจ้งเตือน": "notifications",
    "วิวัฒนาการ": "self_evolution",
    "ตั้งเวลา": "cron",
    "สร้างงานตั้งเวลา": "cron_creator",
    "เอกสาร": "docs",
    "เกี่ยวกับ": "about",
    "ห้องแชทกลุ่ม": "group_rooms",
    "เชิญเข้าห้อง": "group_invite",
    "ค้นหา": "global_search",
    "ค้นหาห้อง": "session_search",
    "ตัวกรองห้อง": "session_filters",
    "คำสั่งลัด": "cmd_palette",
    "แผนที่ 3 มิติ": "stage_3d_map",
    "โมเดล 3 มิติ": "stage_3d_model",
    "พรีเซนต์": "stage_present",
    "กิจกรรม": "stage_activity",
    "ความจำ": "drawer_memory",
    "สมอความจำ": "memory_anchors",
    "คิว": "drawer_queue",
    "ประวัติย้อนกลับ": "drawer_ckpt",
    "กราฟความรู้": "knowledge_graph",
    "ล็อก": "logs",
    "เมนูเพิ่มเติม": "more_menu",
    "งานที่รันอยู่": "running_jobs",
    "ทักษะ": "skills",
    "สกิล": "skills",
    "สร้างสกิล": "skill_create",
    "นำเข้าสกิล": "skill_import",
    "คัดลอกสกิล": "skill_copy",
    "แชท": "chat",
    "สร้างห้องใหม่": "new_session",
    "ตั้งค่าด่วน": "onboarding",
    "ขอบเขตโปรไฟล์": "settings_scope",
    "สลับโปรไฟล์": "settings_scope",
    "เมนูเสียงใหม่": "voice_new_menu",
    "ไม่ระบุตัวตน": "voice_new_menu",
    "รายการห้อง": "sidebar_sessions",
    "พรอมต์ห้อง": "room_prompt_btn",
    "เกลาข้อความ": "polish_modal",
    "อนุมัติคำสั่ง": "approval_modal",
    "เปิดอัตโนมัติระบบ": "os_autostart",
}

_UI_FIELD_ALIASES: dict[str, str] = {
    # Models & Key Vault
    "provider": "#quickProvider",
    "protocol": "#quickProto",
    "base_url": "#quickBaseUrl",
    "api_key": "#quickApiKey",
    "model_label": "#quickModelLabel",
    "key_name": "#quickModelLabel",
    "model": "#quickModel",
    "model_select": "#quickModelSelect",
    "cap_chat": "#smCapChat",
    "cap_voice_live": "#smCapVoiceLive",
    "cap_asr": "#smCapAsr",
    "cap_summary": "#smCapSummary",
    "cap_image": "#smCapImage",
    "cap_video": "#smCapVideo",
    "cooldown_429": "#kvCd429",
    "cooldown_5xx": "#kvCd5xx",
    "fallback_provider": "#kvFbProvider",
    "fallback_model": "#kvFbModel",
    "fallback_key_id": "#kvFbKeyId",
    # Security, Limits & YAML
    "max_request_tokens": "#cfgMaxReqTokens",
    "max_context_tokens": "#cfgMaxCtxTokens",
    "compact_pct": "#cfgCompressPct",
    "keep_recent_turns": "#cfgKeepTurns",
    "flow_timeout": "#cfgFlowTimeout",
    "allow_external_read": "#secExtRead",
    "allow_external_write": "#secExtWrite",
    "auto_approve_shell": "#secAutoShell",
    "yaml": "#configEditor",
    # Timezone, Dev Mode & Cloud Update
    "timezone": "#cfgTimezone",
    "dev_mode": "#chkUpdateDevMode",
    "cloud_source": "#cuSource",
    "cloud_interval": "#cuInterval",
    "gdrive_folder": "#cuGdriveFolder",
    "gdrive_key": "#cuGdriveKey",
    "github_repo": "#cuGithubRepo",
    "github_token": "#cuGithubToken",
    "cloud_auto_check": "#cuAutoCheck",
    "cloud_auto_apply": "#cuAutoApply",
    "update_source_path": "#updateSourcePath",
    # Notifications & Auto-Start & Evolution
    "os_notifications": "#chkPrismaOsNoti",
    "noti_sound": "#chkPrismaNotiSound",
    "noti_voice": "#chkPrismaNotiVoice",
    "noti_voice_template": "#inpPrismaNotiVoiceTpl",
    "cron_filter_profile": "#allCronProfileFilter",
    "autostart_telegram": "#asTelegram",
    "autostart_cron": "#asCron",
    "autostart_hot_reload": "#asHotReload",
    "autostart_tunnel": "#asTunnel",
    "autostart_webhook": "#asAutoBindWh",
    "autostart_hub": "#asStandaloneHub",
    "evo_mode": "#evoModeSelect",
    "evo_interval": "#evoIntervalInput",
    "evo_group": "#evoGroupSelect",
    # Profiles & Cron
    "new_profile_name": "#newProfName",
    "new_profile_desc": "#newProfDesc",
    "cron_name": "#cronJobName",
    "cron_type": "#cronSchedType",
    "cron_value": "#cronSchedVal",
    "cron_weekdays": "#cronWeekdays",
    "cron_notify_channel": "#cronNotifyChan",
    "cron_notify_chat": "#cronNotifyChat",
    "cron_prompt": "#cronPrompt",
    # Voice Settings & Quick Voice Settings
    "voice_mode": "#voiceCfgMode",
    "voice_lang": "#voiceCfgLang",
    "voice_name": "#voiceCfgName",
    "voice_asr_mode": "#voiceCfgAsrMode",
    "voice_provider": "#voiceCfgProvider",
    "voice_model": "#voiceCfgModel",
    "voice_api_key": "#voiceCfgApiKey",
    "voice_asr_model": "#voiceCfgAsrModel",
    "voice_asr_endpoint": "#voiceCfgAsrEndpoint",
    "voice_asr_api_key": "#voiceCfgAsrApiKey",
    "visualizer": "#voiceCfgVizStyle",
    "auto_speak": "#voiceCfgAutoSpeak",
    "barge_in": "#voiceCfgBargeIn",
    "vqs_voice_name": "#vqsVoiceName",
    "vqs_voice_lang": "#vqsVoiceLang",
    "vqs_viz_style": "#vqsVizStyle",
    "speaker_boost": "#vqsSpeakerBoost",
    "vqs_voice_mode": "#vqsVoiceMode",
    "vqs_shadow_asr": "#vqsShadowAsr",
    "vqs_auto_present": "#vqsAutoPresent",
    "raw_mic": "#vqsRawMic",
    "ctx_compress": "#vqsCtxCompress",
    "headphone_barge": "#vqsHeadphoneBarge",
    "webrtc_aec3": "#vqsWebRtcAec3",
    "aec_enabled": "#vqsAecEnabled",
    "aec_auto_track": "#vqsAecAutoTrack",
    "aec_ai_delay": "#vqsAecAiDelay",
    "aec_mic_delay": "#vqsAecMicDelay",
    "aec_strength": "#vqsAecStrength",
    # Wallpaper & Avatar & Rooms
    "wallpaper_prompt": "#wpAiPromptInput",
    "wallpaper_opacity": "#wpOpacityRange",
    "wallpaper_blur": "#wpBlurRange",
    "avatar_emoji": "#avatarEmojiInput",
    "avatar_color": "#avatarColorInput",
    "group_room_title": "#newGroupRoomTitle",
    # Bots, MCP & Tunnel/Proxy
    "bot_name": "#botChannelName",
    "bot_type": "#botType",
    "bot_token": "#botToken",
    "bot_secret": "#botSecret",
    "bot_role": "#botDefaultRole",
    "bot_mode": "#botMode",
    "bot_public_url": "#botPublicUrl",
    "bot_enabled": "#botEnabled",
    "mcp_name": "#mcpName",
    "mcp_transport": "#mcpTransport",
    "mcp_target": "#mcpTarget",
    "tunnel_mode": "#tunnelMode",
    "tunnel_provider": "#tunnelProvider",
    "ngrok_domain": "#tunnelNgrokDomain",
    "ngrok_token": "#tunnelNgrokToken",
    "cf_token": "#tunnelCfToken",
    "standalone_port": "#tunnelStandalonePort",
    "hide_prisma_web": "#tunnelHidePrismaWeb",
    "proxy_name": "#proxyRouteName",
    "proxy_prefix": "#proxyRoutePrefix",
    "proxy_target": "#proxyRouteTarget",
    "proxy_desc": "#proxyRouteDesc",
    "proxy_strip_prefix": "#proxyStripPrefix",
    # Skills
    "new_skill_name": "#newSkillName",
    "new_skill_desc": "#newSkillDesc",
    "import_skill_source": "#importSkillSource",
    "import_skill_name": "#importSkillName",
    "import_skill_adapt": "#importSkillAdapt",
    "import_skill_scope": "#importSkillScope",
    "skill_search": "#skillSearchInput",
    "skill_editor": "#skillEditorTextarea",
    # Chat, Search, Memory, Topbar
    "chat_input": "#chatInput",
    "voice_chat_input": "#voiceChatInput",
    "new_session_title": "#newSessTitle",
    "session_search": "#sessSearch",
    "settings_search": "#smSearchInput",
    "global_search": "#topGlobalSearchInput",
    "cmd_palette_input": "#prismaCmdInput",
    "log_search": "#logSearchInput",
    "memory_anchor_text": "#memAnchorInput",
    "memory_anchor_keywords": "#memAnchorKw",
    "flow_mode": "#flowModeSelect",
    "tts_lang": "#ttsLang",
    "show_tool_cards": "#showToolCards",
    "show_raw_tools": "#showRawTools",
    # Onboarding, Scope, Clone, Sidebar, Topbar, Stage & Profiles
    "ob_api_key": "#obApiKeyInput",
    "ob_base_url": "#obBaseUrlInput",
    "ob_model": "#obModelInput",
    "ob_model_select": "#obModelSelect",
    "settings_scope_profile": "#cfgScopeProfile",
    "adv_mode_toggle": "#smAdvModeToggle",
    "clone_source_profile": "#cloneSourceProfile",
    "clone_include_config": "#cloneIncCfg",
    "clone_include_base_skills": "#cloneIncBaseSk",
    "clone_include_private_skills": "#cloneIncPrivSk",
    "saved_models_clone_source": "#savedModelsCloneSrc",
    "vqs_shadow_model_preset": "#vqsShadowModelPreset",
    "vqs_shadow_model_custom": "#vqsShadowModelCustom",
    "vqs_shadow_endpoint_mode": "#vqsShadowEndpointMode",
    "vqs_shadow_endpoint_custom": "#vqsShadowEndpointCustom",
    "tunnel_public_url": "#tunnelPublicUrl",
    "session_filter_profile": "#sessFilterProfile",
    "session_filter_channel": "#sessFilterChannel",
    "active_profile_picker": "#activeProfilePicker",
    "top_session_picker": "#topSessionPicker",
    "more_menu_lang": "#moreMenuLangSelect",
    "auto_approve_shell_topbar": "#autoApproveShell",
    "auto_speak_topbar": "#autoSpeak",
    "chat_model": "#chatModelSwitcher",
    "group_invite_member": "#groupInviteSelect",
    "stage_auto_follow": "#stageAutoFollow",
    "stage_mode": "#stageModeSelect",
    "stage_profile_filter": "#stageProfileFilter",
    "stage_3d_search": "#prisma3DSearchInput",
    "model3d_preset": "#model3dPresetSel",
    "model3d_style": "#model3dStyleSel",
    "profile_select": "#profileSelect",
    "profile_editor": "#profileEditor",
    "skill_profile_select": "#skillProfileSelect",
    "copy_skill_source_profile": "#copySkillSrcProfile",
    "copy_skill_name": "#copySkillNameSelect",
    "plan_goal": "#planGoal",
}

_UI_FIELD_CATALOG: dict[str, list[str]] = {
    "models": ["#quickProvider", "#quickProto", "#quickBaseUrl", "#quickApiKey", "#quickModelLabel", "#quickModelSelect", "#quickModel", "#smCapChat", "#smCapVoiceLive", "#smCapAsr", "#smCapSummary", "#smCapImage", "#smCapVideo", "#kvCd429", "#kvCd5xx", "#kvFbProvider", "#kvFbModel", "#kvFbKeyId"],
    "profiles": ["#newProfName", "#newProfDesc", "#cronJobName", "#cronSchedType", "#cronSchedVal", "#cronWeekdays", "#cronNotifyChan", "#cronNotifyChat", "#cronPrompt"],
    "voice": ["#voiceCfgMode", "#voiceCfgLang", "#voiceCfgName", "#voiceCfgAsrMode", "#voiceCfgProvider", "#voiceCfgModel", "#voiceCfgApiKey", "#voiceCfgAsrModel", "#voiceCfgAsrEndpoint", "#voiceCfgAsrApiKey", "#voiceCfgVizStyle", "#voiceCfgAutoSpeak", "#voiceCfgBargeIn"],
    "voice_quick_settings": ["#vqsVoiceName", "#vqsVoiceLang", "#vqsVizStyle", "#vqsSpeakerBoost", "#vqsVoiceMode", "#vqsShadowAsr", "#vqsAutoPresent", "#vqsRawMic", "#vqsCtxCompress", "#vqsHeadphoneBarge", "#vqsWebRtcAec3", "#vqsAecEnabled", "#vqsAecAutoTrack", "#vqsAecAiDelay", "#vqsAecMicDelay", "#vqsAecStrength", "#vqsShadowModelPreset", "#vqsShadowModelCustom", "#vqsShadowEndpointMode", "#vqsShadowEndpointCustom"],
    "bots": ["#botChannelName", "#botType", "#botToken", "#botSecret", "#botDefaultRole", "#botMode", "#botPublicUrl", "#botEnabled"],
    "mcp": ["#mcpName", "#mcpTransport", "#mcpTarget"],
    "tunnel": ["#tunnelMode", "#tunnelProvider", "#tunnelNgrokDomain", "#tunnelNgrokToken", "#tunnelCfToken", "#tunnelStandalonePort", "#tunnelHidePrismaWeb", "#proxyRouteName", "#proxyRoutePrefix", "#proxyRouteTarget", "#proxyRouteDesc", "#proxyStripPrefix", "#tunnelPublicUrl"],
    "autostart": ["#chkPrismaOsNoti", "#chkPrismaNotiSound", "#chkPrismaNotiVoice", "#inpPrismaNotiVoiceTpl", "#allCronProfileFilter", "#asTelegram", "#asCron", "#asHotReload", "#asTunnel", "#asAutoBindWh", "#asStandaloneHub", "#evoModeSelect", "#evoIntervalInput", "#evoGroupSelect"],
    "security": ["#cfgMaxReqTokens", "#cfgMaxCtxTokens", "#cfgCompressPct", "#cfgKeepTurns", "#cfgFlowTimeout", "#secExtRead", "#secExtWrite", "#secAutoShell", "#configEditor"],
    "update": ["#chkUpdateDevMode", "#cfgTimezone", "#cuSource", "#cuInterval", "#cuGdriveFolder", "#cuGdriveKey", "#cuGithubRepo", "#cuGithubToken", "#cuAutoCheck", "#cuAutoApply", "#updateSourcePath"],
    "wallpaper": ["#wpAiPromptInput", "#wpOpacityRange", "#wpBlurRange"],
    "avatar_modal": ["#avatarEmojiInput", "#avatarColorInput"],
    "rooms": ["#newGroupRoomTitle"],
    "skills": ["#newSkillName", "#newSkillDesc", "#importSkillSource", "#importSkillName", "#importSkillAdapt", "#importSkillScope", "#skillSearchInput", "#skillEditorTextarea"],
    "onboarding": ["#obApiKeyInput", "#obBaseUrlInput", "#obModelSelect", "#obModelInput"],
    "scope_and_clone": ["#cfgScopeProfile", "#smAdvModeToggle", "#cloneSourceProfile", "#cloneIncCfg", "#cloneIncBaseSk", "#cloneIncPrivSk", "#savedModelsCloneSrc"],
    "stage_and_3d": ["#stageAutoFollow", "#stageModeSelect", "#stageProfileFilter", "#prisma3DSearchInput", "#model3dPresetSel", "#model3dStyleSel"],
    "profiles_and_plan": ["#profileSelect", "#profileEditor", "#skillProfileSelect", "#copySkillSrcProfile", "#copySkillNameSelect", "#planGoal"],
    "chat_and_topbar": ["#chatInput", "#voiceChatInput", "#newSessTitle", "#sessSearch", "#smSearchInput", "#topGlobalSearchInput", "#prismaCmdInput", "#logSearchInput", "#memAnchorInput", "#memAnchorKw", "#flowModeSelect", "#ttsLang", "#showToolCards", "#showRawTools", "#chatModelSwitcher", "#groupInviteSelect", "#sessFilterProfile", "#sessFilterChannel", "#activeProfilePicker", "#topSessionPicker", "#moreMenuLangSelect", "#autoApproveShell", "#autoSpeak"],
}

def _is_forbidden_reset(text: str) -> bool:
    norm = str(text or "").strip().lstrip("#.").lower().replace("-", "_").replace(" ", "_")
    if not norm:
        return False
    if norm in _FORBIDDEN_RESET_TOKENS:
        return True
    if "btnresetprofcfg" in norm or "resetprofiledefaults" in norm:
        return True
    return ("factory" in norm and "reset" in norm) or ("restore" in norm and ("default" in norm or "factory" in norm))


_UI_CLICK_ALIASES: dict[str, str] = {
    "easy_mode": "#btnCfgEasy",
    "advanced_mode": "#btnCfgAdv",
    "save_activate_model": "#btnQuickSaveActivate",
    "add_model_library": "#btnQuickAddLib",
    "save_edit_model": "#btnQuickSaveEdit",
    "save_as_new_model": "#btnQuickSaveAsNew",
    "add_key_from_step2": "#btnAddKeyFromStep2",
    "filter_keys_match": "#btnKvFilterMatch",
    "filter_keys_all": "#btnKvFilterAll",
    "save_all_loops": "#btnSaveAllCapLoops",
    "check_cloud_update": "#btnCheckCloudUpd",
    "apply_cloud_update": "#btnApplyCloudUpd",
    "quick_lang_toggle": "#btnSmQuickLang",
    "global_system_update": "#btnGlobalSystemUpdate",
    "ob_next": "#obBtnNext",
    "ob_back": "#obBtnBack",
    "ob_finish": "#obBtnFinish",
    "voice_tab_voice": "#vTabVoice",
    "voice_tab_present": "#vTabPresent",
    "voice_minimize": "#voiceMinBtn",
    "voice_new_room": "#vnmNewRoomBtn",
    "voice_incognito": "#vnmIncognitoBtn",
    "voice_aec_auto": "#vqsAecAutoBtn",
    "voice_present_resize": "#voicePresentSizeBtn",
    "voice_toggle_mic": "#voiceMicBtn",
    "voice_interrupt": "#voiceInterruptBtn",
    "voice_toggle_speaker": "#voiceSpeakerBtn",
    "voice_toggle_chat": "#voiceChatToggleBtn",
    "toggle_sidebar": "#sbCollapseBtn",
    "toggle_work_nav": "#navWorkToggleBtn",
    "toggle_session_search": "#btnSessSearchToggle",
    "scroll_chat_bottom": "#btnChatScrollDown",
    "polish_prompt": "#btnPolishPrompt",
    "room_prompt": "#btnRoomPrompt",
    "stage_filter_all": "#btn3DFilterAll",
    "stage_filter_hot": "#btn3DFilterHot",
    "stage_3d_search_toggle": "#btnMap3DSearchToggle",
    "stage_3d_spin_toggle": "#btn3DSpinToggle",
    "skills_filter_all": "#skFilterAll",
    "skills_filter_base": "#skFilterBase",
    "skills_filter_private": "#skFilterPriv",
    "skill_toggle": "#skBtnToggle",
    "skill_use": "#skBtnUse",
    "skill_save": "#skBtnSave",
    "pause_queue": "#pauseBtn",
    "exec_expand": "#execToggleExpandBtn",
    "exec_pause": "#execPauseBtn",
    "exec_stop": "#execStopBtn",
    "exec_go_chat": "#execGoChatBtn",
}


def _is_forbidden_click(text: str) -> bool:
    if _is_forbidden_reset(text):
        return True
    norm = str(text or "").strip().lstrip("#.").lower().replace("-", "_").replace(" ", "_")
    return any(tok in norm for tok in ("lbremovebtn", "delete_", "remove_", "wipe_", "purge_", "clear_all", "uninstall"))


def _coerce_scalar(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    s = value.strip()
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if s.isdigit():
        return int(s)
    if s.count(".") == 1 and all(part.isdigit() for part in s.split(".") if part):
        return float(s)
    return value


class AllSettingsAdminMixin:
    """Comprehensive settings inspection, modification, profile media, and live UI navigation."""

    def _emit_ui(self, cmd: dict[str, Any]) -> None:
        fn = getattr(self.orch, "_emit_ui_command", None)
        if callable(fn):
            fn(cmd)

    def _resolve_image_data_url(self, image_path: str = "", image_data_url: str = "") -> tuple[str | None, str]:
        if image_data_url and str(image_data_url).strip().startswith("data:image/"):
            return str(image_data_url).strip(), ""
        raw_p = str(image_path or "").strip()
        if not raw_p:
            return None, "Missing image_path or image_data_url."
        p = Path(raw_p).expanduser()
        if not p.is_absolute():
            ws = Path(getattr(self.orch, "workspace_root", ".") or ".")
            cand = (ws / p).resolve()
            if cand.exists():
                p = cand
            else:
                p = p.resolve()
        if not p.exists() or not p.is_file():
            return None, f"Image file not found: {raw_p}"
        if p.stat().st_size > 6 * 1024 * 1024:
            return None, "Image file is too large (max 6 MB)."
        mime, _ = mimetypes.guess_type(str(p))
        if not mime or not mime.startswith("image/"):
            mime = "image/png"
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}", ""

    def _resolve_ui_target(self, target: str) -> dict[str, str]:
        raw = str(target or "models").strip()
        if raw.startswith("#") or raw.startswith(".") or raw.startswith("["):
            return {"pane": "auto", "selector": raw}
        low = raw.lower().replace("-", "_").replace(" ", "_")
        if low in _UI_TARGET_MAP:
            return dict(_UI_TARGET_MAP[low])
        for k, mapped in _UI_TARGET_ALIASES.items():
            if k in raw or k in low:
                return dict(_UI_TARGET_MAP[mapped])
        for k, spec in _UI_TARGET_MAP.items():
            if k in low or low in k:
                return dict(spec)
        return {"pane": "models", "selector": "#sm-pane-models"}

    def _normalize_ui_fields(self, fields: dict[str, Any]) -> tuple[dict[str, Any], str]:
        normalized: dict[str, Any] = {}
        for raw_k, raw_v in fields.items():
            fk = str(raw_k or "").strip()
            if not fk:
                continue
            resolved_k = _UI_FIELD_ALIASES.get(fk.lower().replace("-", "_").replace(" ", "_"), fk)
            if _is_forbidden_reset(fk) or _is_forbidden_reset(resolved_k):
                return {}, "BLOCKED: Factory reset / Restore defaults controls cannot be triggered or modified by AI."
            normalized[resolved_k] = raw_v
        return normalized, ""

    def manage_all_settings(
        self,
        action: str = "read_all",
        target: str = "",
        section: str = "",
        key: str = "",
        value: Any = None,
        profile_id: str = "",
        data_json: str = "",
        open_ui: bool = False,
    ) -> str:
        """Read or update ANY Prisma setting (system, profile, voice, models, loops, avatar, wallpaper, UI) or open & highlight any UI setting section. Factory reset is strictly blocked."""
        act = str(action or "read_all").strip().lower().replace("-", "_")
        if _is_forbidden_reset(act) or _is_forbidden_reset(target) or _is_forbidden_reset(section) or _is_forbidden_reset(key):
            return (
                "BLOCKED: Factory reset / Restore defaults cannot be executed by AI for safety reasons. "
                "The user must click 'Reset to Backend Defaults' manually in Settings."
            )

        pid = str(profile_id or getattr(self.orch, "active_profile", "prisma") or "prisma").strip().lower()
        payload: dict[str, Any] = {}
        if data_json and isinstance(data_json, str):
            try:
                parsed = json.loads(data_json)
                if isinstance(parsed, dict):
                    payload = parsed
            except json.JSONDecodeError as exc:
                return f"ERROR: Invalid data_json: {exc}"

        if act in ("read_all", "inspect", "read", "status"):
            cfg = self.orch.config
            raw_yaml: dict[str, Any] = {}
            if self.config_path and self.config_path.exists():
                try:
                    raw_yaml = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
                except (OSError, yaml.YAMLError) as _exc:
                    logging.getLogger(__name__).debug('config.yaml read skipped: %s', _exc)
                    raw_yaml = {}
            voice_cfg = {}
            if hasattr(self.orch, "get_profile_voice_config"):
                voice_cfg = self.orch.get_profile_voice_config(pid, mask_key=True)
            saved_models = []
            if hasattr(self.orch, "list_profile_saved_models"):
                saved_models = [
                    {
                        "id": m.get("id"),
                        "label": m.get("label"),
                        "model": m.get("model"),
                        "provider": m.get("provider"),
                        "capabilities": m.get("capabilities"),
                        "active": m.get("active"),
                    }
                    for m in (self.orch.list_profile_saved_models(pid) or [])
                ]
            cap_loops = {}
            try:
                from src.api_key_router import GLOBAL_KEY_ROUTER
                for cap in ("chat", "voice_live", "asr", "system", "image_gen", "video_gen"):
                    cap_loops[cap] = GLOBAL_KEY_ROUTER.get_capability_routing(pid, cap)
            except (ImportError, KeyError, RuntimeError, TypeError, ValueError) as _exc:
                logging.getLogger(__name__).debug('cap_loops read skipped: %s', _exc)
                cap_loops = {}
            avatar = {}
            if hasattr(self.orch, "get_profile_avatar"):
                av_raw = self.orch.get_profile_avatar(pid) or {}
                avatar = {
                    "emoji": av_raw.get("emoji"),
                    "color": av_raw.get("color"),
                    "has_image": bool(av_raw.get("image_data_url")),
                }
            snap = {
                "active_profile": pid,
                "timezone": raw_yaml.get("timezone") or getattr(cfg, "timezone", "Asia/Bangkok"),
                "default_provider": cfg.default_provider,
                "flow": {
                    "mode": cfg.flow.mode,
                    "depth": cfg.flow.depth,
                    "request_timeout_seconds": cfg.flow.request_timeout_seconds,
                },
                "limits": {
                    "max_request_tokens": cfg.limits.max_request_tokens,
                    "max_context_tokens": cfg.limits.max_context_tokens,
                    "compact_threshold_ratio": cfg.limits.compact_threshold_ratio,
                    "keep_recent_turns": cfg.limits.keep_recent_turns,
                    "max_agent_turns": cfg.limits.max_agent_turns,
                },
                "security": {
                    "allow_external_read": cfg.security.allow_external_read,
                    "allow_external_write": cfg.security.allow_external_write,
                    "auto_approve_shell": cfg.security.auto_approve_shell,
                },
                "self_evolution": raw_yaml.get("self_evolution", {}),
                "voice_config": voice_cfg,
                "avatar": avatar,
                "saved_models": saved_models,
                "capability_loops": cap_loops,
                "ui_targets": sorted(_UI_TARGET_MAP.keys()),
            }
            if open_ui and target:
                spec = self._resolve_ui_target(target)
                self._emit_ui({"type": "open_ui", "target": target, "profile_id": pid, **spec})
            return json.dumps(snap, ensure_ascii=False, indent=2)

        if act in ("list_ui_targets", "ui_targets"):
            return json.dumps(
                {
                    "ui_targets": _UI_TARGET_MAP,
                    "field_catalog": _UI_FIELD_CATALOG,
                    "field_aliases": _UI_FIELD_ALIASES,
                    "click_aliases": _UI_CLICK_ALIASES,
                    "note": "You can also pass any CSS selector (e.g. '#cloudAutoUpdateCard') as target in open_ui, or any field alias / #elementId in fill_ui.",
                },
                ensure_ascii=False,
                indent=2,
            )

        if act in ("click_ui", "ui_click", "trigger_ui"):
            raw_sel = str(target or key or payload.get("selector") or "").strip()
            if not raw_sel:
                return "ERROR: Provide target/key (e.g. 'easy_mode', 'save_all_loops', 'voice_toggle_mic', or '#btnId')."
            resolved_sel = _UI_CLICK_ALIASES.get(raw_sel.lower().replace("-", "_").replace(" ", "_"), raw_sel)
            if _is_forbidden_click(raw_sel) or _is_forbidden_click(resolved_sel):
                return "BLOCKED: Factory reset / destructive delete buttons cannot be clicked by AI."
            if not (resolved_sel.startswith("#") or resolved_sel.startswith(".") or resolved_sel.startswith("[")):
                resolved_sel = f"#{resolved_sel}"
            self._emit_ui({"type": "click_ui", "selector": resolved_sel, "target": raw_sel, "profile_id": pid})
            return f"OK: Triggered UI control '{resolved_sel}' live on screen."

        if act in ("fill_ui", "ui_fill"):
            raw_fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else dict(payload)
            if key and value is not None and not raw_fields:
                raw_fields = {key: _coerce_scalar(value)}
            if not raw_fields:
                return "ERROR: Provide fields in data_json (e.g. {'fields': {'#quickModel': 'gpt-4o'}}) or key/value."
            fields, err = self._normalize_ui_fields(raw_fields)
            if err:
                return err
            cmd: dict[str, Any] = {"type": "fill_ui", "fields": fields, "profile_id": pid}
            if target or section:
                spec = self._resolve_ui_target(target or section)
                cmd["target"] = target or section
                cmd.update(spec)
            self._emit_ui(cmd)
            return f"OK: Filled {len(fields)} UI field(s) live on screen."

        if act in ("open_ui", "show_setting", "show_ui", "navigate_ui"):
            spec = self._resolve_ui_target(target or section or "models")
            raw_fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else None
            fields = None
            if raw_fields:
                fields, err = self._normalize_ui_fields(raw_fields)
                if err:
                    return err
            cmd = {
                "type": "open_ui",
                "target": target or section or "models",
                "profile_id": pid,
                **spec,
            }
            if fields:
                cmd["fields"] = fields
            self._emit_ui(cmd)
            return f"OK: Opened and highlighted '{spec['pane']}' ({spec['selector']}) in the UI for the user."

        if act == "set_system":
            if self.config_path is None or not self.config_path.exists():
                return "ERROR: config.yaml path is not configured."
            data = yaml.safe_load(self.config_path.read_text(encoding="utf-8")) or {}
            if not isinstance(data, dict):
                data = {}
            updates = dict(payload)
            if key:
                updates[key] = _coerce_scalar(value)
            if not updates and not section:
                return "ERROR: Provide section/key/value or data_json."
            sec = str(section or "").strip()
            if sec:
                sec_dict = data.setdefault(sec, {})
                if not isinstance(sec_dict, dict):
                    sec_dict = {}
                    data[sec] = sec_dict
                for k, v in updates.items():
                    if _is_forbidden_reset(k):
                        return "BLOCKED: Factory reset is disabled for AI."
                    sec_dict[k] = _coerce_scalar(v)
            else:
                for k, v in updates.items():
                    if _is_forbidden_reset(k):
                        return "BLOCKED: Factory reset is disabled for AI."
                    data[k] = _coerce_scalar(v)
            self.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
            if hasattr(self.orch, "reload_config_in_place"):
                self.orch.reload_config_in_place(self.config_path)
            if open_ui:
                spec = self._resolve_ui_target(target or sec or key or "models")
                self._emit_ui({"type": "open_ui", "target": target or sec, "profile_id": pid, **spec})
            return f"OK: Updated system config ({sec or 'root'}) and hot-reloaded live."

        if act in ("set_profile_avatar", "set_avatar"):
            clear_img = bool(payload.get("clear_image", False))
            emoji = payload.get("emoji")
            color = payload.get("color")
            img_path = str(payload.get("image_path") or (value if isinstance(value, str) and not value.startswith("data:") else "") or "")
            img_url = str(payload.get("image_data_url") or (value if isinstance(value, str) and value.startswith("data:") else "") or "")
            resolved_url = None
            if not clear_img and (img_path or img_url):
                resolved_url, err = self._resolve_image_data_url(img_path, img_url)
                if err:
                    return f"ERROR: {err}"
            av = self.orch.set_profile_avatar(
                pid,
                emoji=emoji,
                color=color,
                image_data_url=resolved_url,
                clear_image=clear_img,
            )
            self._emit_ui({"type": "refresh_profiles", "profile_id": pid})
            if open_ui:
                spec = self._resolve_ui_target("avatar")
                self._emit_ui({"type": "open_ui", "target": "avatar", "profile_id": pid, **spec})
            return json.dumps({"ok": True, "profile_id": pid, "has_image": bool(av.get("image_data_url")), "emoji": av.get("emoji")}, ensure_ascii=False)

        if act == "set_wallpaper":
            wp_type = str(payload.get("type") or ("none" if (value is not None and str(value).strip().lower() == "none") else "image")).strip().lower()
            wp_val = str(payload.get("value") or "").strip()
            img_path = str(payload.get("image_path") or (value if isinstance(value, str) and wp_type == "image" and not value.startswith("data:") else "") or "")
            if wp_type == "image" and (img_path or wp_val.startswith("data:")):
                resolved_url, err = self._resolve_image_data_url(img_path, wp_val if wp_val.startswith("data:") else "")
                if err:
                    return f"ERROR: {err}"
                wp_val = resolved_url or ""
            wp_cfg = {
                "type": wp_type,
                "value": "" if wp_type == "none" else wp_val,
                "opacity": float(payload.get("opacity", 0.9)),
                "blur": float(payload.get("blur", 0)),
            }
            self._emit_ui({"type": "set_wallpaper", "profile_id": pid, "config": wp_cfg})
            if open_ui:
                self._emit_ui({"type": "open_ui", "target": "wallpaper", "pane": "wallpaper", "selector": "#chatWallpaperModal", "profile_id": pid})
            return f"OK: Updated chat wallpaper for @{pid} ({wp_type})."

        if act == "set_voice":
            updates = dict(payload)
            if key:
                updates[key] = _coerce_scalar(value)
            if not updates:
                return "ERROR: Provide voice settings in data_json or key/value."
            ui_voice_keys = {}
            for k in ("visualizer_style", "speaker_boost", "raw_mic", "webrtc_aec3"):
                if k in updates:
                    ui_voice_keys[k] = updates[k]
            res = self.orch.set_profile_voice_config(pid, updates)
            if ui_voice_keys:
                self._emit_ui({"type": "set_ui", "profile_id": pid, **ui_voice_keys})
            if open_ui:
                spec = self._resolve_ui_target("visualizer" if "visualizer_style" in updates else "voice")
                self._emit_ui({"type": "open_ui", "target": "voice", "profile_id": pid, **spec})
            return json.dumps({"ok": True, "profile_id": pid, "voice_config": res}, ensure_ascii=False)

        if act in ("set_capability_loop", "manage_capability_loop"):
            cap = str(payload.get("capability") or target or section or "chat").strip().lower()
            from src.api_key_router import GLOBAL_KEY_ROUTER
            cur = GLOBAL_KEY_ROUTER.get_capability_routing(pid, cap)
            merged = {**cur, **{k: v for k, v in payload.items() if k != "capability"}}
            if key and value is not None:
                merged[key] = _coerce_scalar(value)
            saved = GLOBAL_KEY_ROUTER.set_capability_routing(pid, cap, merged)
            if open_ui:
                spec = self._resolve_ui_target("capability_loops")
                self._emit_ui({"type": "open_ui", "target": "capability_loops", "profile_id": pid, **spec})
            return json.dumps({"ok": True, "profile_id": pid, "capability": cap, "routing": saved}, ensure_ascii=False)

        if act in ("set_saved_model", "manage_saved_models"):
            sub = str(payload.get("sub_action") or target or "upsert").strip().lower()
            if sub == "activate":
                mid = str(payload.get("id") or value or "").strip()
                res = self.orch.activate_profile_saved_model(pid, mid)
                return json.dumps({"ok": bool(res), "activated": res}, ensure_ascii=False)
            if sub == "delete":
                mid = str(payload.get("id") or value or "").strip()
                ok = self.orch.delete_profile_saved_model(pid, mid)
                return json.dumps({"ok": bool(ok), "deleted_id": mid}, ensure_ascii=False)
            res = self.orch.upsert_profile_saved_model(pid, payload)
            if open_ui:
                spec = self._resolve_ui_target("saved_models")
                self._emit_ui({"type": "open_ui", "target": "saved_models", "profile_id": pid, **spec})
            return json.dumps({"ok": True, "saved_model": res}, ensure_ascii=False)

        if act == "set_ui":
            updates = dict(payload)
            if key:
                updates[key] = _coerce_scalar(value)
            if not updates:
                return "ERROR: Provide UI settings (theme, lang, dev_mode, visualizer_style, chrome_noti, chime, tts_noti)."
            self._emit_ui({"type": "set_ui", "profile_id": pid, **updates})
            return json.dumps({"ok": True, "applied_ui": updates}, ensure_ascii=False)

        if act == "set_profile":
            sub = str(payload.get("sub_action") or "").strip().lower()
            if sub == "switch":
                if hasattr(self.orch, "switch_profile"):
                    self.orch.switch_profile(pid)
                self._emit_ui({"type": "refresh_profiles", "profile_id": pid})
                return f"OK: Switched active profile to @{pid}."
            if "system_prompt" in payload:
                pfile = self.orch.profiles_dir / f"{pid}.md"
                pfile.write_text(str(payload["system_prompt"]), encoding="utf-8")
                self._emit_ui({"type": "refresh_profiles", "profile_id": pid})
                return f"OK: Updated system prompt for @{pid}."
            return self.manage_config(
                action="set_provider",
                provider=str(payload.get("provider") or ""),
                protocol_type=str(payload.get("protocol_type") or ""),
                base_url=str(payload.get("base_url") or ""),
                api_key=str(payload.get("api_key") or ""),
                model=str(payload.get("model") or ""),
            )

        return (
            f"ERROR: Unknown manage_all_settings action '{action}'. "
            "Use: read_all, open_ui, set_system, set_profile, set_profile_avatar, set_wallpaper, set_voice, set_capability_loop, set_saved_model, set_ui."
        )
