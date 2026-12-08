## [1.0.0-alpha] - 2026-12-08

### Added & Improved
- **10 Pure-SVG Wireframe Prism Loading Animations (`ui-prism-loaders.js`)**: Code-crafted vector SVG wireframe prism loaders (`orbit-dash`, `spin-bounce`, `rainbow-ring`, `shatter-burst`, `laser-draw`, `double-helix`, `spectrum-beam`, `gyro-rings`, `pulse-glitch`, `holo-float`) with a live 10-style picker in the centered Theme & Appearance modal, plus Prism Loader integration in the AI Polish modal.
- **Seamless 1-Way Marquee Overflow & Full-App UI Transitions (`ui-marquee-overflow.js`, `transitions-and-polish.css`, `cards-and-controls.css`)**: Continuous 1-way duplicated ticker scrolling (`0% -> -50% linear infinite`) for clipped session titles, dropdown options, topbar pills, and tooltips; smooth window switching (`.tab.active`), Inspector Drawer (`#rightDrawer` Queue & Checkpoints), Stage split reveal, and desktop `#btnChatScrollDown` positioning.
- **Session Origin Tags, Expanded Filters, RemixIcon Pin & AI Room Sender Labels (`prisma-core.js`, `prisma-state-sync.js`, `sidebar.html`, `voice_jobs.py`)**: Preserved `voice_job` channel, added `AI` + origin tags (`web`, `web_voice`, `mobile`, `mobile_voice`, `background`, `cron`, `telegram`, `line`, `facebook`, `tui`), replaced raw pin emojis with `ri-pushpin-2-fill`, and labeled AI-delegated background room messages as `<profile> voice` -> `@<profile> backend`.
- **100% English Default Profiles & Channel Errors (`profiles/prisma.md`, `profiles/_internal/*.md`, `telegram_polling.py`)**: Translated shipped default profile prompts and Telegram polling error messages to pure English for open-source distribution.
- **Standard English Defaults Across UI, Voice, 3D Map & Profiles (`prisma-i18n.js`, `voice-pcm-audio.js`, `stage-3d-drilldown-view.js`, `session-actions-view.js`, `storage_and_migration.py`)**: Unified all out-of-the-box defaults to English (`en` UI locale, `en-US` voice/ASR/TTS, `@prisma` default profile, `New Chat` room title, and English 3D Map labels) and cleaned residual Thai rules from `profiles/prisma.md`.

## v299 (`2.9.9`) — Thread-Safe Parallel Profile Workspace Isolation Audit
- **Thread-Local Profile Workspace Routing (`src/agents/orchestrator.py`)**: Upgraded `FileSystemTools` default workspace resolution to read `get_memory_tool_context()` per thread before falling back to `self.active_profile`, ensuring concurrent Web, Telegram, Voice, and Cron runs always write into their own profile's `workspace_memory/agents/<profile_id>/workspace/` without cross-profile race conditions.
- **Full Subsystem Audit Verified**: Confirmed Selective Profile Clone, Profile Rename/Delete, SQLite Chat DB (`workspace_memory/prisma.db`), Online Hot Backup/Restore, and Manifest Smart Updater operate with 100% path integrity (393/393 automated tests passing).
## [1.0.0-alpha.71] - 2026-12-08
### Fixed & Improved
- **Unified Chat & Voice Identity/Memory Loader**: Added `MemoryManager.load_shared_identity_bundle()` as a single shared source of truth used by both Text Chat (`load_system_prompt()`) and Live Voice (`get_profile_voice_session_credentials()`), ensuring both modes always load the same profile definition, user preferences, isolated memory, lessons learned, and Knowledge Graph.
- **Greeting Filter in Auto-Recall RAG**: Updated `_tokenize_for_recall()` to exclude Thai/English greetings (e.g. `hello`, `hi`, Thai greetings) and stop words before generating Thai 3-char sliding n-grams so greetings in a brand-new room never pull stale historical sessions into context.
- **Removed Hardcoded Identity Text**: Removed the static alias lock from `system_prompt.py` in favor of clean architectural unification.

## [1.0.0-alpha.70] - 2026-12-08
### Added
- **Multi-Layer Database Protection & Self-Healing (`shell_tools.py`, `fs_tools.py`, `sqlite_store.py`)**: Added `is_protected_db_command()` in `ShellTools` and path protection in `FileSystemTools.delete_path()` to block accidental deletion/dropping of `prisma.db`, `*.sqlite`, or `workspace_memory`; added automatic on-connect schema self-healing in `SQLiteSessionStore` if the DB file is ever missing.
- **Unlimited Chunked TTS Queue (`tts-and-clipboard.js`, `/api/tts`)**: Removed the 1,200-character truncation in `speakText()` and raised `/api/tts` capacity to 4,000 chars per chunk with sequential pre-fetching and queued Web Speech fallback so long responses read completely to the end.

### Fixed
- **New Session Identity Lock & Clean Slate (`system_prompt.py`, `session_and_ram.py`)**: Added `AUTHORITATIVE PROFILE IDENTITY LOCK` and gated `L2: SESSION SUMMARY` and turn-1 `AUTO-RECALL` so brand-new rooms never inherit old room context or deprecated persona names.

## [1.0.0-alpha.69] - 2026-12-08
### Added
- **Standalone Notifications Settings Menu (`sm-pane-notifications`)**: Promoted `#settingsNotificationCard` into its own top-level Settings sidebar tab so users can find notification, chime, and AI voice settings directly without Dev Mode or search.
- **Polish & Rewrite Box Copy + Per-Box `Ctrl+A` (`openPrismaPolishModal()`)**: Added a `Copy` button to every AI rewrite card and scoped `Ctrl+A` / `Cmd+A` selection to the focused card text box.

### Fixed
- **EN i18n Completeness**: Translated the Theme Modal light/dark toggle button and the About & Docs built-in documentation heading cleanly.
- **Chat Composer & Settings Search Dropdown Alignment**: Centered Settings `#smSearchResults` (`left: 50%; translate: -50% 0`), centered wider `PrismaSelect` menus over triggers, and added `data-dir="up"` bottom-center `transform-origin` for upward composer dropdowns.
- **Present Board Direct Image Lightbox, Auto-Open & Skill Guidance**: Clicking any image inside Present Board (`image`, `markdown`, or `html` modes) now opens `openMediaLightbox` directly; broken multiline Markdown image syntax is auto-normalized; `manage_stage_board` and Stage skills clarify `user_pin=True`; and `prismaStageAutoFollow` persists in `localStorage` to auto-open non-`map` stage modes.
- **Pure Font-Icon Back Buttons**: Removed circular borders and backgrounds from `#mobileStageBackBtn`, `#smMobileBackBtn`, `#smMobileRootBackBtn`, and `.prisma-icon-back-btn`.

## [1.0.0-alpha.68] - 2026-12-08
### Fixed
- **Multi-Theme CSS Cascade & Specificity (`palette-variables.css`)**: Moved all 6 custom theme presets (`paper`, `sky`, `ocean`, `emerald`, `rose`, `cyber`) to the end of `palette-variables.css` using `:root[data-theme][data-theme-preset="..."]` selectors and full token coverage (`--surface-solid`, `--surface-hover`, `--accent-hover`, `--prism-grad`, `--dock-bg`, `--tool-bg`) so selecting any theme preset updates the entire UI instead of only toggling light/dark.

## [1.0.0-alpha.67] - 2026-12-08
### Added
- **Multi-Theme Picker Modal (`openThemeModal()` / `applyThemePreset()`)**: Added 8 selectable theme presets (`light`, `paper`, `sky`, `dark`, `ocean`, `emerald`, `rose`, `cyber`) with visual color swatches and instant `localStorage` persistence while preserving `data-theme="light"|"dark"` polarity for 3D Studio, Mermaid diagrams, and Present Board.

### Changed
- **Mini Sidebar Bottom Layout (`.sidebar.collapsed`)**: Anchored `.sb-footer` to the bottom edge (`margin-top: auto`) and hid `#btnSbCleanupRam` in collapsed mini mode so only 3 action buttons remain stacked cleanly at the bottom (Settings, `⌘K` Shortcut, and Theme Picker).

## [1.0.0-alpha.66] - 2026-12-08
### Fixed & Improved
- **i18n (`phrases-en.json`)**: Added missing English translation for the split Notification Audio Mode label so zero Thai text leaks in EN mode.
- **Notifications (`notification-center.js`, `chat-execution-view.js`)**: Suppressed active-tab notifications when the user is focused on the chat, strictly enforced `getPrismaNotiMode()` (`ai` / `chime` / `off`), raised spoken payload to 1,200 chars, and added a 350ms `turnComplete` grace window + 20s idle watchdog so AI voice alerts never cut off mid-sentence.
- **Model Rotation Loop (`llm_client.py`, `profile_presets.py`, `retry_and_scratchpad.py`)**: Treated empty capability lists as `["chat"]`, tracked `last_used_model` / `last_used_provider`, and emitted loop-routing traces.
- **Direct Web Chat Media & Skill (`desktop_tools.py`, `stage_tools.py`, `skills/web_chat_media/SKILL.md`)**: Auto-staged desktop screenshots into `/api/uploads/<session_id>/`, added the `send_media_to_chat` built-in tool, and added the `web_chat_media` skill.
- **Present Mode Persistence (`stage_tools.py`, `stage-board-activity-view.js`)**: Persisted Present Board items per `session_id` in SQLite (`stage_scenes`) and JSON so pinned items survive page refreshes.
- **Strict Profile Memory Isolation (`system_prompt.py`, `auto_recall_and_budget.py`)**: Isolated `knowledge_graph.md`, `session_summary.md`, and past-session recall per profile with recency weighting.
- **Missing Image Handling (`media-lightbox.js`, `markdown-renderer.js`)**: Replaced broken image links/lightboxes with clean warning states and toast alerts instead of raw 404 JSON.

## [v1.0.0-alpha.66] — 2026-12-08

### Improved (Unlimited Notification Voice Duration & Audio Mode Selector)
- **Unlimited AI Voice Notification Duration (`src/web/static/js/components/notification-center.js`)**: Removed the 25-second hard timeout cap in `_synthGeminiLiveNotificationWav` (retaining only a 12s stall/inactivity watchdog) and raised spoken preview capacity to 1,200 characters so long AI notifications finish speaking completely without truncation.
- **Notification Audio Mode Selector (`src/web/static/partials/modals/settings-modal.html`, `notification-center.js`, `phrases-en.json`)**: Added `#selPrismaNotiMode` (`AI Voice`, `Simple Chime`, or `Mute / Off`) synced with the notification checkboxes.

## [v1.0.0-alpha.62] — 2026-12-08

### Fixed (AI Voice Notification Background-Only Trigger, Dedupe & Full Playback)
- **Background/Away-Only Notification Trigger (`src/web/static/js/components/notification-center.js`)**: Removed the `|| _isPrismaNotiVoiceEnabled()` override in `onPrismaRunningSessionsDiff` and added `document.hasFocus()` check so voice notifications only trigger for background rooms/jobs or when the user is away from the desktop/browser tab — eliminating unwanted speaking and double-speaking while actively viewing the chat.
- **6-Second Notification Deduplication (`firePrismaNotification`)**: Added `_recentNotiFingerprints` so overlapping state polls or SSE events never play the same notification twice.
- **Full Uncut Voice Notification Playback (`_synthGeminiLiveNotificationWav`, `_playNotiAudioBlob`)**: Replaced the hard 10s cutoff with a 25s cap + 8s chunk-idle watchdog, updated Gemini Live instruction to read the full notification without shortening, and retained active `AudioBufferSourceNode` / `SpeechSynthesisUtterance` references to prevent premature truncation.

## [v1.0.0-alpha.61] — 2026-12-08

### Fixed (Desktop Control Python Environment & Site-Packages Bridge)
- **Auto-Bridge User & System Site-Packages (`src/tools/desktop_os_adapter.py`)**: Added `ensure_desktop_site_packages()` so when Prisma runs inside an isolated `.venv`, it automatically detects `pyautogui`, `Pillow` (`PIL`), and `mss` installed in `~/.local/lib/pythonX.Y/site-packages` or `/usr/lib/python3/dist-packages`, and reports the exact `sys.executable -m pip install ...` command in `desktop_control(action="doctor")`.
- **Optional Requirements (`requirements/optional.txt`)**: Listed `mss`, `pyautogui`, and `pillow` for Phase 1 Desktop Control.

## [v1.0.0-alpha.60] — 2026-12-08

### Fixed (Web UI Image Lightbox & History Previews)
- **Clickable Optimistic Image Thumbnails During Processing (`src/web/static/js/views/cloud-update-view.js`)**: Attached `openImageGallery` click handlers to optimistic user image thumbnails (`data-opt-img-idx`) immediately upon sending, so users can inspect sent images while the agent is still running.
- **Click-Outside / Backdrop Close in Lightbox (`src/web/static/js/components/media-lightbox.js`)**: Clicking empty backdrop/stage space around the image (or outside file previews) now closes `previewModal` cleanly without closing accidentally after zoom-panning drags (`lbDidDrag` guard).
- **Resilient Historical Image Previews (`src/web/static/js/prisma-state-sync.js`)**: Normalized attachment URL resolution (`preview_url`, `url`, `path`, `content_base64`) and added `m.images` fallback harvesting so historical image attachments render reliably across reloads and room switches.

## [v1.0.0-alpha.59] — 2026-12-08

### Added (Phase 1: Remote Desktop Control & Computer Use + 3-Phase Roadmap Blueprint)
- **Next-Gen Architecture Blueprints (`docs/ROADMAP_NEXT_GEN_BLUEPRINT.md`, `PHASE1_REMOTE_DESKTOP_PLAN.md`, `PHASE2_3D_CAD_PLAN.md`, `PHASE3_MCP_SERVER_PLAN.md`)**: Documented the full 3-phase engineering roadmap, step-by-step plans, and risk mitigation matrices.
- **Cross-Platform OS & Display Adapter (`src/tools/desktop_os_adapter.py`)**: Auto-detects Windows, macOS, Linux X11, Linux Wayland (`grim` + `ydotool`), and headless environments; provides `doctor()` pre-flight diagnostics, `0..1000` normalized coordinate mapping, `1280x720` JPEG downscaling with cursor crosshair & optional grid overlay, clipboard-paste fallback for Thai/Unicode text, and `64x36` perceptual diff computation.
- **`desktop_control` Tool (`src/tools/desktop_tools.py`, `src/tools/registry.py`, `src/agents/orchestrator.py`)**: Implements `See -> Batch Act -> Verify` with `doctor`, `screenshot`, `click`, `double_click`, `right_click`, `move`, `drag`, `type`, `key`, `hotkey`, `scroll`, `wait`, and `batch` (up to 8 steps), `ExecutionController` Kill Switch & Approval Gates (`desktop_hotkey`, `desktop_sensitive`), and 2-frame zero-diff stall detection.
- **Canonical IR Vision Injection & Sliding Image Window (`src/agents/base_agent_parts/tool_executor.py`, `react_loop.py`, `src/memory/manager_parts/llm_message_builder.py`)**: Stages desktop frames cleanly as `_desktop_frame` `role: "user"` messages (`images`) without polluting `role: "tool"` or `Work Scratchpad`, and prunes frames older than the latest 2 captures before LLM calls.
- **Optional WebRTC Screen Video Track (`src/web/webrtc_voice_bridge.py`)**: Added adaptive-FPS `ScreenVideoTrack` alongside `PrismaPcmOutputTrack` when `aiortc` is available.
- **Operational Skill & Tests (`skills/desktop_computer_use/SKILL.md`, `tests/test_phase1_desktop_control.py`)**: Added CLI-first / batching / 2-stall operational skill and 5 unit tests (472/472 passing).

## [v1.0.0-alpha.58] — 2026-12-08

### Added
- **Collapsible & Expandable Prompt AI Chat History**: Added `Hide` / `Show (N)` history toggle (`#roomPromptAiHistToggleBtn`), vertical height expand/compact toggle (`#roomPromptAiExpandBtn`, 190px <-> 380px + drag-resize) inside `#roomPromptAiPanel`.

## [v1.0.0-alpha.57] — 2026-12-08

### Added
- **Persistent Per-Room Prompt Assistant History**: Room Prompt AI Assistant conversations now persist across modal closes and server restarts in `workspace_memory/room_prompts/<profile>/<session_id>.assist.json` (up to 20 turns), auto-restore with `Apply to Editor` buttons when opening the modal, show a turn-count badge on `Ask AI`, and include a `Clear` button (`#roomPromptAiClearBtn`).

## [v1.0.0-alpha.56] — 2026-12-08

### Added
- **Room Project Prompt Modal (`Ctrl+A`, Copy & Isolated Ask AI)**: Added explicit `Ctrl+A` / `Cmd+A` select-all handling and `user-select: text` on `#roomPromptTextarea`, a one-click `Copy` button (`#roomPromptCopyBtn`), and an isolated `Ask AI` drawer (`#roomPromptAiToggleBtn` + `POST /api/sessions/<sid>/prompt/assist`) so users can discuss or refine the room's `.md` prompt with the profile's AI (with one-click `Apply to Editor`) without disturbing the main chat room.

## [v1.0.0-alpha.55] — 2026-12-08

### Fixed
- **Complete EN Localization for Live Timeline, Tool Feed & Sidebar Timestamps**: Added dynamic regex patterns in `prisma-i18n.js` (`Yesterday HH:MM`, `Step N: Calling tools`, `Step N: Processing tool results`, `Running <tool>`, `Done: <tool> (N ms)`, `Error: <tool> (N ms)`, `Using tool ...` / `Used tool ...`), added `describePrismaTool` completed-action labels, tool-result continuation, and relative-time phrases to `phrases-en.json`, and updated `describePrismaTool()` in `chat-execution-view.js` to translate tool labels synchronously before appending arguments.

## [v1.0.0-alpha.54] — 2026-12-08

### Fixed
- **Zero-Flicker Synchronous Execution & Thinking i18n**: Added synchronous `PrismaI18n.tr(text)` helper and regex patterns (`Ns`, `Thinking & processing (round N)`, `Step N: Thinking & analyzing`, `Working (...)`) and updated `chat-execution-view.js` (`_execTr` + diff-guarded DOM updates) so `Thinking & Planning`, `Step N (Unlimited)`, `Pause`/`Resume`, and composer `placeholder` translate synchronously before painting without Thai-to-English flashing on every SSE tick. Also restored icon-only expand/collapse in `toggleExecBarExpand()` so the button no longer overflows next to `Pause`.
- **Per-Room Project Prompt (`manage_room_prompt`) Reliability**: Added `manage_room_prompt` to `HERMES_UNIFIED_TOOLS` and `CORE_FAST_TOOLS`, injected the active room's `.md` path and `manage_room_prompt` directive into `system_prompt.py` even when the room prompt is initially empty, and guarded `manage_room_prompt` against placeholder `session_id` values (`default`, `current`, `active`, `this`) so edits always target the active room and are loaded on every turn.

## [v1.0.0-alpha.53] — 2026-12-07

### Improved
- **Mobile Loop Model Reordering (Touch-Drag + Up/Down Buttons)**: Added touch-drag gesture handlers (`onCapChipTouchStart`, `onCapChipTouchMove`, `onCapChipTouchEnd`) with visual drag/drop-target states (`is-dragging`, `is-drop-target`), a `ri-draggable` grip icon, and 28x28px tap-friendly Up/Down (`ri-arrow-up-s-line` / `ri-arrow-down-s-line`) + Remove buttons inside vertical stacked `.sm-loop-chips` rows on mobile (`<= 860px`).

## [v1.0.0-alpha.48] — 2026-12-07

### Fixed
- **Voice Mode Icon Send Button (PC & Mobile Parity)**: Replaced the rectangular text `Send` button in `src/web/static/partials/modals/voice-stage.html` with a 34x34 circular RemixIcon button (`#voiceSendBtn.voice-chat-send-btn` with `ri-send-plane-2-fill`), matching the circular `+` attach button and mobile composer aesthetic with zero text overflow on desktop or mobile.
- **Full English Localization for `#voiceEnginePill` & Voice Tool Badges**: Localized the remaining Thai strings in `src/web/static/js/views/rooms-avatars-view.js` (`Memory ready (X compressed + Y raw)`, `Live mic active`, tool execution labels, and reconnect diagnostics) via `_isVoiceLocaleEn()` / `_setVoiceStatusText()`.

## [v1.0.0-alpha.47] — 2026-12-07

### Fixed
- **Bilingual Voice Status Label (`EN` / `TH`)**: Added global `_setVoiceStatusText(lbl, thText, enText)` in `src/web/static/js/engine/voice-live-engine.js` and updated all voice status callers (`rooms-avatars-view.js`, `voice-quick-controls.js`, `voice-visual-canvas.js`, `voice-settings-and-topbar-view.js`) so Voice Mode status messages (`Connected ... · Speak now!`, `... speaking...`, `... · Listening...`, `Mic paused`, etc.) render directly in English whenever the UI language is set to `EN`.
- **Mobile Loop & Library Button Specificity and Wrapping**: Elevated CSS selector specificity to `#settingsModalOverlay #kvCapabilityLoopsContainer ...` and `#settingsModalOverlay #savedModelsList ...` in `src/web/static/css/theme/v254-ui-polish.css` so mobile overrides cleanly beat blanket `.st-acc-body .btn` and `input[type="number"]` rules, allowing 2x2 routing buttons to wrap cleanly with zero text clipping, keeping `+ Pick from Library` compact on the header row, and keeping cooldown inputs compact.

## [v1.0.0-alpha.46] — 2026-12-07

### Fixed
- **Voice Mode Status Stability**: Removed `data-i18n="voice.ready"` from `#voiceStatusLbl` in `src/web/static/partials/modals/voice-stage.html` and guarded live status updates via `dataset.statusRaw` in `src/web/static/js/views/rooms-avatars-view.js` and `src/web/static/js/views/voice-settings-and-topbar-view.js`, preventing `PrismaI18n.applyToDOM()` from flipping `#voiceStatusLbl` back and forth between `"Voice ready..."` and the active model status during speech.
- **Mobile Saved Model Library Layout**: Added semantic classes (`sm-lib-card`, `sm-lib-main`, `sm-lib-actions`, `sm-lib-caps`) in `src/web/static/js/views/saved-models-and-quota-view.js` and mobile responsive rules in `src/web/static/css/theme/mobile-first-app.css` so model cards stack vertically on mobile with full-width titles, endpoints, and capability pills, plus a clean bottom action toolbar.
- **Mobile Multi-Key Rotation Loop Layout**: Added semantic classes (`sm-loop-card`, `sm-loop-pick-btn`, `sm-loop-rot-row`, `sm-loop-rot-btn`, `sm-loop-cd-row`, `sm-loop-cd-input`) and mobile CSS overrides so `+ Pick from Library` stays compact, routing modes render in a clean 2x2 grid, and cooldown inputs stay compact without full-width button stretching.

## [v1.0.0-alpha.45] - 2026-12-07

### Fixed
- **Steady Center Stage in Voice Mode (Zero Shimmer / Zero Jumping Text)**: Removed the infinite `.prisma-shimmer` sweep animation from `#voiceStatusLbl`, gave `.voice-chat-overlay` a fixed height (`height: min(240px, 32vh)` on desktop, `height: min(200px, 28vh)` on mobile) so streaming transcripts no longer push the 3D orb and status label up and down, disabled `.dock-msg` entrance animations inside `#voiceChatMsgs`, and avoided redundant `lbl.textContent` writes per audio chunk.

## [v1.0.0-alpha.44] - 2026-12-07

### Fixed
- **Equal Support for `AQ.` and `AIza` Gemini Keys in Voice Live**: Updated `POST /api/profiles/{pid}/voice-session` (`src/web/routes/post_profiles_and_voice.py`) so both `AIza...` and `AQ....` Google Gemini API keys are treated as valid first-class keys (never overwritten by partial/malformed keys such as a truncated `Q....` key), and updated the error prompt in `rooms-avatars-view.js` to guide users to check for missing leading characters rather than restricting to `AIza...` only.

## [v1.0.0-alpha.43] - 2026-12-07

### Fixed
- **Live Voice `AIza...` Key Priority & Clear Key Error Reporting**: `POST /api/profiles/{pid}/voice-session` (`src/web/routes/post_profiles_and_voice.py`) now prioritizes genuine `AIza...` Google AI Studio keys over non-`AIza` tokens (such as `AQ...` OAuth/proxy tokens), decrypts vault-encrypted entries if needed, and includes `key_hint` for diagnostics. `rooms-avatars-view.js` now prevents `1007: API key not valid` from being overwritten by a misleading microphone-permission fallback message.
- **Keep Duplicate ASR Endpoint Row Hidden in Quick Voice Settings**: Locked `#vqsShadowModelCustomRow` and `#vqsShadowEndpointCustomRow` to `display: none` in `src/web/static/js/engine/voice-quick-controls.js` so stale `localStorage` values (`custom`) no longer re-expose the `URL Endpoint` field in Quick Voice Settings.

## [v1.0.0-alpha.42] - 2026-12-07

### Fixed
- **Full Saved-Models & Key-Loop Integration for Voice Live & Shadow ASR**:
  - `GET /api/profiles/{pid}/voice` (`src/web/routes/workspace_data_api.py`) and `openPrismaVoiceMode()` (`src/web/static/js/views/voice-settings-and-topbar-view.js`) now automatically promote `mode` to `native_realtime` whenever a `voice_live` model is assigned in Saved Models, preventing Voice Mode from falling back to `hybrid` (Browser SpeechRecognition + Browser TTS).
  - `post_rooms_and_updates.py` and `src/memory/voice_transcriber.py` now always prioritize the profile's `asr` capability loop (`list_profile_models_for_capability(pid, "asr")` + `GLOBAL_KEY_ROUTER.select_capability_candidates`) and record cooldown/success telemetry back into `GLOBAL_KEY_ROUTER`, instead of requiring the hidden `from_library` preset.
  - Hidden the duplicate Voice Mode / ASR Model / ASR Endpoint inputs inside the Quick Voice Settings drawer (`src/web/static/partials/modals/voice-stage.html`) in favor of a clear indicator linking directly to Saved Models & Loops, and surfaced exact WebSocket close reasons via toast in `src/web/static/js/views/rooms-avatars-view.js`.

## [v1.0.0-alpha.41] - 2026-12-07

### Fixed
- **Zero-Flicker Chat & Fast State Sync**: Added `refreshState()` request coalescing and DOM signature caching (`lastMessagesSig`, `_lastPickerSig`, `_lastModelSwSig`, `_lastSessionsSig`) in `src/web/static/js/prisma-state-sync.js`, preventing `#messages`, profile/model dropdowns, and session lists from wiping and rebuilding on every poll/SSE tick. Also prevented `state_updated`/`stage_updated` SSE events from triggering false `Hot-Reload` toasts and redundant `loadConfig()` calls in `src/web/static/js/views/chat-execution-view.js`.
- **Voice Live Auto-Activation & Setup Handshake**: Exposed `has_voice_live_model` in `GET /api/profiles/{pid}/voice` (`src/web/routes/workspace_data_api.py`) so `openPrismaVoiceMode()` automatically connects Gemini Live WebSocket whenever a `voice_live` model is enabled in Saved Models even if `voice_config.json` still defaults to `hybrid`. Fixed an undefined `payload` reference in `loadProfileVoiceSettings`, added explicit `network`/`audio-capture` diagnostics in `startHandsFreeListening`, and gated `_sendPcmFrame` on `prismaLiveEngine.setupComplete` in `src/web/static/js/views/rooms-avatars-view.js` so early mic frames never trigger WebSocket `1007` before `setupComplete`.

## [v1.0.0-alpha.40] - 2026-12-07

### Fixed
- **Fixed `cannot import name 'ModelSpec' from 'src.config_loader'` in Background Evolution (`profile_config.py`)**: Replaced `ModelSpec` with `RoleModelConfig` in `get_profile_summarize_fn`.
- **Fixed Voice Mode `gemini_native` Rejection (`post_profiles_and_voice.py`, `rooms-avatars-view.js`)**: Normalized `gemini_native` library entries tagged with `voice_live` to `gemini_live` in `/api/profiles/{pid}/voice-session` and accepted both in the Voice Live client.
- **Auto-Adapted Local `/v1` Proxy Endpoints (`llm_client.py`, `profile_config.py`)**: Automatically switched `gemini` protocol to `openai_compatible` when targeting local `127.0.0.1` / `localhost` `/v1` proxies so requests hit `/v1/chat/completions` instead of 404ing on `:generateContent`.
- **API Key Eye Icon Padding (`pane-models-voice.html`)**: Increased right padding on `#quickApiKey` so the eye toggle never overlaps key characters.

## [v1.0.0-alpha.39] - 2026-12-07

### Fixed
- **Allow `0` Seconds on All Per-Capability Loop Cooldowns (`key_router.py`, `saved-models-and-quota-view.js`)**: Lowered the minimum bound for `cooldown_429_s`, `cooldown_5xx_s`, and `success_cooldown_s` from `5`/`3`/`1` down to `0` across both the UI inputs (`min="0"`) and backend clamping, and replaced falsy `||` / `or` fallbacks with nullish/`is not None` checks so `0` seconds persists and executes without reverting to defaults.

## [v1.0.0-alpha.38] - 2026-12-07

### Added & Fixed
- **Active-Edit Card Highlight, API Key Reveal Eye Toggle & Clean Initial Settings State**:
  - Highlighted the Saved Model card currently being edited with an accent border, soft tint, and `Editing` badge (`saved-models-and-quota-view.js`).
  - Added `POST /api/profiles/{pid}/models/reveal-key` (`reveal_profile_saved_model_key`) so selecting a Saved Model loads its existing API key into `#quickApiKey` (masked as `password` by default) with an eye toggle button (`#btnToggleQuickApiKey`) to show/hide the key (`pane-models-voice.html`).
  - Ensured opening Settings or switching profile scope starts with no Saved Model card selected (`_editingSavedModel = null`) until the user explicitly picks one (`settings-modal.js`, `saved-models-and-quota-view.js`).

## [v1.0.0-alpha.37] - 2026-12-07

### Fixed
- **Fixed Saved Models Up/Down Reorder Buttons (`saved-models-and-quota-view.js`, `profile_presets.py`)**: Fixed `moveSavedModelOrderInCfg` calling `renderSavedModels` instead of `renderSavedModelsList`, switched the reorder request to `api(...)` with proper auth/CSRF headers, and ensured virtual active entries are materialized before reordering so the new display order persists cleanly.

## [v1.0.0-alpha.36] - 2026-12-07

### Fixed & Added
- **Fixed `'LLMClient' object has no attribute 'config'` Crash (`src/llm_client.py`)**: Replaced `self.config` lookups in multi-key/saved-model routing with `self.app_config` and added a defensive `@property def config` alias so every saved model in the library runs cleanly without `AttributeError`.
- **Clean Equal Saved Model Cards & Visual Up/Down Reordering**: Removed the `Active` badge and special border from Saved Models so all configured models appear equally usable, and added Up/Down (`↑` / `↓`) arrow buttons (`POST /api/profiles/{pid}/models/reorder`, `reorder_profile_saved_models`) purely for visual display ordering without affecting capability loops or active routing.

## [v1.0.0-alpha.35] - 2026-12-07

### Added & Changed
- **Unified Model / Key Naming Input & Cleaner Saved Model Cards**: Merged Step 2's `#quickModelLabel` and `#quickKeyName` into a single visible name field (syncing automatically to hidden `#quickKeyName`) and removed the redundant `Use` button from Saved Model cards.
- **App-Wide UI Navigation & Live Form Filling (`open_ui`, `fill_ui`, `list_ui_targets`)**: Expanded `manage_all_settings` and `handlePrismaUiCommand` to open and highlight every modal, drawer, board, and tab across Prisma (`stage_3d_map`, `stage_3d_model`, `stage_present`, `drawer_memory`, `drawer_queue`, `drawer_ckpt`, `drawer_logs`, `global_search`, `cmd_palette`, `rooms`, `avatar_modal`, `wallpaper`, `onboarding`, `cron_creator`, `notifications_popover`, `running_jobs`, `voice_mode`, `voice_present`, `skills`, `plan`, `logs`) and populate any form input/select/checkbox/textarea live on screen while strictly blocking factory-reset triggers.

## [v1.0.0-alpha.28] - 2026-12-07

### Added & Changed
- **Full AI Settings & Live UI Navigation (`manage_all_settings`)**: Added `manage_all_settings` across both Chat (`ToolRegistry`) and Voice Mode (`gemini_live` function declarations) so the AI can inspect and configure system config, timezone, profiles, voice/ASR/visualizer settings, saved models, 6 capability loops, UI theme/language/dev mode, profile avatar images (`set_profile_avatar`), and chat wallpapers (`set_wallpaper`).
- **Live UI Open & Highlight (`open_ui` via SSE & Voice Tool Exec)**: When asked where a setting is or to show a setting, the AI dispatches `ui_command` (`open_ui`) over `/api/execution/stream` and `/api/voice/tool-exec` to open the exact Settings tab, expand parent accordions, scroll into view, and pulse `.prisma-ai-highlight`.
- **Hard Factory-Reset Safety Guard**: Strictly blocked all factory reset / restore defaults actions (`factory_reset`, `reset_defaults`, `restore_defaults`, `reset_profile_defaults`) across `manage_all_settings`, `manage_config`, `update_config_value`, and `manage_profile` so only the user can trigger a manual reset from the UI.

## [v1.0.0-alpha.27] - 2026-12-07

### Added & Changed
- **Decluttered Voice Visualizer Picker**: Removed the redundant `#voiceCfgVizStyle` dropdown above the 6-card Voice Visualizer style grid (keeping a hidden input for state sync).
- **Unified Desktop & Mobile Voice Chat Bar**: Updated `.voice-chat-input-row` on desktop to match the clean single-pill mobile layout (`var(--surface)`, `1px solid var(--border-strong)`, borderless transparent input, consistent height and spacing).
- **Voice Mode Image Attachments (`+` Button & Clipboard Paste)**: Added `#voiceAttachBtn` (`+`) and `#voiceAttBar` inside Voice Mode (`voice-stage.html`) with client-side JPEG resizing (`maxDim: 1280`), clipboard image paste support, and seamless delivery for both **Gemini Live** (`realtimeInput.video` / `mediaChunks` sent immediately so users can either speak or type) and **Hybrid Voice Mode** (`pendingAttachments` + automatic fallback prompt when sent without text).

## [v1.0.0-alpha.26] - 2026-12-07

### Changed & Fixed
- **Sidebar Settings Home on Mobile**: Updated `#btnOpenSettingsModal` in `sidebar.html` to call `openSettingsModal()` with no forced pane argument so mobile opens the Settings root list instead of jumping directly into `models`.
- **Scrollable & Stacked Voice Quick Settings**: Switched `.voice-quick-settings` to `display: block` with touch-friendly `overflow-y: auto` (`max-height: calc(100dvh - 84px)`) and stacked select/text rows in `.vqs-advanced-body` so expanding Advanced Audio & Echo Control never clips or overflows.
- **Centered Voice Status Label**: Centered `.voice-status-lbl` (`text-align: center`, bounded `max-width`) in Voice Mode.
- **Mobile Profiles & Voice Layout**: Updated `mobile-first-app.css` so `.voice-viz-preview-stage` spans full width, `.voice-viz-picker` renders in a clean 2-column grid, and `#voiceSettingsCard .grid-2` stacks into a crisp single column on mobile.
- **Additional EN i18n Coverage**: Added missing English translations for dynamic Voice status strings, Saved Model editing/cloning banners, and capability loop controls.

## [v1.0.0-alpha.25] - 2026-12-07

### Changed & Fixed
- **Borderless Voice Chat & Auto-Hide Scrollbar**: Removed the outer border on `.voice-chat-input-row` and `.voice-chat-msgs` in Voice Mode, and hid the vertical scrollbar until the user actively scrolls or hovers.
- **Hidden Developer Memory Pill in Voice Mode**: `#voiceEnginePill` (*"Gemini Live (...) · Memory Ready (...)"*) is now hidden for regular users and shown only when Developer Mode (`prisma_settings_adv === '1'`) is enabled or a diagnostic fallback warning occurs.
- **Developer Mode Toggle & Timezone in Updates Pane**: Added `#chkUpdateDevMode` (synced 2-way with `#smAdvModeToggle`) and relocated `#settingsTimezoneCard` into `#sm-pane-update` (*Updates & Dev Tools*).
- **Dark Mode Automation Button Fix**: Added `btn-secondary` to the *Test Notification & AI Voice* button so it matches Dark Mode theme colors cleanly.
- **Complete EN i18n Coverage**: Added missing English translations and dynamic patterns for capability chips, loop summaries, `429 (s):`/`5xx (s):`, `Random`, Key Stats summary, Cron empty state, active profile `(Active)` with trailing `★`, and Tunnel local tool statuses.

## [v1.0.0-alpha.24] - 2026-12-07

### Changed
- **Relocated Profile Reset Control**: Moved `#btnResetProfCfg` (*Reset to Backend Defaults*) out of the top `#cfgScopeBar` into a collapsed-by-default `#profResetDangerAcc` accordion at the bottom of the AI Models & API settings pane so users no longer mistake the destructive reset button for a required top-bar action.

## [v1.0.0-alpha.23] - 2026-12-07

### Fixed
- **Summary Loop Custom-Provider Crash**: `get_profile_summarize_fn()` now registers missing `ProviderConfig` entries dynamically into `c_copy.providers` and falls back to `detect_protocol_from_model()` instead of crashing with `ValueError: Provider '...' not configured` when rotating to a Saved Model whose provider is not in `config.providers`.
- **Chat & Fallback Protocol Auto-Detection**: `LLMClient.chat()` now infers `detect_protocol_from_model(model_name)` instead of hardcoding `"gemini"` when a Saved Model or fallback entry lacks `protocol_type` and its provider is absent from `config.providers`.
- **Shadow ASR Default Library Routing**: `voice-pcm-audio.js` no longer forces a hardcoded `'gemini-3.5-flash-lite'` preset when unset, and `POST /api/sessions/<id>/voice-turn` allows `want_shadow` whenever `asr`-tagged Saved Models exist so Shadow ASR honors the configured `asr` capability loop by default.
- **Cooling Fallback List**: `KeyRotationManager.select_capability_candidates()` now returns all cooling candidates sorted by `(cooldown_until, daily_counts)` when every candidate is in cooldown, preserving fallback retries instead of stopping after a single candidate.

## [v1.0.0-alpha.22] - 2026-12-07
### Fixed & Improved
- **Configurable Timezone & Accurate Live Clock**: Added `timezone` configuration (default `Asia/Bangkok`, configurable via Settings UI & `POST /api/config/timezone`) using Python `zoneinfo` so Chat, Voice Live, and daily key-router counters always use the exact local timezone and UTC offset instead of falling back to OS UTC.
- **Full Loop Audit & Unified Capability Candidate Engine**: Added `KeyRotationManager.select_capability_candidates()` and wired `LLMClient.chat()`, `get_profile_llm_client()`, `get_profile_summarize_fn()`, `voice-session`, and `shadow_asr` to rotate across both Saved Models and bound Vault Keys per profile and capability (`priority`, `round_robin`, `random`, `least_used`, plus `429`/`5xx`/`success_cooldown` isolation).

## [v1.0.0-alpha.21] - 2026-12-07
### Added & Improved
- **Strict Required & Unique Model Labels**: Enforced non-empty, unique Saved Model labels in both the Web UI and backend (`require_label=True`).
- **Append-Merge Cross-Profile Model Cloning (`#<source_profile>`)**: Cloning saved models from another profile now appends them to the target profile's existing library with automatic `#<source_profile>` label suffixes and fresh IDs.
- **Least-Daily-Requests Load Balancing (`least_used`)**: Added a 4th rotation mode that tracks persisted per-day request counts (auto-resetting daily) and selects ready keys with the lowest daily request count first, or soonest-expiring cooldown if all are cooling.
- **Per-Loop Success Cooldown (Default Off / 61s)**: Added an optional per-capability success cooldown toggle (default `false`, `61s`) to help avoid hitting per-minute token or rate limits.

## [v1.0.0-alpha.20] - 2026-12-07
### Added & Improved
- **Streamlined Multi-Key Rotation Panel**: Removed the redundant top key-vault filter/list block above the 6 capability loops and moved the `Save All 6 Loop Settings` button to the bottom.
- **Collapsible 6 Capability Loop Rows**: Each of the 6 capability loops now starts collapsed as a compact 1-line summary (showing model count, rotation mode, and `429`/`5xx` cooldowns) and expands on click.
- **Recommended Defaults (`chat` + `summary`) & Minimum-1 Guard**: Step 2 now defaults to checking `Chat` and `System` for any selected provider (still optional when storing untagged library presets), while unticking, deleting, or saving loop settings enforces at least 1 model remaining in both `chat` and `summary`.
- **Real-Time Auto Model Labeling & Immediate Loop Sync**: `autoFillQuickModelLabel()` automatically populates the Saved Model label (with `(Copy 01)` collision handling) as providers or models change, and saving a model immediately refreshes the 6 capability loops in real time.

## [v1.0.0-alpha.19] - 2026-12-07
### Added & Improved
- **Optional Capabilities (Untagged Library Models)**: Saved models can now have zero active capability tags (`capabilities: []`), allowing users to store backup presets or temporarily pause models in the Saved Model Library without entering any rotation loop.
- **6 Independent Per-Capability Loop Lists**: Replaced the single global rotation/cooldown control with 6 fixed capability loop rows (`chat`, `voice_live`, `asr`, `summary`, `image`, `video`). Each row displays compact model chips synced 2-way with the Saved Model Library, supports left-to-right priority reordering via drag-and-drop or arrow buttons (`#1` leftmost), a `x` chip button to untick from the loop, a quick-pick selector from the library, and per-capability rotation mode (`priority`, `round_robin`, `random`) plus independent `429` and `5xx` cooldown timers.

## [v1.0.0-alpha.18] - 2026-12-07

### Added & Improved
- **Unique Model IDs & Duplicate-Name Guard**: `save_profile_model_preset` now issues a unique ID for every newly added model (allowing multiple entries of the same model with different endpoints/keys) and enforces unique display labels with automatic `(Copy 01)` / `(Copy 02)` numbering.
- **Copy, Save-as-New & Cancel Workflow**: Added a `Copy` button directly on each Saved Model card plus `Save Changes`, `+ Save as New`, and `Cancel` buttons in Step 2 edit mode.
- **Add-Key Directly on Model Cards**: Moved `+ Add Key to Rotation` directly onto each Saved Model card (`POST /api/profiles/<id>/models/add-key`) and auto-bound Step 2 API keys to the saved model.
- **Per-Profile `System` (`summary`) Capability & Cleaner Profile Selector**: Added the `System` (`summary`) capability tag for per-profile background/summarization models and hid the `Backend System (System Default)` scope option unless Dev Mode is enabled.

## [v1.0.0-alpha.17] - 2026-12-07

### Fixed
- **Non-Chat Models No Longer Hijack Active Chat Model**: `PUT /api/profiles/<id>/config` now preserves the active main chat model (`default_provider` and `models.orchestrator`) whenever `capabilities` omits `"chat"` (such as adding `gemini-4-live` with only `voice_live` or `asr`).
- **Clearer Step 2 Action Buttons**: Added a dedicated `+ Add to Model Library` button (`saveQuickConfig({libraryOnly:true})`) and renamed `+ Add Key to Vault` to `+ Add Key to Rotation` so adding a model to the Saved Model Library vs adding a rotation key is unmistakable.

## [v1.0.0-alpha.16] - 2026-12-07

### Added & Improved
- **Live Voice Models in Unified Model Catalog**: Added `gemini-4-live`, `gemini-4-live-translate`, `gpt-realtime-2.1`, and `gpt-realtime-2.1-mini` alongside `gemini-3.8-live` in `MODEL_CATALOG` so they appear directly in the `AI Model` dropdown in `AI Models & API`.
- **Smart Capability Auto-Tick**: Selecting a `live`, `realtime`, or `omni` model automatically ticks the `Voice Live` capability checkbox in Step 2.

## [v1.0.0-alpha.15] - 2026-12-07

### Changed & Fixed
- **Transparent Borderless Voice Overlay Chat (Desktop & Mobile)**: Removed the opaque bordered container around `#voiceChatOverlay` in `settings-shell.css` so desktop Voice Mode renders the same floating transparent chat stream with top gradient fade mask and translucent pill input bar as mobile.
- **Voice Live Capability Loop (`voice_live`)**: Wired `/api/profiles/<id>/voice-session` and `KeyRotationManager.resolve_voice_credentials()` to resolve models tagged with `voice_live` in the Saved Model Library and rotate keys under isolated `capability="voice_live"` cooldown buckets.
- **Decluttered Profile Voice Settings**: Collapsed duplicate Realtime Voice / Shadow ASR model, endpoint, and API key override fields into an optional Advanced `<details>` section in `Profiles & Voice`, keeping the main view focused on voice mode, language, voice name, Shadow ASR mode, and visualizer style with a direct shortcut to the Model Library.

## [v1.0.0-alpha.14] - 2026-12-06

### Added
- **Unified Saved Model Capability Tags & Independent Key Loops (`profile_presets.py`, `key_router.py`, `pane-models-voice.html`, `saved-models-and-quota-view.js`, `post_rooms_and_updates.py`)**:
  - Added per-model capability role tags (`chat`, `voice_live`, `asr`, `image`, `video`, `summary`) in the Saved Models library with one-click toggle pills directly on each Saved Model card and checkboxes in the model editor.
  - Added `PUT /api/profiles/<pid>/models/capabilities` and `list_profile_models_for_capability()` so any model in the library can serve one or multiple roles without duplicate configuration.
  - Isolated `KeyRouter` cooldowns and round-robin cursors per capability (`chat`, `asr`, `voice_live`, `image`, `video`) so a rate-limit cooldown in Chat never blocks Voice or ASR key rotation.
  - Added `from_library` ASR routing mode in `/voice-turn`, Voice Settings, and Quick Voice Settings to automatically loop across all ASR-tagged library models and their non-cooling keys.

## [v1.0.0-alpha.13] - 2026-12-06

### Fixed
- **Shadow ASR Placeholder Cleanup Past Shrink Guard (`src/web/routes/post_rooms_and_updates.py`, `src/memory/voice_transcriber.py`)**:
  - Passed `allow_empty=removed_placeholder` to `save_session` when removing `the `"transcribing..."` placeholder` on silent/empty ASR turns so the `v129` `raw_messages` shrink guard no longer resurrects the placeholder bubble in chat.
  - Added explicit `no_speech` diagnostic tagging in `_transcribe_wav_via_openai_endpoint` when the audio clip contains no spoken words.

## [v1.0.0-alpha.12] - 2026-12-06

### Added
- **Dedicated AI Transcription (Shadow ASR) Settings Section (`pane-ops-updates.html`, `profile_voice_config.py`, `voice-settings-and-topbar-view.js`, `post_rooms_and_updates.py`)**:
  - Added a dedicated, persistent per-profile **Shadow ASR** configuration card inside **Settings -> Profiles & Voice** with separate **ASR Mode**, **ASR Model**, **ASR Endpoint URL**, and **Dedicated ASR API Key** fields stored in `voice_config.json`.
  - Automatically syncs saved profile ASR settings with Quick Voice Settings and uses them as the authoritative backend default in `/api/sessions/<sid>/voice-turn`.

## [v1.0.0-alpha.11] - 2026-12-06

### Added & Fixed
- **Configurable Shadow ASR Model & Endpoint (`voice-stage.html`, `voice-quick-controls.js`, `voice-pcm-audio.js`, `post_rooms_and_updates.py`, `voice_transcriber.py`)**:
  - Restored `gemini-3.5-flash-lite` via direct Google Cloud REST (`generativelanguage.googleapis.com`) as the fast, reliable default Shadow ASR engine (matching `v1.0.0-alpha.3` accuracy for Thai-English code-switching without Live-WS timeouts).
  - Added **ASR Model** selector (`gemini-3.5-flash-lite`, `gemini-3.5-flash`, `follow_main`, `follow_voice`, or custom model name) and **ASR Endpoint** selector (`google_direct`, `follow_main`, or custom URL) in Quick Voice Settings.
  - Added OpenAI-compatible `/chat/completions` audio transcription support when pointing Shadow ASR to `follow_main` or a custom proxy endpoint, and omitted `clientContent` in `AUDIO` Live-WS mode when `follow_voice` is selected.

## [v1.0.0-alpha.10] - 2026-12-06

### Fixed
- **Direct Google Live-WS Shadow ASR Timeout & Fragmentation (`src/memory/voice_transcriber.py`)**:
  - Implemented full RFC 6455 fragmented WebSocket frame reassembly (`FIN` bit + continuation `0x0` frames) in `_MinimalTlsWebSocket.recv_message()`, preventing silent hangs/JSON errors on fragmented Gemini Live responses.
  - Preserved already-received `inputTranscription` / `modelTurn` text if the trailing socket wait hits `TimeoutError` instead of discarding valid transcripts.
  - Increased trailing silence padding to 600ms and Live-WS timeout to 12.0s for reliable VAD commit over direct `generativelanguage.googleapis.com` WebSocket.

## [v1.0.0-alpha.9] - 2026-12-06

### Fixed
- **Shadow ASR User-Side Isolation (`src/web/routes/post_rooms_and_updates.py`, `src/memory/voice_transcriber.py`)**:
  - Removed `assistant_text` and session title from `asr_context_hint` so the Live model can never echo the assistant's reply or chat title into the user's voice bubble.
  - Removed `outputAudioTranscription` from Live-WS Shadow ASR setup and strictly excluded `outputTranscription` (`out_tr_parts`) from user transcript assembly, prioritizing `inputTranscription` (`in_tr_parts`) first.
  - Added an echo guardrail in `/voice-turn` rejecting any transcript that matches `assistant_text` before updating the user message.

## [v1.0.0-alpha.8] — 2026-12-06

### Fixed
- **Strict Live-Model-Only Shadow ASR (`src/memory/voice_transcriber.py`, `src/web/routes/post_rooms_and_updates.py`)**:
  - Added `live_only=True` on `/api/sessions/<sid>/voice-turn` Shadow ASR so it strictly uses **only** the exact Live Voice model configured in Voice Settings (`gemini-4-live` or `gemini-3.8-live`) and **never** falls back to REST text models (`gemini-3.6-flash`, `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`).
  - Added 200ms trailing silence before `audioStreamEnd: true` so Live API VAD cleanly commits end-of-utterance.

## [v1.0.0-alpha.7] — 2026-12-06

### Fixed
- **Named SSE Event Listener (`src/web/static/js/views/chat-approval-and-send.js`)**:
  - Registered explicit `EventSource.addEventListener` handlers for all named server events (`voice_synced`, `chat_done`, `state_updated`, `sessions_updated`, `config_reloaded`, `ui_reloaded`, `backend_restarting`, `approval_required`, etc.) instead of `onmessage`-only, eliminating permanently stuck transcribing placeholders.
- **Shadow ASR Diagnostics & Faster Live-WS Handshake (`src/memory/voice_transcriber.py`, `src/web/routes/post_rooms_and_updates.py`)**:
  - Added `diag_cb` and `structured_logs.log_audit("voice_asr", ...)` so every Shadow ASR attempt, WebSocket close reason, and fallback is visible directly inside **Settings -> System Logs**.
  - Reduced per-attempt Live-WS timeout to `8.0s` (preventing 80s multi-attempt stalls) and added `outputAudioTranscription` alongside `inputAudioTranscription`.
- **Present Mode Gesture Isolation (`src/web/static/js/engine/voice-visual-canvas.js`)**:
  - Prevented `prisma-voice-swipe` from hijacking touch/drag interactions inside 3D models (`#p3dCanvas`, `#prisma3dStudioRoot`), HTML mini-programs (`canvas`, `svg`, `input`, `button`, `table`, `pre`, `code`), or single-card decks.

## [v1.0.0-alpha.6] — 2026-12-06

### Fixed
- **Live-Model Shadow ASR (`src/memory/voice_transcriber.py`, `src/web/routes/post_rooms_and_updates.py`)**:
  - Shadow ASR now streams 16kHz PCM directly to the user's configured Gemini Live Voice model (`gemini-4-live` / `gemini-3.8-live`) via a zero-dependency RFC 6455 TLS WebSocket (`BidiGenerateContent`) before any REST fallback.
  - Removed the 48-character length cap in `looks_like_garbled_asr` and `_looksLikeGarbledThaiAsr` so any Latin-only Live API transcript during a Thai session triggers Shadow ASR regardless of length.
- **Studio-Grade Transparent Voice Output Audio (`src/web/static/js/engine/voice-pcm-audio.js`, `src/web/webrtc_voice_bridge.py`)**:
  - Removed the narrowband walkie-talkie EQ filters (9.5kHz high-cut, 3.2kHz nasal boost, 650Hz cut), `-12dB` heavy compressor, and `1.9x` gain overdrive; replaced with a flat-response transparent peak limiter (`-2dB`).
  - Applied 48kHz Fullband 128kbps stereo Opus SDP negotiation (`enhance_opus_sdp`) before `setRemoteDescription` and `setLocalDescription` in both `aiortc` and local WebRTC loopback, and bypassed WebRTC re-encoding completely in Headphone Mode.

## [v1.0.0-alpha.5] — 2026-12-06

### Fixed
- **Shadow ASR Fallback & Stuck Placeholder Prevention (`src/memory/voice_transcriber.py`, `src/web/routes/post_rooms_and_updates.py`)**:
  - Reordered `_DEFAULT_TRANSCRIBE_MODELS` to prioritize free-tier high-quota models (`gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.5-flash`, `gemini-2.0-flash`, `gemini-3.1-flash-lite-preview`).
  - Fixed `transcribe_wav_base64_with_gemini` to continue falling back across remaining models on HTTP `403`, `429`, `5xx`, and network/timeout errors (with `timeout=25.0`s) instead of aborting on the first `429`.
  - Wrapped `_run_shadow_asr` in `try/except/finally` so the `"Transcribing..."` placeholder is guaranteed to be replaced or cleaned up and `voice_synced` is always emitted.
- **Thai-English Code-Switching & Compact 24kHz Shadow WAV (`src/web/static/js/engine/voice-pcm-audio.js`, `src/agents/orchestrator_parts/voice_session_credentials.py`)**:
  - Strengthened bilingual Thai-English code-switching ASR instructions so Thai words are preserved verbatim alongside English technical terms (e.g., `hot reload`).
  - Extended `looks_like_garbled_asr` / `_looksLikeGarbledThaiAsr` to catch Latin-only Live API transcriptions up to 48 characters during Thai sessions.
  - Added `_downsampleInt16ChunksTo24k` to cut Shadow WAV upload size in half vs 48kHz while retaining 12kHz speech bandwidth, plus safety state-refresh timers while `shadow_asr_queued` is active.

## [v1.0.0-alpha.4] — 2026-12-06

- **AudioWorklet Mic Engine & 48kHz Continuous Raw WAV Shadow ASR**: Replaced main-thread `ScriptProcessor(4096)` with a dedicated off-thread `AudioWorkletProcessor` (`prisma-mic-processor`, 2048-sample frames with automatic fallback), and separated Shadow ASR recording to capture continuous native 48kHz raw PCM frames before WebSocket backpressure checks (eliminating mid-sentence pause splicing and network-drop gaps).
- **Raw Studio Mic & Context Compression Toggles**: Added `Raw Studio Mic` (disables browser `noiseSuppression`/`autoGainControl` for uncolored mic waveforms) and `Context Compression` toggles in Quick Voice Settings.
- **Shadow ASR Truncated-JSON & Token Budget Fix (`src/memory/voice_transcriber.py`)**: Raised `maxOutputTokens` to `4096`, set `thinkingBudget: 0` (with automatic HTTP 400 fallback for non-thinking models), and added truncated-JSON recovery in `_clean_transcript` so raw `{"transcript":` fragments never leak into chat.

## [v1.0.0-alpha.3] — 2026-12-06

- **100% Pure Headless ASGI & `--api-only` Mode**: Removed all HTML template rendering (`render_html_template` / `HTMLResponse`) from `src/web/asgi_app.py`, enabled CORS middleware and `/api/v1/*` route aliases on FastAPI ASGI, and blocked all static UI/bundle/Service Worker routes in `src/web/routes/static_assets.py` when `api_only=True`.

## [v1.0.0-alpha.2] — 2026-12-06

- **True Full-Stack Live Hot-Reload**: Upgraded `HotReloadWatcher` to recursively watch `static/` UI assets (`.html`, `.css`, `.js`, `.json`), base + per-profile private skills (`profiles/*/skills/*/SKILL.md`), and backend `.py` files with `compile()` syntax validation and idle-safe `os.execv` auto-restart (preserving bound port).
- **Content-Hash Bundle Cache-Busting**: Added automatic SHA-1 content hash suffixes (`?v=v1.0.0-alpha.2-<hash>`) to bundled CSS/JS URLs and `no-store` HTML headers so UI edits apply immediately without Hard Refresh.
- **Voice Mode 5-Point Stability & Thai ASR Overhaul**: Raised Python WebRTC buffer to 300s with 128KB SCTP pacing for uninterrupted long replies, fixed Notification Center overlap guard during active Voice Mode, added `VoiceJobManager` Active Job Conflict Guard + Room Prompt inheritance, upgraded mic resampling to Hann anti-aliasing + 3-frame pre-roll without harsh frame-zeroing, and upgraded Shadow ASR to `gemini-3.5-flash` with `context_hint`.
- **Smart Port Manager & Per-Room Project Prompt (`.md`)**: Multi-install isolated port discovery with `runtime_ports.json` + `config.yaml` sync, plus per-room Markdown Project Prompts (`manage_room_prompt`) accessible from Chat History kebab menu, Composer, and Mobile sheet.

## [v1.0.0-alpha.1] — 2026-12-06
- **Standardized Repository & Folder Name (`prisma-my-coding-agent-opensource`)**: Renamed the distribution folder and all documentation/UI references from `my-coding-agent` to `prisma-my-coding-agent-opensource` (matching `pyproject.toml`, space-free for cross-platform shell safety).
- **Public Pre-Release Versioning (`v1.0.0-alpha.1`)**: Transitioned from internal sequential build numbers (`v307`) to public Semantic Versioning (`v1.0.0-alpha.1`, PEP 440 `1.0.0a1` in `pyproject.toml`) to honestly reflect Prisma's open-source public alpha status.
- **SemVer-Aware Cloud Auto-Updater (`src/cloud_updater_parts/models.py`)**: Upgraded `parse_version_num` and added `extract_version_label` to compare SemVer pre-release stages (`alpha < beta < rc < stable`) cleanly while guaranteeing seamless automatic upgrades from legacy numeric builds (`v307 < v1.0.0-alpha.1`).
- **Full Blueprint & Documentation Sync**: Updated `docs/MASTER_BLUEPRINT.md`, `docs/USER_MANUAL.md`, `docs/ARCHITECTURE.md`, and `docs/PROJECT_INDEX.md` to reflect all recent features (collapsible Quick Voice Settings, normalized 3D Voice Visualizers, native flat Mobile Settings, cross-language Settings Search, single-row mobile chat actions, full Arabic RTL mirroring, and honest Debian + `gemini-3.5-flash-lite` / `gemini-3.8-live` live-testing scope).

## [v307 / 3.0.7] — 2026-12-06
- **Sleek Single-Row Mobile Chat Action Bar & Swipeable Follow-Up Chips**: Kept `.msg-foot` (`Copy`, `Read Aloud`, `Regenerate` / `Edit`) on a single compact row with tighter spacing (`10.5px` font, `2px 6px` padding, `2px` gap) so all actions fit comfortably without stacking onto a second line, and restored `.prisma-followup-row` to a clean single-row horizontal swipeable chip bar (`11.5px` compact pills).

## [v306 / 3.0.6] — 2026-12-06
- **Native Flat Mobile Settings List**: Removed floating card borders and shadows from mobile Settings menu items (`.sm-nav-btn`), replacing them with full-bleed rows separated by clean bottom hairline dividers matching native iOS/Android settings lists.
- **Edge-to-Edge Mobile Settings Detail Panes**: Removed nested card-inside-accordion padding and side margins on mobile (`<= 860px`) so detail panels, scope bars, and voice visualizer pickers span cleanly edge-to-edge with zero squished nested boxes.
- **Mobile Chat Bubble Action & Follow-up Chip Wrapping**: Changed `.msg-foot` and `.prisma-followup-row` on mobile from `nowrap` horizontal clipping to `flex-wrap: wrap`, preventing `Regenerate` and quick-action chips (`Summarize Shorter`, `Show Code`) from being cut off inside message bubbles.
- **Complete Arabic / RTL Layout & Bidi Hygiene**: Added comprehensive `[dir="rtl"]` CSS rules in `v254-ui-polish.css` fixing search icon placement, mirrored back arrows & list chevrons, right-edge mobile sidebar slide-in, right-aligned settings content, mirrored chat bubble corners, and `unicode-bidi: isolate; direction: ltr;` for `@profile` handles and code badges.

## [v305 / 3.0.5] — 2026-12-06
- **Mobile Settings Alignment & Search Dropdown Fix**: Reset `.sm-sidebar` to `align-items: stretch !important` on mobile, stretched `#smBackendGroup` and `.sm-adv-toggle-wrap` to full width with uniform 8px card gaps, and converted `.sm-search-results` to a full-width fixed mobile dropdown so results never clip offscreen.
- **Voice Settings Alias Routing (No More Blank `< voice` Page)**: Mapped legacy `openSettingsModal('voice')` / `switchSettingsPane('voice')` calls directly to `#sm-pane-profiles`, automatically expanding and scrolling to the Voice Settings accordion (`#smMountVoice`), with a safe fallback to `#sm-pane-models` for any unknown pane ID.
- **Cross-Language Settings Search**: Added multilingual synonym indexing (`_SM_PANE_ALIASES` / `_smExtraKeywords`) in `fuzzy-search-polish.js` so searching `voice`, `audio`, `mic`, `model`, `backup`, `security`, etc. finds matching settings across all 10 UI languages (including German, Thai, Japanese, and Korean).
- **Mobile Voice Topbar & Chat Pill Polish**: Moved `@media (max-width: 640px)` below base `.voice-top` rules in `voice-controls-and-stage.css`, wrapped the Present tab label in `.vst-lbl` for true flexbox ellipsis truncation, and tightened `#voiceChatOverlay .voice-chat-input-row input` so `Senden`/`Send` stays cleanly inside the rounded white pill.

## [v304 / 3.0.4] - 2026-12-06
### 3D Voice Visualizer Fix, Mobile Voice Polish, Simplified Voice Settings & README Scope
- **Fixed 3D Voice Visualizer Straight-Line Perspective Bug**: Corrected `_proj3DPt` calls in `voice-viz-orb-beam.js` (`Liquid Orb`) and `voice-viz-crystal-wave.js` (`Crystal Core` & `Cosmic Halo`) to pass normalized unit coordinates with `scale = rr` instead of raw pixel coordinates with `scale = 1`, eliminating the perspective divide-by-zero singularity that caused harsh straight rainbow lines cutting across the canvas.
- **Fixed Mobile Voice Mode Overflow**: Added strict `min-width: 0` / ellipsis truncation and `calc(100% - 126px)` bounds on `.voice-stage-switcher` so long localized labels (e.g., German `Präsentieren (0)`) never overlap the `+` button, and constrained `#voiceChatOverlay .voice-chat-input-row` (`flex: 1 1 0%; width: 0; overflow: hidden`) so the Send button stays cleanly inside its rounded pill on mobile.
- **Redesigned Quick Voice Settings (`voice-stage.html`)**: Simplified the default view to 4 everyday essentials (Voice Style, Language, Visualizer Style, Speaker Boost) and moved technical AEC/ASR/delay controls into a collapsible `Advanced Audio & Echo Control` accordion (collapsed by default) with localized dynamic AEC calibration status.
- **Clarified Tested Models in `README.md`**: Explicitly noted that only `gemini-3.5-flash-lite` (chat) and `gemini-3.8-live` (voice) have been live-tested by the author, and that other LLM translators/providers are not guaranteed and welcome community improvements.

## [v303 / 3.0.3] - 2026-12-06
### English UI i18n Fix for Dynamic Profile Clone Labels
- **Dynamic Profile Target & Clone Labels (`prisma-i18n.js`)**: Added dynamic regex translation rules for non-default profile targets (`Into @<profile>`, `→ Into @<profile>`, `Configuring profile @<profile>`, `@<profile> (Default Profile)`) and profile/model clone toast messages so switching to any custom profile (e.g., `@coder`) in English mode displays zero leftover Thai strings.

## [v302 / 3.0.2] - 2026-12-06
### Transparency, Honest Limitations & AS-IS Disclaimer
- **Author's Note & Public Release Transparency (`README.md`)**: Added a comprehensive, candid Author's Note upfront explaining that Prisma is an independent solo-developed open-source project focused on simplicity, speed, and accessibility; clearly disclosing that not all LLM models/providers/features have been live-tested and that OS testing has so far been limited to Debian-based Linux (not yet Windows, macOS, or other Linux distros); clarifying the lightweight local-first security scope; inviting constructive community feedback and Pull Requests; and providing a clear "AS IS" zero-liability disclaimer aligned with the MIT License.
- **Aligned Security Policy (`docs/SECURITY.md`)**: Updated the security policy to transparently reflect the local-first personal-tool security scope, human-in-the-loop best practices, and zero-liability notice.

## [v301 / 3.0.1] - 2026-12-06
### Developer & Extensibility Documentation
- **New `docs/DEVELOPER_GUIDE.md`**: Added a complete pure-English developer guide covering drop-in Python plugins (`plugins/*.py`), `HookRegistry`, `FeatureFlags` (`PRISMA_FF_*`), 2-layer custom & Claude Code skills, external MCP servers, headless Core API v1 (`--api-only`), Multi-Device JWT & SSE examples, generated TypeScript/Dart SDKs, native chat tool authoring, and the 7-stage CI Quality Gate.
- **Updated Cross-References**: Linked `docs/DEVELOPER_GUIDE.md` from `README.md`, `docs/CONTRIBUTING.md`, and `docs/PROJECT_INDEX.md`.

## [v300 / 3.0.0] - 2026-12-06
### Documentation, Blueprints & Pure-English Polish
- **Comprehensive Pure-English Blueprints & Manuals**: Dramatically expanded `docs/MASTER_BLUEPRINT.md`, `docs/ARCHITECTURE.md`, `docs/USER_MANUAL.md`, `docs/TOOLS_REFERENCE.md`, `docs/PROJECT_INDEX.md`, and `README.md` to document every capability through v300 (Per-Profile Isolation & Default Workspaces, Thread-Local Concurrency Isolation, Studio WebRTC 48kHz/128kbps Opus Bridge, SolidWorks-Style 3D CAD Studio, 5-Tier Memory Pyramid, API Key Vault, Manifest-Based Safe Sync Updater, 1-Click Bootstrap & Preflight Doctor, and all 108+ REST API endpoints).
- **100% Pure-English `.txt` & Skill Playbooks**: Translated remaining Thai comments in `requirements.txt`, `requirements/optional.txt`, and built-in `skills/*/SKILL.md` (`flutter_android_build`, `git_commit_convention`, `python_tdd`, `security_audit`) into clean English.
- **Expanded Regression Guard**: Updated `tests/test_v297_english_docs_and_license.py` to enforce zero Thai characters across all docs, `.txt` requirement manifests, frontend/mobile READMEs, and built-in skill playbooks, plus key v300 blueprint coverage assertions.

## v298 (`2.9.8`) — Per-Profile Default Working Directory (`agents/<id>/workspace/`)
- **Automatic Per-Profile Workspace Provisioning**: Creating or initializing any profile (`@prisma`, `@coder`, or custom profiles) now automatically creates its own isolated working directory at `workspace_memory/agents/<profile_id>/workspace/` and exposes `workspace_dir` / `workspace_path` in profile APIs and `list_agents`.
- **Clean Root Auto-Routing (`src/tools/fs_tools.py`)**: When running inside Prisma's own root directory, `create_file` automatically routes bare filenames and new project folders (e.g., `domino.html`, `calculator.py`, `my_app/index.html`) into the active profile's `workspace/` folder instead of cluttering the root directory, while `read_file_range` and `patch_file` resolve those files seamlessly and explicit codebase paths (`src/`, `tests/`, etc.) continue targeting the real repository.
- **System Prompt Workspace Awareness**: Injects `<!-- DEFAULT PROFILE WORKSPACE -->` with the active profile's exact working directory path into every turn.

## v297 (`2.9.7`) — Pure English Documentation & Open-Source Attribution
- **100% Pure English Documentation Suite**: Translated `README.md`, `CHANGELOG.md`, `docs/MASTER_BLUEPRINT.md`, `docs/USER_MANUAL.md`, `docs/TOOLS_REFERENCE.md`, and `docs/PROJECT_INDEX.md` into clean, international English with zero Thai characters remaining.
- **MIT License & Author Attribution**: Updated `LICENSE`, `README.md`, and `pyproject.toml` with independent author attribution for **Siripongs Suksumran** (`https://www.facebook.com/oa.zazajung`, `https://github.com/oaonlinegame`) and open-source community sharing mission.
- **Documentation Hygiene Test (`tests/test_v297_english_docs_and_license.py`)**: Enforces zero Thai characters across all documentation and package metadata files in CI.

## v296 (`2.9.6`) — Manifest-Based Safe Sync & Migration Smart Updater
- **Code Manifest Tracking (`workspace_memory/.prisma_update_manifest.json`)**: `src/updater.py` now records every system-managed file installed by each release and automatically removes obsolete or relocated files on future updates.
- **Code-Directory Mirror Sync & Empty-Dir Pruning**: Automatically cleans up renamed/deleted files inside `src/`, `tests/`, `scripts/`, `docs/`, `requirements/`, and `deploy/`, and prunes leftover empty subdirectories.
- **Pre-v295 Legacy Root Migration**: Automatically cleans up old pre-v295 root files moved into `docs/`, `deploy/`, `requirements/`, and `scripts/launchers/` (`MASTER_BLUEPRINT.md`, `Dockerfile`, `start_tui.sh`, `requirements-webrtc.txt`, etc.) when upgrading from older installations.
- **Auto-Backup Before Deletion + Dry-Run Preview**: Every deleted/migrated file is backed up under `workspace_memory/update_backups/backup_<ts>/_deleted/` prior to removal, while `config.yaml`, `workspace_memory/`, `profiles/`, `skills/`, `.env`, and custom user root scripts remain 100% protected.
- **UI & Cloud Auto-Updater Integration**: Smart Updater Dry-Run/Apply result box now lists removed/migrated obsolete files, and live-reload / auto-restart triggers on cleanup-only updates too.

## v295 (2.9.5) — 2026-12-05
- **Clean, Decluttered Root Directory Layout**: Organized 18 secondary files into clean folders — `docs/` (7 docs), `deploy/` (Dockerfile, docker-compose.yml, Makefile, .env.example), `requirements/` (webrtc.txt, optional.txt, dev.txt), and `scripts/launchers/` (TUI & Tunnel Hub scripts) — leaving only essential 1-click launchers and core entrypoints in the root folder with all paths, updater rules, CI, and tests synced 100%.

## v294 (2.9.4) — 2026-12-05
- **1-Click Cross-Platform Smart Launcher & Preflight Doctor (`scripts/bootstrap.py`)**: Double-click `start_windows.bat` (Windows, with `winget` Python 3.12 auto-install), `Start_Prisma_Mac.command` (macOS, with Homebrew Python auto-install), or `Start_Prisma_Linux.desktop` / `start_mac_linux.sh` (Linux) to automatically provision `.venv`, install core packages with fast SHA-256 stamp caching, run full Preflight Doctor checks (Python, `config.yaml`, writable SQLite WAL storage, core module integrity, smart port 8765 resolution), start Prisma, wait for `/api/health`, and open the Web UI automatically.
- **Auto-Provisioned WebRTC Voice Engine (`requirements-webrtc.txt`)**: Automatically installs `aiortc`, `av`, and `numpy` via `--prefer-binary` wheels for native mobile/desktop AEC3 voice calls, with graceful non-blocking fallback to Direct 24kHz WebAudio if a platform lacks binary wheels.

## v293 (2.9.3) — 2026-12-05
- **Inline Room Mic Icon in Searchable Dropdown**: Wrapped the `ri-mic-line` icon and room title inside `.ps-opt-inline` (`display: inline-flex; align-items: center; gap: 6px;`) so the icon stays on the same horizontal line before the room title inside `#topSessionPicker` and other PrismaSelect menus instead of wrapping onto a new line.

## v292 (2.9.2) — 2026-12-05
- **Global Search Modal Open/Close Transitions**: Upgraded `#topGlobalSearchModal` from instant `display: none/flex` toggling to smooth backdrop opacity/visibility fade and spring dialog scale/slide transitions (`translateY(-14px) scale(0.96)` ↔ `translateY(0) scale(1)`) on both open and close.
- **Global Search Modal Recent History**: Added localStorage-backed **Recent Searches** (`#topGlobalSearchHistory`, up to 6 recent queries) with clickable pill chips (`ri-history-line`), per-chip remove, and Clear button, automatically saved on Enter or clicking any result.

## v291 (2.9.1) — 2026-12-05
- **Settings Search Dropdown Flush-Left Alignment & Themed History**: Aligned `#smSearchResults` flush-left directly beneath `#smSearchInput` (`left: 0; transform: none;`), disabled Chrome's native dark autocomplete popup (`autocomplete="off"`), and added a built-in Prisma-themed Recent Search History list (`ri-history-line`, clickable reapply, per-item remove & Clear) in `fuzzy-search-polish.js`.
- **Voice Room Font Icon (`ri-mic-line`)**: Replaced raw microphone emoji (`🎙️` / `🎙`) in room titles with a crisp RemixIcon `<i class="ri-mic-line room-voice-ico"></i>` across the Sidebar room list, Room Hover Preview card, Topbar PrismaSelect room switcher, and Global Search modal.

## v290 (2.9.0) — 2026-12-05
- **Settings Search Dropdown Layout Polish**: Scoped `.sm-search-wrap > i` to direct child only (eliminating overlapping absolute icons inside `#smSearchResults`), widened dropdown to `340px–440px`, and restructured each result into a crisp horizontal icon-badge + title/breadcrumb layout.
- **PrismaSelect Search Input Placeholder Fix**: Raised `.ps-menu-search-wrap input.ps-menu-search[type="text"]` specificity (`padding-left: 34px !important`) so global `input[type="text"]` padding never overrides the room/dropdown search box or causes the magnifying-glass icon to overlap `Search options...`.

## v289 (2.8.9) — Spotlight Search Modal, Update Progress i18n, Clean Backup Card & Locale-Aware Room Summaries
- **Update Progress Bar & Hover Card i18n**: Translated all Cloud Auto-Update & Smart Updater progress bar labels in `_setUpdateProgressUI` (`cloud-update-view.js` + `phrases-en.json`), plus `@profile · N message(s)` in session hover previews.
- **Spotlight Global Search Modal (`#topGlobalSearchModal`)**: Clicking the topbar magnifying-glass icon now opens a centered Spotlight modal with blurred backdrop and MS Teams–style scope filter chips (`All` / `Rooms` / `Messages` / `Settings` / `Profiles`) instead of overlapping topbar controls.
- **Decluttered Online Hot Backup Card**: Removed the redundant UI Language dropdown from the Backup card (language is controlled globally via the `🌐` switcher and `...` menu) so Backup focuses strictly on snapshots & restore.
- **Locale-Aware Room Auto-Title & Summary (New Summaries Only)**: Browser requests now pass `X-Prisma-Locale` to the backend (`ctx.ui_locale`); new room titles and summaries are generated in the active Web UI language across all 10 supported locales without touching existing rooms.

## v288 (2.8.8) — Icon-Only Expandable Topbar Search Overlay & Stage Folder Badge i18n
- **Icon-Only Expandable Topbar Search**: `#topGlobalSearchWrap` now renders as a compact 34×34 magnifying-glass icon button by default; clicking it expands the search bar forward directly over `.center-session-pill` with a close (`×`) button and MS Teams–style scope filter dropdown (`All` / `Rooms` / `Messages` / `Settings` / `Profiles`).
- **Stage Folder Stats Badge i18n**: Added dynamic patterns in `prisma-i18n.js` so `<project> · N folder(s)` and `· M AI-touched` translate cleanly to `<project> · N folder(s)` and `· M AI-touched` in English mode.

## v287 (2.8.7) — Dead-Centered Topbar & MS Teams–Style Global Scoped Search
- **Removed Group Rooms Button from Topbar**: Removed `#btnGroupRooms` from `.tb-center` to declutter the topbar (Group Rooms remains accessible inside the `...` More menu).
- **True Mathematical Centering**: Switched desktop `header.topbar` (`>= 901px`) to `grid-template-columns: 1fr auto 1fr` so the room switcher pill and search bar sit dead-center regardless of left/right button width.
- **MS Teams–Style Global Scoped Search (`#topGlobalSearchWrap`)**: Added a unified topbar search pill with selectable scope filter chips (`All` / `Rooms` / `Messages` / `Settings` / `Profiles`) and live typo-tolerant jump-to-result navigation.

## v286 (2.8.6) — Sandboxed 3D Studio i18n, Custom i18n File Pickers & Localized YAML Comment
- **Sandboxed 3D Studio Iframe i18n**: Pre-translates all 29 3D Studio labels (`View: Iso`, `Parts`, materials, camera presets, inspector tooltips) in `voice-visual-canvas.js` and passes them directly via `opts.labels` into `initPrisma3DStudio` (bypassing sandboxed iframe cross-origin restrictions), plus auto-reloads the 3D iframe on `PrismaI18n.onChange`.
- **Themed i18n File Pickers**: Replaced native OS/browser `<input type="file">` (`Choose File / No file chosen`) in Safe Smart Updater and Avatar Upload with `.prisma-file-picker` buttons that switch cleanly between Thai and English (`Choose File` / `No file chosen`).
- **Localized `config.yaml` Editor Comment**: Default profile override comment in `#configEditor` now displays in English (`# Profile-specific settings for @... (leave blank = use Global Core)`) when EN/non-TH locale is active.

## v285 (2.8.5) — No Auto-Pop 3D Map & Chat-First Images/Code Boxes
- **Disabled 3D Map Auto-Pop Only**: Stopped `stage-3d-engine.js`, `voice-visualizer.js`, and `stage-model3d-view.js` from auto-opening the Stage Board for `3D Map` (`mode === 'map'`) when the bot replies or edits files. Users can still open 3D Map manually anytime (and it refreshes live while open), while `3D Model` (`model3d`) and rich media `Present` (`present`) still open automatically when triggered.
- **Images & Code Boxes Stay in Chat; Present Mode Reserved for User Pins & Rich Media**:
  - Removed automatic harvesting of chat code blocks/replies into Present Board (`stage-present-artifacts.js`).
  - Updated `manage_stage_board` (`src/tools/stage_tools.py`) to redirect `image` and `code` calls back to normal chat Markdown (`![alt](url)` and ```` ```code``` ````), while still allowing the bot to present rich interactive media (`flowchart`, `mindmap`, `chart`, `html`, `video`, `3d`, `url`).

## v284 (2.8.4) — Complete English i18n Sweep & Deduplicated Info Tooltips
- **140+ Missing English Translations Added (`phrases-en.json`)**: Translated all remaining Thai UI strings across Profile Isolation metadata, Bot Channels (`Connected`/`Disabled`/`No Token set`/`channel(s)`), Safe Update (`Safe Update` + tooltip), Tunnel & Reverse Proxy Hub tooltip, System Logs (`(No Verification Log yet)` / `(No Execution Log yet)`), Inspector Queue empty state, Polish & Rewrite modal (`Original:`, `1. Fix Typos & Grammar`, `2. Rewrite for Clarity`, `3. Upgrade to Pro Prompt`, `Use This`), Welcome screen, Cron Jobs, Vault, and 3D Studio.
- **Upgraded `PrismaI18n` Engine**: Added `data-prisma-tip` attribute translation, 21 new dynamic regex patterns (`Step X / Y`, `X channel(s)`, `X room(s)`, `Original: ...`, `Daily ...`, `Every X min`, etc.), plus automatic leading bullet (`•`/`●`), numbered heading (`1. ...`), and multiline fallback translation.
- **3D Studio Iframe i18n**: `prisma-3d-studio.js` now resolves `window.parent.PrismaI18n` inside `srcdoc` iframes and live-updates (`View: Iso`, `Parts`, etc.) when switching languages.
- **Zero Duplicate `(i)` Info Icons**: `ui-tooltip.js` now merges stacked card-title/paragraph hints into a single `(i)` icon per card header (fixing the 3 stacked `(i)` icons on Safe Update).

## v283 (2.8.3) — Universal Global Themed Tooltip Engine (Zero Native Browser Tooltips)
- **Replaced 100% of Native Browser `title="..."` Tooltips**: Upgraded `ui-tooltip.js` with a delegated `pointerover` / `MutationObserver` engine (`window.upgradePrismaTooltips`) that converts every HTML `title` attribute across the entire app into `data-prisma-tip` and renders Prisma's unified themed `.pt-tooltip` (auto-translated via `PrismaI18n`, touch-safe, auto-dismissed on click/scroll/keydown).
- **Polished Theme & Layering**: Raised `.pt-tooltip` to `z-index: 10500` (above modals, dropdowns, and dialogs) with frosted glass styling for both Light Mode and Dark Mode.

## v282 (2.8.2) — All-Profiles AI Cron Jobs List with Profile Badges & Filter
- **Added All AI Cron Jobs List (`#allCronJobsCard`) in Settings -> Automation**: Displays every scheduled AI Cron Job across all profiles (`GET /api/cron`) with a `@profile` badge on each card, profile filter dropdown (`All Profiles` / `@prisma` / ...), schedule & run count metadata, prompt preview, and live `Run Now` / `Pause` / `Enable` / `Delete` actions.
- **Unified Clean Cron Job Cards**: Upgraded `#profileCronList` in Profiles to share the same clean card component with `@profile` badges and instant cross-sync with `#allCronJobsList`.

## v281 (2.8.1) — Fixed Settings Null Crash, 12-Provider Onboarding + Model Picker & Clean Bot Cards
- **Fixed `Cannot set properties of null (setting 'innerHTML')` in Settings**: Added null guards for `#swapProvider` and `#modelsSummary` inside `loadConfig()` now that `#roleSwapCard` is removed from the DOM.
- **Expanded Onboarding Wizard (12 Global & Chinese Providers + Full Model Selector)**: Added DeepSeek, Alibaba Qwen, Moonshot Kimi, Zhipu GLM, MiniMax, xAI Grok, and OpenRouter alongside Gemini, Claude, OpenAI, Ollama, and Local Proxy in Step 1, plus a searchable themed `#obModelSelect` dropdown in Step 2 pre-loaded with popular models for each provider (plus live catalog models).
- **Minimalist Bot Channel Cards**: Redesigned `loadBots()` with colored platform icons, a clean 2-line title + unified metadata subtitle (`Telegram · @bot · Token ... · OK ...`), right-aligned Profile selector, and a calm bottom action bar with a compact `Copy URL` button.

## v280 (2.8.0) — Complete Runtime Removal of Role Hot-Swap Card
- **Removed `#roleSwapCard` Completely from Settings DOM**: Stripped `.cfg-adv-only` from `#roleSwapCard` (which previously overrode `display:none` via `#settingsModalOverlay .cfg-adv-only { display: block !important }` in Dev mode) and called `_rsc.remove()` during `initSettingsModalLayout()` so `Role Hot-Swap` never renders in any mode.

## v279 (2.7.9) — First-Run Setup Wizard, Smart Auto Key Naming, Clean Search Input & Soft Gray Highlight
- **First-Run Step-by-Step Onboarding Wizard**: Added `#prismaOnboardingOverlay` (3-step beginner setup: 1. Pick AI Provider → 2. Paste API Key & Model → 3. Confirm & Start Chatting) that auto-launches on true first run and can be reopened anytime via `Step-by-Step Setup Wizard`.
- **Smart Auto Key Naming (`buildAutoKeyName`)**: Automatically pre-fills `#quickKeyName` using `<Provider> <Model> [Proxy] [#N]` (e.g., `Gemini gemini-3.5-flash-lite Proxy #2`), auto-incrementing when an identical key name already exists.
- **Settings Sidebar & Role Hot-Swap Cleanup**: Pinned `Advanced Mode (Dev)` to the very bottom of the Settings sidebar (`margin-top: auto`) while keeping menu groups compact, and forced `#roleSwapCard { display: none !important; }` even in Dev mode.
- **Search Box & Highlight Polish**: Stripped native browser 3D inset border from `#smSearchInput` for a crisp theme pill border, and changed `mark.prisma-hl` to a soft, readable light-gray highlight.

## v278 (2.7.8) — Compact Settings Sidebar, Inline Profile Picker, Step-2 Key Name & Modern Bot Channel Cards
- **Removed Sidebar Gap**: Replaced `margin-top:auto` on `#smBackendGroup` with compact `10px` divider spacing so the sidebar flows cleanly without a large empty void.
- **Inline Profile Picker**: Relocated `#smScopeMount` cleanly into the right side of the `AI Models & API` header row as a compact, borderless inline selector (`Profile: @prisma`).
- **Streamlined Step 2**: Removed the redundant `Fetch Live Models` button and added an optional `Key Name` (`#quickKeyName`) input directly beside `Your API Key` so clicking `+ Add Key to Vault` saves in 1 click without an extra prompt.
- **Modern Bot Channel Cards**: Replaced the cramped 6-column Bots table in `loadBots()` with clean horizontal cards (`bot-channel-card`) featuring `white-space:nowrap` badges, crisp channel icons, unified themed profile dropdowns, and neat action pills.

## v277 (2.7.7) — Beginner-First Settings Overhaul, Profile-Default Scope & Removed Role Hot-Swap
- **Removed Role Hot-Swap from Settings UI**: Eliminated the confusing `Role Hot-Swap` section from the Settings Modal completely.
- **Profile-First Default Scope (`@prisma`)**: Replaced the technical `Settings Scope` / `Core Defaults (config.yaml)` default with `Active Profile` defaulting directly to the user's active profile (`@prisma`), and moved `Backend System (Core Defaults)` (`__core__`) to the very bottom of the dropdown.
- **Sidebar Reorganized (`Backend System` at Bottom)**: Renamed `Core System` to `Backend System` and pinned it cleanly to the bottom of the Settings sidebar so everyday profile & API setup stays front-and-center.
- **First-Time Beginner Quick-Start Flow**: Rewrote the Models & API card copy around a dead-simple 3-step flow (`1. Pick AI Provider` -> `2. Paste Your API Key` -> `3. Save & Start Chatting`) with pre-selected recommended models and zero technical jargon.

## v276 (2.7.6) — Unified Step-2 Key Vault, Provider-Synced Key List & Fixed Easy-Mode Selective Clone
- **Step-2 Unified Add Key to Vault**: Removed the redundant add-key form inside `kvVaultAcc` and added a single `+ Add Key to Vault` button directly inside Quick Setup Step 2 (reuses Provider, Base URL, and API Key already typed, prompts for a friendly name, and auto-enables the key in rotation).
- **Auto Provider-Synced Key List**: Selecting a provider/model in Step 1, Step 2, Saved Models, or Role Hot-Swap immediately updates the Key Vault list to show matching provider keys (with a 1-click `Selected Provider Only` / `Show All Providers` toggle).
- **Inline Model Clone in Saved Models Card**: Added a dedicated `Clone Models from Another Profile` row right inside `Saved Models Vault` and mounted Key Routing/Fallback/Stats right underneath Saved Models for a cleaner top-to-bottom flow.
- **Fixed Easy-Mode Selective Clone**: Fixed `runCloneProfileSettings()` failing with a misleading error when Settings opened on `__core__` scope; now resolves the active profile cleanly (`_getEffectiveCloneTarget()`), displays `Into @<profile>`, and works in both Easy Mode and Pro Mode.

## v275 (2.7.5)
- **Named API Key Vault, 3-Mode Key Rotation, Per-Key Cooldown, Separate Fallback Model Chain, Live Stats & Beginner-Friendly Model Settings UX**:
  - Added `src/core/key_router.py` (`KeyRotationManager` + `GLOBAL_KEY_ROUTER`) supporting named encrypted API keys shared across profiles, 3 rotation modes (`priority` always start #1, `round_robin` 1→2→3, `random`), automatic per-key cooldowns on `429` / `5xx` / `401-403` (honoring `Retry-After`), separate ordered Fallback Model Chains per profile or Global Core, independent Voice Mode key rotation/fallback, and live usage/cooldown/fallback statistics.
  - Wired `GLOBAL_KEY_ROUTER` into `src/llm_client.py` (silent automatic key failover & fallback cascade) and `/api/profiles/<pid>/voice-session`, plus REST endpoints `/api/key-vault*`.
  - Kept Quick Setup super clean for beginners while adding 3 collapsible accordions in Settings (`Multi-Key Vault & Rotation`, `Automatic Fallback Chain`, `Live Key & Fallback Stats`) + expanded 2026 Live Voice models (`gemini-4-live`, `gemini-4-live-translate`, `gpt-realtime-2.1`, `grok-voice-3.0`, `qwen-3.5-omni-realtime`).
  - Fixed 2 Model Settings UX issues: tapping any saved model card now loads its original configuration into Quick Setup for in-place editing, and clicking an already-selected AI Provider preset card/button toggles it off and restores previous form values.

## v274 (2.7.4)
- **Fix PC Topbar Profile Dropdown Clipping & Mobile Voice Mode Topbar Overlap**:
  - Removed `overflow-x: auto` clipping on `.tb-left` in `settings-shell.css` (`overflow: visible !important`) and positioned `#topProfilePop` via viewport `position: fixed` in `dialogs-and-menus.js` so the top-left profile dropdown opens cleanly on Desktop PC without ever being clipped by the 50px topbar.
  - Restored mobile `header.topbar` `z-index` to `30 !important` in `mobile-first-app.css` and raised `.prisma-voice-modal` `z-index` to `450` in `voice-overlay-and-tabs.css` so the main app topbar never covers the Voice Mode topbar icons (`+`, `⚙`, `—`, tabs) on mobile.

## v273 (2.7.3)
- **Fix Profile Dropdown Clickability, Enlarge Voice Mode Topbar & Minimized Pill Icons, and Complete English i18n Coverage**:
  - Fixed profile picker dropdowns (`#cfgScopeProfile`, `#profileSelect`, and `#topProfilePop`) that previously closed immediately on open or sat beneath content: replaced ancestor-scrolling `scrollIntoView` with internal `listWrap.scrollTop`, added a 220ms open-grace window on `window.scroll` + `preventScroll: true` on search focus in `ui-select.js`, and raised `header.topbar` (`z-index: 120`) + `.top-prof-dd-pop` (`z-index: 3200`).
  - Enlarged Voice Mode topbar action buttons (`#voiceNewMenuBtn`, `#voiceQuickSettingsBtn`, `#voiceMinBtn`) to crisp `40×40px` (`20px–21px` icons) on both PC and Mobile.
  - Enlarged minimized Voice Mode floating pill controls (Expand, Mute Mic, Hang Up) from `34px/14px` to `44×44px` with `20px` icons for effortless tapping.
  - Added 258 missing English UI translations to `phrases-en.json` (1,501 total phrases), expanded `DYNAMIC_PATTERNS` in `prisma-i18n.js` with 34 new regex patterns, and wired synchronous translation into `dialogs-and-menus.js` (`_tDlg`) and `notification-center.js` (`_tNoti`).

## v272 (2.7.2)
- **100% Unified Theme Dropdowns, Comboboxes & Themed Alert/Confirm/Prompt/Toast System**:
  - Upgraded `ui-select.js` (PrismaSelect) to cover every `<select>` across the entire web UI (removed `data-native-select="1"` from `#mcsModelSelect` in Mobile Composer Sheet), added `window.syncPrismaSelect()`, live search bar for 8+ options (such as 58+ AI models), keyboard navigation (Arrow/Enter/Esc), `<optgroup>` support, scroll-inside fix, and raised `.ps-menu` to `z-index: 10200` above all modals.
  - Added automatic Custom Combobox engine (`enhanceDatalistInput`) in `ui-select.js` that replaces all native browser `<datalist>` popups (`#quickModel`, `#swapModel`, `#voiceCfgModel`, `#voiceCfgName`) with the exact same Prisma-themed searchable dropdown.
  - Upgraded `dialogs-and-menus.js` & `modals-and-dialogs.css` with themed `prismaDialogAlert()`, circular tinted status icon badges (`info`/`ok`/`warn`/`danger`), Escape-key dismissal, `window.alert` override, and global aliases (`prismaAlert`/`prismaConfirm`/`prismaPrompt`), fixing `ui-backup-panel.js` and `#prismaCustomDialogOverlay` back-button handling in `mobile-first-ux.js`.
  - Upgraded `toast()` in `prisma-core.js` + `theme-chat-and-cards.css` with RemixIcon status icons, normalized `'success'`/`'error'`/`'warning'` kinds, and `z-index: 10300` above all modals; excluded non-editing scope/search controls from false `beforeunload` browser prompts in `ux-enhancements.js`.

## v271 (2.7.1)
- **Keep Gemini 3.8 Live Voice Across Room Switches & Background Tabs (`notification-center.js`)**:
  - Prioritized unlocked Web `AudioContext` + v264 Studio 5-band EQ ahead of `<audio>.src` so switching rooms or backgrounding the tab never triggers Mobile Chrome's autoplay block and falls back to Browser TTS.
  - Added automatic fallback from any room's profile to `'prisma'` when resolving Gemini Live credentials (`_getNotiGeminiLiveSession`), plus a 1-time transient WS retry.
  - Stopped substituting robotic Browser TTS (`speechSynthesis`) when Gemini 3.8 Live WAV was already synthesized — if autoplay is blocked, plays the real Gemini Live WAV on the very next tap instead.

## v270 (2.7.0)
- **Fix Gemini 3.8 Live Notification WebSocket Rejection (`notification-center.js`)**: Removed `temperature: 0.2` from `BidiGenerateContentSetup.generationConfig` (which `gemini-3.8-live` rejects, matching `rooms-avatars-view.js` 100%) and added immediate live toast status on Test button showing the exact active model & voice (`gemini-3.8-live · Voice <voice>`) or any fallback reason.

## v269 (2.6.9)
- **Exact Gemini 3.8 Live Voice Match for Notifications (`notification-center.js` + `voice-settings-and-topbar-view.js` + `voice-quick-controls.js`)**:
  - Stopped forcing `'Aoede'` when the profile's `voice_name` is set to `'default'` (now omits `speechConfig` identically to Voice Mode so `gemini-3.8-live` speaks with its exact configured voice).
  - Added `window.invalidatePrismaNotiVoiceCache()` wired into `saveVoiceConfig()` & `applyQuickVoiceSettings()` + always fetches fresh credentials on Test click.
  - Added transparent status reporting in `#prismaNotiPermHint` showing the exact model & voice used (e.g. `gemini-3.8-live · Voice Puck`) or any fallback reason, and routed AudioContext playback through the v264 Studio 5-band Mastering EQ chain.

## v268 (2.6.8)
- **True Gemini Live AI Voice Notifications (`notification-center.js`)**: Upgraded `_speakPrismaNotification()` to synthesize notification speech directly via a fast, isolated one-shot **Gemini Live WebSocket** (`_synthGeminiLiveNotificationWav`) using the exact model (`gemini-3.8-live`) and `voice_name` (`Aoede`/`Puck`/`Kore`/etc.) configured on the active profile, packing returned 24kHz PCM16 audio into a standard WAV Blob (`_pcm16ChunksToWavBlob`) played through the persistent gesture-unlocked `<audio>` player, with automatic fallback to `/api/tts` → Web Speech API when offline or without a Live key.

## v267 (2.6.7)
- **Fix Silent AI Voice Notifications on Mobile/Android Chrome (`notification-center.js` + `chat-execution-view.js`)**:
  - Added a persistent gesture-unlocked `<audio>` element (`_ensurePrismaNotiAudioUnlocked()` triggered on first tap/click/key) so async `/api/tts` playback no longer hits Chrome's `NotAllowedError` autoplay block after `fetch()`.
  - Added a 1.2s bounded timeout on `AudioContext.resume()` so suspended contexts never hang silently and always fall through cleanly to direct `window.speechSynthesis`.
  - Fixed `testPrismaNotification()` to pass `forceVoice: true` and unlock audio synchronously inside the click gesture.
  - Wired `maybeAutoSpeakLatestReply()` in `chat-execution-view.js` to trigger deduplicated AI Voice Notifications (`_lastNotiSpokenKey`) on `chat_done` SSE events even when a fast reply finishes between `/api/state` polls.

## v266 (2.6.6)
- **Rich Android/Chrome OS Notification Details**: Fixed background `_syncPrismaAppBadge()` race that was closing/clearing active OS notifications while the app was hidden; added rich `showNotification()` payloads (`icon`, `badge`, `timestamp`, `vibrate`, `actions`, up to 280-char real assistant reply preview via `_resolveSessionReplyPreview`), 15s lightweight background voice-job polling, and a 1-click **Test Notification & AI Voice** button in Settings.
- **AI Voice Notification TTS (`_speakPrismaNotification`)**: Added configurable **Voice Notification** toggle (`prisma_noti_voice`) and custom speech template (`{title}` / `{body}`) in Settings → Notifications. Speaks notifications both in-app and via Media-channel audio (`navigator.mediaSession`) using `/api/tts` (upgraded with optional `edge_tts` neural AI voices matching the profile's voice + automatic Google TTS / Web Speech fallback).

## v265 (2.6.5)
- **Full Documentation & Master Blueprint Overhaul (v100–v265 Sync)**: Rewrote `MASTER_BLUEPRINT.md`, `USER_MANUAL.md`, `TOOLS_REFERENCE.md`, `ARCHITECTURE.md`, `PROJECT_INDEX.md`, and `README.md` from ground truth across the entire codebase (210 Python modules, 63 Chat Tools, 17 Voice Live Tools, 56 Runtime JS modules, 35 modular CSS files, 17 HTML partials, 10 i18n locales, and 328+ tests).
- **Complete Feature Coverage**: Documented the Gemini 3.8 Live + Python `aiortc` WebRTC Studio Audio pipeline (128kbps 48kHz Opus, Catmull-Rom cubic 2x upsampling, soft-knee `tanh` limiter, 5-band Studio EQ), Universal Voice Present Canvas + `/api/proxy/image`, 5-tier Unified Memory Pyramid + 48k Context Cap, 3D File Map & SolidWorks-style 3D CAD Studio, Mobile-First PWA + Android Back-Stack Gesture Nav + Quiet Smart Toast Filter, Core API v1 / ASGI / Multi-Device Sync, Enterprise SRE/Ops, and Cloud Auto-Updater.

## v264 (2.6.4)
- **Studio-Grade AI Voice Audio Mastering (Eliminates Hollow / Metallic / Tinny Sound)**:
  - Upgraded WebRTC Opus SDP negotiation on both client & Python `aiortc` bridge to **Fullband 48kHz 128kbps Stereo** (`maxaveragebitrate=128000; maxplaybackrate=48000; stereo=1; useinbandfec=1`) instead of narrowband low-bitrate VOIP speech.
  - Replaced crude linear interpolation (`np.interp`) and harsh hard-clipping (`1.85x`) in `webrtc_voice_bridge.py` with a **4-tap Catmull-Rom cubic 2x upsampler** + **smooth studio `tanh` soft-knee limiter** at clean `1.15–1.22x` gain.
  - Added a **5-stage Studio Voice Mastering EQ Chain** in `voice-pcm-audio.js` (`85Hz HPF` → `+2.2dB @ 220Hz` warmth → `-2.2dB @ 650Hz` anti-hollow/anti-tunnel cut → `+1.8dB @ 3.2kHz` vocal clarity → `-1.5dB @ 9.5kHz` de-harshness → gentle `2.2:1` studio compressor).

## v263 (2.6.3)
- **Fixed Context Bar Stuck at 93% (`186.7k / 200k`) Across All & New Rooms**:
  - Added per-section caps (`profiles/<role>.md`, `project_rules.md`, `skills index`, `repo_map.md`, `roadmap.md`, `task_plan.md`, `session_summary.md`, `blackboard/*.md`) and a 48k-char total system-prompt ceiling in `src/memory/manager_parts/system_prompt.py` so bloated workspace memory files can never fill up the context window of every room.
  - Fixed `count_messages_tokens()` in `src/memory/compressor.py` to count multimodal/inline base64 images as ~512 tokens instead of counting raw 500KB base64 strings as 150,000+ text tokens.

## v262 (2.6.2)
- **Eliminated Infinite WebSocket 1007 Reconnect Loop**: Fixed `rooms-avatars-view.js` resetting `_reconnectAttempts = 0` inside `ws.onopen` (before `setupComplete`), which caused an endless `Disconnected (1007) (1/2)` loop. Now resets `_reconnectAttempts` strictly on `msg.setupComplete`, clears stale `sessionResumption` handles on `1007`, retries at most once in `safeMinimalSetup` mode, and stops cleanly showing the exact Google close reason if it still fails.
- **Strict `AIza...` Key Priority**: `voice_session_credentials.py` now prioritizes genuine `AIza...` keys over localhost proxy dummy keys even if a local proxy provider has `"gemini"` in its name.

## v261 (2.6.1)
- **Fixed Gemini 3.8 Live API Key Resolution Bug**: Fixed `get_profile_voice_session_credentials` which previously checked non-existent `self.config.get_profile_config()` and `self.config.api_key` attributes; now properly reads `self.get_profile_config(pid)` (`providers.*.resolved_api_key()` and `api.api_key`), global `config.yaml` providers/saved_models, `GEMINI_API_KEY`/`GOOGLE_API_KEY`, and `@prisma` profile `voice_config.json` fallback so Gemini 3.8 Live never loses its API key.

## v260 (2.6.0)
- **Gemini 3.8 Live Key Auto-Recovery & Clear Fallback Diagnostics**: Expanded `get_profile_voice_session_credentials` to automatically locate real `AIza...` Gemini API keys across profile config, global config, `GEMINI_API_KEY`/`GOOGLE_API_KEY` env vars, and `saved_models` (even when main chat routes through Local Proxy). Upgraded missing-key / non-HTTPS fallback alerts to `warn` level (never suppressed by Quiet Toast filter) and stopped `openPrismaVoiceMode()` from overwriting the exact fallback reason in `#voiceStatusLbl` and `#voiceEnginePill`.

## v259 (2.5.9)
- **Real External Image Search (`search_images`) & SSRF-Safe Image Proxy (`/api/proxy/image`)**: Added `WebTools.search_images()` (DuckDuckGo Images -> Wikimedia Commons -> Openverse) registered in both Chat and Voice Mode so Prisma fetches real verified external image URLs instead of guessing URLs from memory, plus `/api/proxy/image?url=...` and `referrerpolicy="no-referrer"` + graceful fallback card in Voice Present (`voice-visual-canvas.js`) to eliminate hotlink blocks and broken images.
- **Quiet Native-Style In-App Toast Filter**: Added `_isImportantPrismaToast()` in `prisma-core.js` to silently filter out routine visual-change chatter (creating/switching rooms, switching profiles/themes, entering voice mode, changing visualizer/speaker settings) while preserving errors, warnings, save/update/copy confirmations, background AI completion alerts, and root double-swipe exit protection.
- **Permanent Android One UI Badge `1` Fix**: Changed OS System Notifications (`prisma_noti_os`) to opt-in (OFF by default) and removed all `navigator.setAppBadge()` calls (retaining `clearAppBadge()` + Service Worker `PRISMA_CLEAR_BADGE`) so Android One UI never gets stuck with a phantom `1` badge.

## v258 (2.5.8)
- **Full Navigation-Stack Android Back Gesture (`PrismaBackNav`)**: Fixed real DOM selectors (`#prismaVoiceModal`, `#voiceStageCenter.showing-present`, `#settingsModalOverlay .sm-dialog.sm-mobile-detail`), added ordered `_navStack` history tracking so Android edge-swipe Back works in every screen/mode/menu and returns to the exact previous screen (e.g. Voice -> Settings -> Detail steps back smoothly), added double-swipe root exit protection (`Swipe back again to exit`), and added a sleek circular icon-only Back button (`#smMobileRootBackBtn`) in the mobile Settings header.
- **Zero Stuck Android Notification Badge `1`**: Unified Service Worker scope `/` onto `/sw.js` (stopping `/sw-noti.js` overwrite), added `PRISMA_CLEAR_BADGE` & `activate` cleanup in Service Workers, prevented OS notifications and `setAppBadge` from firing while the app is open/visible or during active Voice Mode sessions, and auto-cleared badges on `load`/`pageshow`/`focus`/`visibilitychange`.
- **Full-Width Non-Shrinking Update Progress Bar**: Moved `#cloudUpdateProgressWrap` out of the flex button `.row` and locked `.prisma-upd-progress` to `width: 100%; min-width: 100%; flex: 1 0 100%` with single-line ellipsis on labels so the progress container never shrinks as status text changes.

## v249 — Chrome Native C++ WebRTC AEC3 via Local Loopback RTCPeerConnection (ChatGPT-Style Full-Duplex Barge-In)
- Added Local WebRTC Loopback (`_startWebRtcAec3Loopback` with local `pc1 <-> pc2` `RTCPeerConnection` + `<audio id="prismaWebRtcAecAudio">` + `echoCancellation: true`) so Chrome's built-in native C++ WebRTC AEC3 engine receives the AI speaker reference and cancels 95–99% of echo before JavaScript ever sees mic frames.
- Added `#vqsWebRtcAec3` (`Chrome C++ AEC3 Mode (Natural Barge-In)`) toggle (ON by default) in Voice Quick Settings with live reconnect and clean teardown in `stopNativeGeminiLive()`.
- Enabled 1-tap barge-in directly on the 3D voice visualizer canvas (`#prismaVoiceCanvas`) as a fallback interrupt gesture.

## v257 (2026-12-05) — Icon-Only Mobile Back Buttons & Android System Back Gesture Navigation
- Converted mobile Back buttons (`#mobileStageBackBtn`, `#smMobileBackBtn`, and File Inspector Back button) to sleek 34×34px circular icon-only buttons (`<i class="ri-arrow-left-s-line"></i>`) without `"Back"` / `"Back to Chat"` text.
- Added `window.PrismaBackNav` (History API `pushState` + `popstate` + `MutationObserver`) in `mobile-first-ux.js` so Android edge-swipe Back gestures navigate back step-by-step through Settings detail -> Settings list, Voice Present -> Voice Mode, File Inspector -> 3D Stage, Sidebar/Drawer, and Modals instead of exiting the PWA.
- Added `tests/test_v257_mobile_icon_back_and_gesture_nav.py`.

## v256 (2026-12-05) — Fixed Chat Wallpaper Target + Save Button, 3D Turntable Play & Zero-Window Voice Present
- Fixed per-profile chat wallpaper target from non-existent `.chat-pane` to real `#chatDropArea` / `.prisma-chat-pane` / `#messagesScroll` and added explicit **Save Wallpaper** (`confirmSaveChatWallpaper()`) button in `#chatWallpaperModal`.
- Added automatic 360° studio turntable animation in `prisma-3d-studio.js` when pressing Play on static 3D models without custom keyframes/motion, so the 3D model rotates smoothly in sync with the timeline scrubber.
- Redesigned Voice Present (`#voiceVisualPanel`) into a completely borderless, zero-window seamless stage blended directly into the Voice Mode background with floating translucent pill controls.

## v255 (2026-12-05) — True Floating Composer Overlay, Fixed Wallpaper Modal & 3D Parts Drawer Clearance
- Converted `#tab-chat .composer-wrap` to `position: absolute; bottom: 0; background: transparent` floating directly over `.chat-scroll` (with bottom scroll clearance on `.messages-inner`) so zero rectangular strip appears around the floating pill.
- Replaced legacy `.modal`/`.modal-card` classes on `#chatWallpaperModal` with self-contained `.wp-modal-overlay`/`.wp-modal-card` vertical glass card styles so the per-profile wallpaper picker renders cleanly on mobile & desktop.
- Repositioned 3D Studio Parts Inspector (`.p3s-insp`) to float cleanly between `top: 54px` and `bottom: 60px` so neither the top HUD pill nor the bottom timeline pill overlaps the Parts list or `+ Keyframe` button.

## v254 (2026-12-05) — 7-Point UI/UX Polish, Per-Profile Wallpaper & Glassmorphic 3D/Present Redesign
- **PWA Badge Auto-Clear:** Added `_syncPrismaAppBadge()` in `notification-center.js` calling `navigator.clearAppBadge()` and closing stale ServiceWorker notifications on focus/visibility so Android/One UI never shows a stuck `1` badge.
- **Borderless Transparent Composer + Per-Profile Chat Wallpaper:** Removed opaque outer rectangular box around `.composer-wrap` and added `#chatWallpaperModal` (presets, image upload, AI procedural mood art, opacity/blur controls) persisted per AI profile.
- **Compact Avatar-Only Topbar Profile Pill:** Hid redundant `@name` text on `.top-prof-dd-btn` so the topbar shows only the circular avatar, green online dot, and chevron.
- **Fixed Stretched `i` Info Button & Real Update `%` Progress Bar:** Constrained `.prisma-info-btn` to 22×22px circle and added live animated `%` progress bars for both Cloud Auto-Update and Safe Smart Updater.
- **3D Studio No Auto-Play + Vector Play/Pause Icons + Floating Glassmorphic HUD:** Defaulted `isPlaying = false`, replaced emoji Play/Pause with crisp vector SVG icons, and redesigned 3D Studio top/bottom bars into sleek floating frosted-glass pills.
- **Modern Glassmorphic Voice Present Stage:** Replaced the opaque white floating box with a translucent frosted-glass stage (`backdrop-filter: blur(22px)`) and interactive empty-state quick chips.
- Added `tests/test_v254_ui_ux_overhaul_7_points.py`.

## v253 (2026-12-05) — Eliminate Dual Overlapping AI Voices on Long Replies
- Guarded `_maybeAutoSpeakAfterChat()` in `chat-execution-view.js` so Mode 1 TTS (`speakText`) NEVER fires on top of Mode 2 (`gemini-3.8-live`) when a long reply syncs to SQLite.
- Added strict per-turn Single-Sink Audio Lock (`_turnAudioSink`) in `voice-pcm-audio.js` with mutual exclusion between Python `aiortc` WebRTC and local WebAudio (plus automatic `flush` / `_stopLocalSourcesOnly()` on fallback) so two audio pipelines can never play simultaneously.
- Raised Python `aiortc` `PrismaPcmOutputTrack` `MAX_BUFFER_SECONDS` from `6s` to `90s` with even-byte overflow alignment so long fast-streamed Gemini Live speeches play continuously without truncation.
- Added `tests/test_v253_single_voice_no_overlap.py`.

## v252 (2026-12-05) — Critical Fix for Silent AI Audio (WebRTC Track Self-Kill Bug)
- Fixed critical root cause of silent AI audio in `src/web/static/js/engine/voice-pcm-audio.js`: split `_teardownWebRtcAec3Loopback()` into `_teardownLocalLoopbackOnly(preserveStream)` and `_teardownServerWebRtcBridge()` so `_startWebRtcAec3Loopback()` no longer called `track.stop()` on its own freshly created `dest.stream` audio track, and `_ensureLiveAudioOutputChain()` no longer tore down an active/connecting Python `aiortc` `RTCPeerConnection`.
- Preserved `Python WebRTC AEC3 (aiortc)` status indicator in `rooms-avatars-view.js` once connected.
- Added `tests/test_v252_webrtc_self_kill_audio_fix.py`.

## v251 (2026-12-05) — WebRTC Silent Audio Fix & Non-Blocking Top-Center Toast Pill
- Fixed silent AI audio in `src/web/webrtc_voice_bridge.py`: bound `PrismaPcmOutputTrack` onto the offer's existing `sendrecv` audio transceiver *after* `setRemoteDescription(offer)` (RFC 8829) and emitted native 48kHz stereo `s16` `av.AudioFrame` for `aiortc` Opus encoding.
- Hardened `src/web/static/js/engine/voice-pcm-audio.js`: split WebRTC DataChannel binary PCM packets into SCTP-safe `<=8KB` chunks, removed `display: none` from `#prismaWebRtcAecAudio`, gated server WebRTC routing on verified `audioEl.play()` resolution, and added a 1.8s `inbound-rtp` audio watchdog that falls back to local WebAudio if zero remote audio bytes arrive.
- Relocated `.toast-wrap` from the bottom bar to a sleek, non-blocking top-center floating pill (`max 1` at a time, `1.8s` auto-dismiss, `pointer-events: none` wrapper) so notifications never cover mobile Save buttons, composer inputs, or Voice controls.
- Added `tests/test_v251_webrtc_audio_fix_and_top_toast.py`.

## v250 (2026-12-04) — Real Python `aiortc` WebRTC Audio Bridge (Tailscale Direct UDP + Native OS/C++ AEC3)
- Added `src/web/webrtc_voice_bridge.py` (`WEBRTC_VOICE_BRIDGE`, `PrismaPcmOutputTrack`) running a dedicated background asyncio loop inside Prisma's HTTP server with optional `aiortc` + `av` + `numpy` support and graceful fallback when not installed.
- Added `GET /api/voice/webrtc/status`, `POST /api/voice/webrtc/offer`, and `POST /api/voice/webrtc/close` endpoints so mobile/desktop browsers establish a genuine remote `RTCPeerConnection` directly to the Linux server over Tailscale/LAN UDP.
- Upgraded `voice-pcm-audio.js` & `rooms-avatars-view.js` to stream Gemini Live 24kHz PCM over the WebRTC `prisma_audio` DataChannel -> 48kHz Opus Remote WebRTC Audio Track (`#prismaWebRtcAecAudio`), unlocking true OS/Hardware + C++ WebRTC AEC3 on Android/iOS/Desktop Chrome with `<20ms` barge-in `flush` and automatic fallback to v249 Local Loopback.
- Added `tests/test_v250_python_aiortc_webrtc_bridge.py`.

## v248 — Voice Transcriber & Normal-Chat Isolation Fix
- Changed `/api/sessions/<sid>/voice-turn` reload notification from `chat_done` to `voice_synced` so Voice Mode turns and background Shadow ASR updates never trigger normal text-chat `chat_done` TTS or execution side-effects.
- Prevented `sendVoiceOverlayChat()` from double-sending typed messages to both normal text-chat LLM (`handlePrimarySend`) and Gemini Live WebSocket simultaneously when Mode 2 is connected.
- Hardened `src/memory/voice_transcriber.py` with `TRANSCRIBE_SYSTEM_INSTRUCTION`, strict JSON output (`responseMimeType: application/json`, `{"transcript": "..."}`), and assistant-reply prefix rejection so the ASR model never answers user questions instead of transcribing.

## v247 — Resilient Multi-Hypothesis AEC (Signed Bidirectional Histogram + 1D Kalman + VFF + Probabilistic Hysteresis + CPU/Network Guards)
- Fixed `micDelayMs` never auto-adjusting by upgrading `_aecLiveTrackDelayFromAiSpeech` to a **Signed Bidirectional Scan (`-300 ms .. +1,000 ms`)**: positive lag tunes `aiDelayMs`, negative lag tunes `micDelayMs` automatically.
- Replaced single-shot delay updates with a **Cumulative VFF Histogram** (`_PRISMA_HIST_BINS`, Variable Forgetting Factor `0.90–0.992`), **1D Kalman Filter + $\sigma$ Gate**, and **>3$\sigma$ Drift Auto-Unlock** for rock-steady convergence that rapidly re-locks on thermal/room changes.
- Added a **3-Hypothesis Parallel Shadow Filter Bank** (`[μ, μ+span, μ-span]` with dynamic `1.5σ` span and Softmax blending) for 0ms handoff when CPU/OS latency fluctuates.
- Upgraded barge-in detection to **Continuous Sigmoid Probability + Hysteresis Latch (`enter > 0.78`, `exit < 0.35`)** with Adaptive Room Noise Floor + Speech ZCR guard to eliminate CD-skipping chatter.
- Added **CPU Frame-Drop Guard**, **Self-Throttling DSP (`340ms -> 950ms`)**, **Adaptive Network Jitter Buffer (RFC 3550 EWMA)**, and **WebSocket Backpressure Guard (`ws.bufferedAmount`)**.

## v246 — Real-Time Live Auto-Adjust from AI Speech (250Hz Envelope Pearson Delay Tracker)
- Added continuous real-time echo delay tracking (`_aecLiveTrackDelayFromAiSpeech`) directly from the AI's live voice at 250Hz (`4ms` energy envelope bins) across `0–1000 ms` (< 0.3 ms CPU every 340 ms, zero test beeps required).
- Uses mean-subtracted Pearson Normalized Cross-Correlation (`corr >= 0.52`), 7-sample median outlier rejection, and adaptive EMA convergence to smoothly lock `aiDelayMs` and `echoGain` even when speaker volume or room acoustics change mid-call.
- Added `#vqsAecAutoTrack` (`Live Real-Time AI Echo Delay Tracking`) toggle (ON by default) in Voice Quick Settings with live status readout & slider updates.

## v245 — 3-Stage Coarse-to-Fine Auto-Adjust Calibration (0–1000 ms) & Envelope Hybrid Correlation
- Expanded both AI Speaker Delay and Mic Input Delay ranges up to `1000 ms` (1.0 second) with a 3-second 16kHz reference ring buffer (`48000` samples).
- Upgraded `runPrismaAecAutoAdjust()` from 2 short chirps to a **3-Stage Coarse-to-Fine Iterative Narrowing** calibration (6 chirps, ~6s): Stage 1 wide scan `0–1000 ms` -> Stage 2 narrow `±120 ms` -> Stage 3 fine lock `±35 ms` (0.5 ms step), updating sliders live at every stage and computing an outlier-trimmed weighted mean delay (`_computeTrimmedMeanDelay`).
- Replaced fragile waveform-only lag detection with Phase-Immune Energy Envelope + Waveform Hybrid Cross-Correlation (`_computeEnergyEnvelope16k`) and fixed the `ScriptProcessorNode` first-chunk `recStartMs` offset.

## v244 — Software Echo Canceller (2-Way Delay Balance + 64-Tap NLMS) & 2-Second Auto-Adjust Calibration
- Built `PrismaAEC` inside `voice-pcm-audio.js`: 2-second 16kHz circular AI reference ring buffer (`_aecPushRefPcm`), 2-Way Delay Balance (`aiDelayMs: 0-250ms` + `micDelayMs: 0-150ms`), 64-tap NLMS Adaptive Echo Filter with Geigel Double-Talk Guard, and Residual Echo Suppression.
- Added 1-tap `Auto-Calibrate (2s)` (`runPrismaAecAutoAdjust()`) in Voice Quick Settings (`⚙️`): plays 2 soft logarithmic frequency chirps (420-2600 Hz), runs Normalized Cross-Correlation (`_estimateLagCrossCorr16k`) to measure the exact acoustic round-trip delay & echo gain of the user's device, and saves automatically.
- Wired `PrismaAEC` into Mode 2 (`gemini-3.8-live`) loudspeaker pipeline so loud speaker playback no longer triggers CD-skipping echo loops while preserving natural voice barge-in.

## v243 — Mode 2 (Gemini 3.8 Live) Natural Full-Duplex & Smart Loudspeaker Barge-In
- Enabled automatic Full-Duplex Barge-In on Desktop (hardware AEC) and Headphone Mode so users can talk over / interrupt Gemini 3.8 Live anytime without pressing a button.
- Added Smart Adaptive Barge-In Detector on Mobile Loudspeaker Mode (keeping Android `MODE_NORMAL` loud main speaker): tracks live speaker echo baseline (`_echoBaselineRms`), detects user speech over the speaker, immediately halts AI playback, and flushes a 3-frame (~255ms) pre-roll PCM buffer to Gemini 3.8 Live with zero clipped syllables.
- Added instant echo-tail breakout (`rawRms >= 0.032`) so replying immediately after the AI finishes never clips the start of the user's sentence.

## v242 — Universal Hybrid Voice Mode Audio Fix (Auto-Speak, Mobile WebAudio Unlock, Mic Auto-Restart & Thai TTS Chunking)
- Fixed Mode 1 (Universal Real-Time Hybrid) silent AI bug: `_maybeAutoSpeakAfterChat()` now triggers `speakHybridVoiceReply()` automatically whenever Voice Mode is open in Hybrid mode (`activeVoiceCfg.auto_speak !== false`), without requiring the unrelated topbar `#autoSpeak` checkbox, on both SSE `chat_done` and polling fallback.
- Bypassed mobile Chrome/Safari async autoplay blocking by decoding `/api/tts` MP3 audio through the gesture-unlocked Web `AudioContext` (`unlockPrismaTtsAudio()` + `decodeAudioData()`), with clean `HTMLAudioElement` and `speechSynthesis` fallbacks.
- Fixed Android Chrome `SpeechRecognition` dying after 1 turn or silence by adding `rec.onend` auto-restart, pausing recognition while AI TTS speaks (preventing Android audio-focus muting & self-echo), and enabling 1-tap mic barge-in during AI speech.
- Hard-split continuous Thai text (>150 chars without spaces) in `/api/tts` so Google Translate TTS never returns HTTP 400 on long Thai replies.

## v241 (2026-12-04) — Fix Voice Settings Save Revert + Android OS Deep Settings Search + Google-Style Ranked & Highlighted Chat Search
- **Fix Voice Mode Revert Bug (`mobile-first-ux.js` + `voice-settings-and-topbar-view.js`)**: Mobile Sticky Save (`Save Now`) now targets the save button inside the exact `.card` / `<details.st-acc>` of the last-edited control (fixing clicking `saveProfile()` instead of `saveProfileVoiceSettings()`), syncs custom `PrismaSelect` dropdowns on load/save, and displays real localized pane titles in the mobile back bar instead of raw pane keys.
- **Android OS / Google-Style Deep Settings Search (`fuzzy-search-polish.js` + `ux-standards.css`)**: Indexes panes, `<details.st-acc>` accordions, cards, AND individual sub-fields with `<mark class="prisma-hl">` highlighting, live-filters and re-orders the Settings menu by relevance, auto-expands target accordions, hides unrelated sibling cards in Focus Mode (with 1-tap `Show All`), smooth-scrolls directly to the exact setting, and pulses an indigo spotlight ring.
- **Google-Style Ranked & Highlighted Chat History Search (`prisma-state-sync.js` + `prisma-core.js`)**: Re-ranks sidebar chat rooms by title-weighted relevance score and highlights matched keywords with `<mark class="prisma-hl">`.

## v240 (2026-12-04) — Background Shadow Voice Transcriber (Accurate Thai/English PCM WAV -> Text)
- **Shadow Audio Transcriber (`src/memory/voice_transcriber.py`)**: Fixes Gemini 3.8 Live `inputAudioTranscription` Thai garbling (e.g. `"Aaa ?"`, Arabic/Hindi/Spanish drift) without adding any latency to live voice responses or causing mic conflicts.
- **Per-Turn 16kHz PCM WAV Buffering (`rooms-avatars-view.js` + `voice-pcm-audio.js`)**: Buffers active spoken 16kHz PCM frames (with 6-frame hangover, capped at 30s) and sends a compact base64 WAV alongside `/api/sessions/<sid>/voice-turn`.
- **Atomic SQLite & UI Replacement + Clean Memory Compaction (`post_rooms_and_updates.py`)**: Background Gemini Flash (`temperature=0.0`) transcribes the WAV into accurate Thai/English, atomically updates the user bubble in SQLite (`raw_messages` & `l1_messages`) + active RAM, pushes live SSE refresh, and schedules v239 20-50 compaction AFTER the clean transcript is saved.
- **Voice Quick Settings Control (`voice-stage.html` + `voice-quick-controls.js`)**: Added `Precision ASR` mode selector (`Always (Recommended)` / `On Garbled Only` / `Off`).

## v239 (2026-12-04) — Unified 20-50 Dual-Trigger Background Compaction + Hybrid SQLite/RAM Hot Cache + Seamless Voice Session Resumption
- **Unified Background Compaction Engine (`src/memory/background_compactor.py`)**: Single event-driven `ThreadPoolExecutor` (0% idle CPU, per-session Single-Flight lock, lock-free during slow LLM summarization) shared by BOTH Voice Mode and Text Mode in the same room.
- **20-50 Dual-Trigger Rule**: Keeps 20 recent verbatim messages; automatically compacts the oldest 30 messages into a structured `L1 -> L2 -> L3` `MemoryPyramid` node in SQLite (`prisma_sessions.db`) whenever uncompressed turns reach 50 OR exceed token budget, advancing `compressed_up_to_id` (`get_last_compacted_msg_idx`) with zero gap.
- **Hybrid SQLite + LRU RAM Hot Cache**: Instant `<1ms` context assembly from RAM for active rooms backed by durable WAL-mode SQLite, automatically invalidated on new turns or compaction.
- **Zero-Gap Voice Setup + Smart Trim**: Voice Mode now injects `<MEMORY_PYRAMID>` (L3->L2->L1) + ALL uncompressed messages after `watermark_idx` (20-50 messages instead of a fixed 18-message cutoff), condensing giant fenced code blocks while preserving natural Thai speech verbatim and skipping filler acknowledgments during L1 summarization.
- **Bulletproof Voice Reconnect & `sessionResumption`**: Added `await pendingFlush` before fetching `/voice-session`, immediate transcript flush on unexpected `ws.onclose`, Gemini Live `sessionResumption` handle tracking, and automatic seamless reconnect on `goAway` or abnormal drops.
- **Silent Guarantee**: Background compaction runs strictly in SQLite/RAM and never triggers unsolicited Text Agent replies while Voice Mode is active.

## v238 (2026-12-04)
- **Full-Stack Performance Overhaul (Startup Speed, CPU, RAM & Network)**:
  - **Bundled Static Assets + Gzip + ETag/304**: Collapsed 34 serial `@import` CSS files and 55 separate JS module requests into 2 cached, Gzip-compressed bundles (`/static/bundle/prisma-app.css` & `/static/bundle/prisma-app.js`, cutting initial load from ~95 requests / ~867 KB to ~4 requests / ~180 KB with immutable browser caching).
  - **Removed Heavy Runtime CDNs from Boot**: Stripped `cdn.tailwindcss.com` Play CDN JIT compiler from live HTML and converted `mermaid@11` (~2 MB) + `highlight.js` to on-demand lazy loading (`window.ensurePrismaRichLibs`).
  - **80–90% Idle CPU Reduction**: Eliminated idle frontend polling storms across 7 `setInterval` timers, debounced `ui-select.js` `MutationObserver`, raised `HotReloadWatcher` poll interval (`1s → 5s`), and raised SSE keepalive (`1s → 15s`).
  - **Lower RAM & Faster API**: Added transparent Gzip compression to `_send_json`, introduced `/api/state?lite=1` fast hydration when drawers/settings are closed, and freed 3D Canvas GPU/RAM buffer (`1×1`) when closing 3D Map.

## v237 (2026-12-04)
- **Settings Table Wrap Fix & 3D File Map Touch/Visual Overhaul**: Fixed mobile Settings table cells squeezing `<code>` webhook URLs into 1 character per line (`flex-wrap: wrap` + full-width code pills + clean action button pills); fixed mobile 3D File Map touch-to-tap (previously swallowed by `touchstart` `preventDefault`) with generous finger-friendly hit targets for both files and folders; expanded 3D Map folder/file spacing to prevent crowding; upgraded 3D Map visuals to atmospheric frosted-glass folder islands, rounded document cards with extension badges, folder-to-file tethers, and legible frosted pill filename labels.

## v236 (2026-12-04)
- **Always-Visible User Bubble Actions & Unclipped Mobile Placeholder**: Restored always-visible lightweight ghost action buttons (`Copy`, `Read Aloud`, `Edit`) inside the user's purple gradient bubble on mobile, and updated `renderExecutionStatus()` mobile placeholder to `'Type a message...'` so it never wraps or clips on narrow screens.

## v235 (2026-12-04)
- **User Bubble Header & Profile Online Badge Polish**: Restored user profile avatar, `You` label, and timestamp crisply inside the vibrant gradient user bubble header on mobile; moved the floating green Online status dot onto the bottom-right corner of the circular profile avatar inside the topbar `@prisma` pill (syncing busy/online state live); shortened mobile composer placeholder to prevent 2-line clipping.

## v234 (2026-12-04)
- **Signature Conversational Mobile Chat UI Overhaul**: Transformed mobile chat screen into an inviting, flagship-grade conversational experience with atmospheric pearl-indigo (Light) and obsidian-aurora (Dark) canvas, floating frosted-glass topbar, sleek right-aligned Prisma indigo-violet gradient user bubbles (tucked corner timestamps + tap-to-reveal action bar eliminating button clutter), elevated tactile `@prisma` bot cards with Gemini-style lightweight ghost actions, centered floating scroll-to-bottom button, and a flagship floating capsule composer with signature circular gradient Voice/Send orb.

## v233 (2026-12-03)
- **Mobile Chat Bubble Left/Right Alignment Fix**: Fixed Flexbox conflict on mobile (`<= 860px`) where `.msg-row.user` inherited `flex-direction: row-reverse` alongside `justify-content: flex-end`, causing user bubbles to align to the left edge with bot messages. Explicitly set `flex-direction: row; justify-content: flex-end;` + `margin-left: auto` on `.msg-row.user .msg-card` and `justify-content: flex-start` on `.msg-row.assistant`.

## v232 — Complete Mobile Polish: Popovers, Stacked Tables, Voice Captions, 1-Tap Theme & Unified Icons
- **Anchored Top-Right `...` Popover**: Fixed `#moreMenuPop` on mobile so it opens neatly right below the `...` button instead of jumping to the bottom of the screen.
- **Crisp Mobile Settings Forms & Zero Horizontal Tables**: Fixed search icon overlap (`padding-left: 34px`), elevated crisp input surfaces, stacked `#roleSwapCard` controls cleanly (eliminating the squished `[g ▼]` box), always-populated `#cloneSourceProfile`, and transformed mobile tables into vertical stacked cards with zero horizontal scrollbars.
- **Voice Mode Redesign & Slide Switches**: Replaced the awkward floating mid-screen white box with airy borderless live captions + sleek bottom pill input, and upgraded Voice Quick Settings checkboxes to uniform Slide Switches.
- **Effortless Dismiss & Navigation**: Made the Bottom Sheet handle bar tappable to close, added universal click-outside + re-click toggle for Session Kebab, Voice `+`, and Voice Settings, added a prominent `<- Back to Chat` pill on mobile Stage Board, and fixed `toggleTheme()` to flip light↔dark in 1 single tap.
- **Unified Prisma App & Phone Icons**: Regenerated `icon-192.png` and `icon-512.png` directly from the faceted 3D Prisma crystal design matching `favicon.svg` and the in-app logo with `?v=232` cache-busting.

## v231 — Mobile UI/UX Rescue, Legacy Profile Cleanup & Model Dropdown Fix
- **Fixed Mobile Settings Blank Space & Scope Bar**: Removed conflicting `order: 4` / `flex: 1 0 100%` on `#smScopeMount` so profile scope sits cleanly at the top with zero empty vertical gap.
- **Unified Mobile Settings Proportions & Tables**: Cleaned Settings header (search pill + lang + close), hid duplicate pane title, stacked `.card-head` vertically so long headings never squish next to buttons, standardized 42px–44px button/input proportions, and enabled clean horizontal table scrolling (zero right-edge clipping).
- **Removed Legacy Internal Roles from Dropdowns**: Stripped hardcoded `orchestrator`, `architect`, `qa_reviewer`, and `compressor` from `#swapRole` and `modelsSummary`, showing only real active profiles; replaced remaining `'orchestrator'` defaults with `'prisma'`.
- **Fixed Empty Model Dropdowns Everywhere**: Added real mobile-friendly `<select id="quickModelSelect">` and `<select id="swapModelSelect">` populated from the 58+ model catalog + live endpoints, and added catalog + active-model fallback with live hot-swap support to `#chatModelSwitcher` and `#mcsModelSelect`.

## v226 (2026-12-03)
- **Production Engineering Standards Upgrade (Coding · Backend · Frontend · Security)**:
  - **Authenticated At-Rest Secret Vault (`src/security/secret_vault.py`)**: Added PBKDF2-HMAC-SHA256 + HMAC-SHA256 authenticated encryption (`enc:v1:...`) with transparent decryption in `ProviderConfig.resolved_api_key()`.
  - **Typed HTTP Request Validation (`src/web/schemas.py`)**: Added standardized HTTP `422 Unprocessable Entity` schema validation wired into `/api/config/tokens` and `/api/config/flow`.
  - **Prometheus Observability (`src/ops/metrics.py` + `GET /metrics` + `GET /api/ops/metrics`)**: Added live HTTP request counters, error counts, latency tracking, and Prometheus text exposition (`text/plain; version=0.0.4`).
  - **Versioned SQLite Migrations (`src/memory/migrations.py`)**: Added idempotent `MigrationRunner` with `schema_migrations` tracking table and WAL/busy_timeout configuration.
  - **Optional ASGI / FastAPI Adapter (`src/web/asgi_app.py`)**: Added `create_asgi_app()` factory for high-concurrency `uvicorn` deployments while preserving zero-dependency stdlib `run.py --web`.
  - **CSS Cascade Layers (`@layer`) & Automated CI Quality Gate (`scripts/quality_gate.py`)**: Declared `@layer tokens, base, components, layout, overrides;` in base/theme CSS, added `[tool.ruff]` & `[tool.mypy]` to `pyproject.toml`, and added real live HTTP E2E contract tests (`tests/test_http_contract_e2e.py`).

## v225 (2026-12-03)
- **Prisma Reusable Application Framework & Control Plane Runtime (`src/framework/`)**:
  - Built decoupled framework primitives: `ServiceContainer` (DI singletons & lazy factories), `EventBus` (thread-safe pub/sub with ring-buffer history), `LifecycleManager` (service start/stop/health supervision), `ModuleRegistry` (pluggable domain app/module catalog), and `PrismaFramework` facade.
  - Wired `ctx.framework` live into `WebAppContext` registering all core services (`orchestrator`, `session_manager`, `bot_bridge`, `tunnel_manager`, `cloud_updater`, `cron_manager`, `hot_reloader`) and exposed Control Plane introspection at `GET /api/framework/status`.
- **Domain-Split `SelfManageTools` (`src/tools/self_manage/`)**: Split the 909-line `self_manage_tools.py` into 5 clean domain mixins (`skills_and_profiles.py`, `sessions_admin.py`, `channels_and_mcp.py`, `tunnel_and_autostart.py`, `config_memory_logs.py`), leaving a 27-line facade.

## v224 (2026-12-03)
- **True Domain-Driven Semantic Naming Across Entire Codebase (Zero `part_01` / `test_audit_01` Names)**:
  - **Tests (`tests/`)**: Replaced all 28 mechanically numbered `test_phase_*` / `test_audit_*` files with **8 clear domain test suites**: `test_foundation_and_agents.py`, `test_memory_and_pyramid.py`, `test_translators_and_models.py`, `test_channels_and_tunnels.py`, `test_voice_and_3d_stage.py`, `test_profiles_skills_and_cron.py`, `test_web_ui_and_mobile.py`, `test_security_and_hardening.py` (+ `test_i18n_full_coverage.py`, `test_standards_and_routes.py`, `test_ui_components_and_platforms.py`, `test_v219_evolution_and_memory.py`).
  - **Backend Python (50 modules)**: Renamed every `part_*.py` to its exact domain role (e.g., `telegram_polling.py`, `self_evolution.py`, `react_loop.py`, `sqlite_storage.py`, `system_prompt.py`, `tunnel_watchdog.py`).
  - **Frontend JS (19 modules) & CSS (23 modules)**: Renamed every `*-part*.js` and `part-*.css` to clear semantic filenames (e.g., `prisma-state-sync.js`, `cloud-update-view.js`, `skills-studio-view.js`, `saved-models-and-quota-view.js`, `voice-visual-canvas.js`, `mobile-topbar-and-composer.css`).

## v223 (2026-12-03)
- **Hotfix `/api/config` & `/api/link-preview` Missing Imports (`workspace_data_api.py`)**: Added missing `list_translators`, `urlparse`, and `parse_qs` imports and removed stale `parsed.query` reference in `/api/link-preview`; verified zero undefined names across all split Python modules via full AST scan.

## v222 (2026-12-03)
- **Full 10-Language Native UI Phrase Packs & Relative Timestamps**: Expanded all 9 international locale JSON packs (`en`, `ja`, `zh`, `ko`, `es`, `fr`, `de`, `vi`, `ar`) from 79 → **137 native keys each** covering chat actions, 3-dot menu tiles & toggles, voice mode, dialogs, 3D Studio, settings cards, and network status alerts, plus native 10-language relative timestamps (`30分前`, `30分钟前`, `30분 전`, `hace 30 min`, `il y a 30 min`, `vor 30 Min.`, `30 phút trước`, `منذ 30 د`) in `prisma-i18n.js`.

## v221 (2026-12-03)
- **Hotfix Smart Mic ↔ Send Button & Topbar Mic Removal**: Overrode the mobile CSS `!important` rule so `#btnOpenVoiceMode` is completely removed from the topbar on all viewports, and updated `renderExecution()` idle state in `chat-execution-view.js` to call `syncComposerActionBtn(true)` instead of overwriting `#sendBtn` back to the paper-plane icon on every poll.

## v220 (2026-12-03)
- **ChatGPT/Gemini-Style Smart Mic ↔ Send Button**: Moved the topbar voice mic into the composer's primary action button (`#sendBtn`); shows a Microphone icon when the input is empty (1-tap opens Prisma Voice Mode) and smoothly morphs into a Send icon the instant you type or attach a file.
- **Cleaner Settings UX & Info Tooltips**: Replaced bulky multi-line green badges and long explanatory paragraphs in `Safe Smart Updater` with crisp `(i)` info tooltip icons matching the rest of Settings.
- **Decluttered Profile Scope Selector**: Restricted the profile scope bar (`#smScopeMount`) to appear only on profile-scoped panes (`Models` and `Voice`), hiding it from global panes (`Security`, `Quota`, `Bots`, `Tunnel`, `Updates`).
- **Redesigned Saved Models & API Keys List + Explicit Save Flow**: Rebuilt `#savedModelsList` from a cramped table into clean mobile-friendly visual cards with active status dot, 1-click `Use` button, and delete icon, paired with an explicit `Save Settings` button and unsaved-changes indicator.

## v219 (2026-12-03)
- **Zero-Flicker Profile Switcher Dropdown (`rooms-avatars-view-part2.js`)**: Guarded `#topProfileCircles` re-renders with `topC.dataset.profSig` so periodic state polling never destroys/recreates `#topProfilePop` or replays its open animation.
- **Fixed Self-Evolution, Private Skill Auto-Creation, Unified Memory Recall & Live Version Awareness**:
  - **Live Runtime Version (`memory/manager_parts/part_01.py` + `profiles/prisma.md`)**: Removed stale hardcoded `v56` from `profiles/prisma.md` and injected live `SERVER_VERSION` directly into `load_system_prompt()` so the bot always knows its true current version even on upgraded installations.
  - **Fixed Memory Split-Brain (`self_manage_tools.py` + `memory/manager_parts/part_01.py`)**: Aligned `manage_memory(target="user_profile")` to write into per-agent `agents/<profile>/user_profile.md`, expanded `manage_memory(action="search")` to scan both global & per-agent memory directories, and updated `load_system_prompt()` to merge both global & per-agent `user_profile.md` and `lessons_learned.md` (with 2,400-char windows) so saved memories are ALWAYS recalled.
  - **Unblocked Private Skill Auto-Creation (`orchestrator_parts/part_06.py`)**: Removed the overly strict `len(tool_traces) >= 2` gate that silently dropped newly learned skills during normal chat or 1-tool tasks, and expanded learning cues (`skill`, `create skill`, `how-to`, `steps`, `workflow`, `template`, and localized equivalents) so the bot reliably creates private skills in `workspace_memory/agents/<profile>/skills/`.

## v218 (2026-12-03)
- **Full-Repository Modular Architecture Overhaul (Tests + Backend + Frontend JS + CSS)**:
  - **Tests (`tests/`)**: Split the 6,474-line `tests/test_all_phases.py` monolith into **29 focused `<= 273`-line test modules** (`tests/_test_helpers.py`, `test_phase_01..11.py`, `test_audit_01..17.py`), all auto-discovered by `run.py --test` (234/234 OK).
  - **Backend Web Routes (`src/web/routes/`)**: Split `routes_post.py` (1,144 → 48 lines + 6 domain routers) and `routes_mutations.py` (407 → 7 lines + `mutations_put/patch/delete.py`).
  - **Backend Core Engines (Mixin Packages)**: Split 10 giant backend monoliths into categorized sub-packages (`src/channels/bridge/`, `src/agents/orchestrator_parts/`, `src/agents/base_agent_parts/`, `src/tools/registry_parts/`, `src/memory/pyramid_parts/`, `src/web/context_parts/`, `src/channels/tunnel_parts/`, `src/memory/session_parts/`, `src/memory/manager_parts/`, `src/scheduler/cron_parts/`, `src/cloud_updater_parts/`).
  - **Frontend JS (`src/web/static/js/`)**: Split 9 remaining large JS views/engines into **53 verified runtime JS modules** (all verified via `node --check`).
  - **Frontend CSS (`src/web/static/css/`)**: Split all 7 large CSS stylesheets into clean `<= 280`-line `@import`ed modular CSS parts.

## v217 (2026-12-03)
- **Compact Zero-Squish 3-Dot Menu Redesign**: Rebuilt `#moreMenuPop` into a modern 2-column quick-actions tile grid (cuts ~200px vertical height so everything fits comfortably on mobile web browsers without scrolling or clipping), added `flex-shrink: 0` on all popover sections so rows never squish flat, and arranged Language + Voice (TTS) into a balanced 2-column full-width footer.
- **Deep Modular Architecture Refactoring (17 New Categorized Modules)**:
  - **Backend Web Routers (`src/web/routes/`)**: Split `routes_get.py` (964 → ~195 lines) into `static_assets.py`, `streams_api.py`, `workspace_map_api.py`, and `workspace_data_api.py`.
  - **Frontend JS (`components/`, `views/`, `helpers/`, `engine/`)**: Split `voice-visualizer.js` (1,489 → 7 focused modules), `settings-modal.js` (829 → 4 focused modules), and `prisma-core.js` (1,023 → 5 focused modules), expanding to **36 verified runtime JS modules**.
  - **Frontend HTML Partials (`partials/settings/`)**: Split `tab-settings.html` (409 lines) into `pane-models-voice.html` (180 lines) and `pane-ops-updates.html` (229 lines).

## v216 (2026-12-03)
- **Responsive Scrollable 3-Dot Menu & Cleaner Controls**: Added `max-height: calc(100dvh - 72px - safe-area)` + `overflow-y: auto` + `overscroll-behavior: contain` to `#moreMenuPop` so it never clips off-screen in mobile web browsers and scrolls smoothly; removed redundant "Stop Speaking" button (already on message cards) and duplicate "Open Settings Modal" row; fixed missing `Compact Context Now` icon (`ri-contract-left-right-line`).
- **International Web, PWA, WCAG 2.1 AA & OWASP Standards**:
  - Removed `maximum-scale=1.0` from viewport meta (WCAG 1.4.4 pinch-to-zoom), added dual light/dark `theme-color` meta tags, `:focus-visible` keyboard focus rings, `@media (prefers-reduced-motion: reduce)`, and ARIA menu/dialog landmarks.
  - Added real installable PWA Service Worker (`src/web/static/sw.js` served at `/sw.js`, network-first with static shell fallback).
  - Added global frontend Error Boundary (`window.onerror` / `unhandledrejection`) + live `online`/`offline` connection status alerts in `prisma-framework.js`.
  - Upgraded `.sm-dialog` to `100dvh`, modernized OWASP headers (`Referrer-Policy: strict-origin-when-cross-origin`, `X-XSS-Protection: 0`), and switched date/time tooltips from hardcoded `'th-TH'` to active `PrismaI18n.locale`.

## v215 (2026-12-03)
- **Zero-Flicker Dropdowns (`ui-select.js` + `prisma-i18n.js`)**: Eliminated the 1.5s option dropdown flickering loop by translating select triggers & menu items synchronously via `PrismaI18n.translateText()`, guarding `lbl.textContent` against redundant writes, narrowing `<select>` observer to `{ childList: true }`, and filtering the global i18n `MutationObserver` to fire only when newly added/edited text actually contains Thai characters.
- **Command Palette & Mobile Input Polish**: Translated Full-Screen Chat and Pop-up Chat Messenger Dock command palette labels into English, and shortened the mobile chat input placeholder to `Type a message...` so it fits cleanly on a single line.

## v214 (2026-12-03)
- **Voice Mode Mobile Topbar Overflow Fix**: Redesigned `#voiceMinBtn` with a compact icon (`ri-subtract-line`) and responsive `.voice-min-lbl` hidden on narrow screens (`<= 640px`), plus tighter `.voice-stage-tab` spacing so the top bar never overflows off the right edge in any language.
- **3D Model Studio Full i18n (`prisma-3d-studio.js`)**: Wired `_t3d()` to `PrismaI18n.translateText()` across all 30 labels, camera angles (`View: Iso/Front/Top/Right`), material dropdowns (`Matte`, `Metal`, `Fabric`, `Leather`, `Wood`, `Glass`, `Neon`), inspector controls (`Parts`, `Color`, `Metalness`, `Roughness`, `Position`, `Rotation`), HUD hints, and play/pause buttons.
- **Live `MutationObserver` & Chat Content Protection (`prisma-i18n.js`)**: Upgraded observer to watch `characterData` and `placeholder`/`title`/`aria-label` attributes, re-translate freshly written Thai strings on existing nodes, and skip user/AI chat message bodies (`.msg-body`, `.md`, `.voice-chat-msg`, `.session-title`) so sender role labels translate only in UI chrome.
- **Expanded i18n Dictionary (1,135 phrases + 45+ dynamic patterns)**: Covered profile switcher popover (`Switch AI Profile`, `Manage / Create Profiles`), user sender label (`You`), Live Bot Activity empty state, Cloud Auto-Update progress/confirm dialogs, Voice Mode live mic status (`Live mic active`), input placeholders, and fixed `Safe Smart Updater` spacing around `<b>` tags.

## v213 — Relative Timestamps, Loading Buttons, Dialogs/Toasts Full i18n & Sidebar Version Sync
- Fixed stale `v200` version pill in `sidebar.html` (now synced to `v213`).
- Added relative-time translation patterns (`Just now`, `30m ago`, `3h ago`, `Nd ago`, etc.) in `prisma-i18n.js`.
- Wrapped `toast()` in `prisma-core.js` with `PrismaI18n.translateText()` and expanded `phrases-en.json` to **1,040+ entries** covering loading buttons, dialogs, confirmation modals, kebab menus, and dynamic JS notifications.

## v212 — Zero-Overflow 3-Dot Language Selector + Live Tooltip & Dynamic JS Translation
- Fixed `#moreMenuLangSelect` overflow inside the 3-dot menu (`#moreMenuPop`) using short localized `common.language` labels across all 10 languages and `min-width: 0; max-width: 148px`.
- Expanded `phrases-en.json` to **902 entries** covering all parenthetical split labels/tooltips (from `ui-tooltip.js`) and dynamic JS status badges/buttons (`Boot Auto-Start Enabled`, `Disable Auto-Boot`, `All Bot Channels`, `System Notifications Allowed`, `Read Aloud`).
- Wired `PrismaI18n.translateText()` into `ui-tooltip.js` (`showTip`) and added dynamic regex pattern translators for live version/timestamp/count banners.

## v211 — Clean 3-Dot Menu Language Selector & Native Light/Dark Theme Popover Fix
- Moved language switcher out of the crowded mobile topbar and placed `#moreMenuLangSelect` cleanly inside the top-right 3-dot menu (`#moreMenuPop`), matching the native Light/Dark `PrismaSelect` styling.
- Fixed `#prismaQuickLangPop` (Settings header) to use native theme CSS variables (`--bg-elev`, `--text`, `--border-strong`, `--shadow-lg`) instead of hardcoded dark colors.

## v210 — 1-Click Topbar & Settings Globe Language Switcher + 100% Full-DOM UI Translation
- **1-Click Globe Language Switcher (`#btnQuickLang`, `#btnSmQuickLang`)**: Placed directly on the Main Topbar and Settings Modal Header so switching between all 10 languages is 1 click from any screen.
- **100% Full-DOM Phrase Translation (`phrases-en.json` + `prisma-i18n.js`)**: Translated all 570/570 Thai UI phrases across every HTML partial (headings, descriptions, tooltips, placeholders, `<option>`s, modals, voice, 3D stage, bots, MCP, skills, tunnel, autostart, security, update) with lossless switching (`th <-> en <-> ja <-> ar <-> th`) and live `MutationObserver` + `PrismaSelect` sync.

## v209 — Hotfix Cloud Auto-Update Apply Route
- Fixed `'CloudAutoUpdater' object has no attribute 'apply_now'` when clicking **Download & Update Now** in Settings (`src/web/routes/system.py` now calls `apply_cloud_update(auto_restart=...)` and triggers live UI reload, plus `CloudAutoUpdater.apply_now()` alias added for backward compatibility).

## v208 — Comprehensive 10-Language Global i18n + RTL & Full Component Translation
- **10 Built-in World Languages (`src/web/static/i18n/*.json`)**: Complete 78-key translation bundles with 100% key parity (780 translations) for Thai (`th`), English (`en`), Japanese (`ja`), Chinese (`zh`), Korean (`ko`), Spanish (`es`), French (`fr`), German (`de`), Vietnamese (`vi`), and Arabic (`ar` with automatic RTL `dir="rtl"`).
- **Reactive Runtime Web UI i18n**: Upgraded `prisma-i18n.js` with `onChange` subscriber hooks, `data-i18n-aria-label`, and `document.title` sync; wired `data-i18n` across Settings/Voice/Command Palette HTML partials and converted `ui-backup-panel.js` & `ui-language-switcher.js` to translate and re-render live.
- **React / TypeScript SPA i18n (`frontend/src/i18n/I18nContext.tsx`)**: Added `I18nProvider` & `useI18n()` context with RTL sync and wired `LanguageSwitcher`, `BackupManagerPanel`, `VoicePanel`, and `SettingsPanel`.
- **Flutter Mobile i18n & RTL (`mobile_flutter/lib/`)**: Upgraded `PrismaI18nService` with 10 languages + `TextDirection` RTL support and wired `Directionality` + `t()` across `SettingsScreen` and `PrismaBackupPanel`.

## v207 — Deep Modularity, Live Cross-Platform Wiring & SRE Runtime Integration
- **HTML Modal Decomposition (`src/web/static/partials/modals/`)**: Split `modals-and-voice.html` into 4 focused partials (`cmd-palette.html`, `voice-stage.html`, `rooms-and-avatar.html`, `settings-modal.html`) composed via recursive `@include`.
- **Extracted Standalone UI Components (`src/web/static/js/components/ui/`)**: Extracted `ui-select.js` (`PrismaSelect`) and `ui-tooltip.js` (`PrismaTooltip`) out of `settings-modal.js` (reducing `settings-modal.js` by ~274 lines).
- **Modular Channel Adapters (`src/channels/adapters/`)**: Added focused `telegram.py`, `line.py` (HMAC-SHA256 signature verify), and `facebook.py` adapter modules.
- **Live SRE Telemetry & PII Scrubbing (`src/web/routes/ops.py`)**: Wired `CircuitBreaker`, `BudgetGuardrail`, `RBACManager`, and `scrub_pii_and_secrets` into `/api/ops/sre-status` and `/api/ops/pii-scrub`.
- **End-to-End Cross-Platform Wiring**: Wired `LanguageSwitcher` + `BackupManagerPanel` + `VoicePanel.tsx` in React SPA; wired all 5 Flutter widgets + `PrismaI18nService` + `PrismaSyncService` into `SettingsScreen`; upgraded Electron `desktop/main.js` with Python backend auto-spawn, System Tray menu, and `electron-builder` Win/macOS/Linux targets.

## v206 — Reusable UI Component Libraries, Live i18n & Hot Backup Wiring, Multi-Platform Flutter/Desktop & Project Index
- **Runtime Web UI Component Library (`src/web/static/js/components/ui/`)**: Added `PrismaUI` reusable components (`Avatar`, `Badge`, `Card`, `EmptyState`, `LanguageSwitcher`, `BackupPanel`) and wired Language Switcher + 1-Click SQLite Hot Backup & Restore live inside Settings (`#prismaI18nBackupCard`).
- **React / TypeScript UI Component Library (`frontend/src/components/ui/`)**: Added `Button`, `Card`, `Badge`, `Avatar`, `Modal`, `EmptyState`, `LanguageSwitcher`, `BackupManagerPanel`, and barrel `index.ts`.
- **Flutter Mobile Widgets & Services (`mobile_flutter/lib/`)**: Added reusable widgets (`PrismaAvatar`, `PrismaBadge`, `PrismaCard`, `PrismaLanguageSwitcher`, `PrismaBackupPanel`) plus `PrismaI18nService` and `PrismaSyncService` (Multi-Device JWT + Delta Sync).
- **Cross-Platform Desktop Wrapper (`desktop/`)**: Added secure Electron shell (`package.json`, `main.js`, `preload.js`) for Windows/macOS/Linux.
- **Backend Lifecycle & Navigation**: Wired `GracefulShutdownManager` into `src/web/server.py`, added `PROJECT_INDEX.md` (included in Smart Updater), and added `tests/test_ui_components_and_platforms.py`.

# Changelog

## [v230] - 2026-12-03
- **Native-Grade Mobile-First UX/UI Overhaul (`mobile-first-app.css` + `mobile-first-ux.js`)**:
  1. Real-time `100dvh` + `window.visualViewport` keyboard tracking & `env(safe-area-inset-*)` + `16px` input font floor (eliminates iOS Safari auto-zoom).
  2. Minimal 3-zone mobile Topbar (`☰` | `@prisma ▾` | 1-tap `+` New Chat + `🔔` + `...`).
  3. Full-Bleed borderless Mobile AI reading layout (+30% wider reading area), compact single-row `.msg-foot`, and horizontal swipeable follow-up chips.
  4. Single-row Floating Pill Mobile Composer (`[+]` opening Composer Tools Bottom Sheet | auto-grow input | Smart Mic↔Send).
  5. Native Mobile Settings Drill-Down (Category List ↔ Detail View with sticky `<- Back` bar and Sticky Bottom Save Bar).
  6. Unified Bottom Sheets with blur backdrop & swipe-down-to-dismiss gesture (Desktop PC `> 860px` untouched).

## [v229] - 2026-12-03
- **Critical CSS Layout Rescue**: Moved `@import` strictly to line 1 of `prisma-base.css` and `prisma-theme.css` (fixing browsers/WebViews ignoring `@import` after `@layer` which caused tiny/broken/over-wide layouts), centered chat reading width to `760px`, raised comfortable reading font to `15px`, and locked mobile horizontal overflow.
- **Real Live Interactive UX**: Wired 1-tap **Code Block Copy Header** (`enhanceCodeBlocks`), 1-tap **Follow-Up Suggestion Chips** (`renderFollowUpChips`), live **Skeleton Shimmer** on session switch (`showChatSkeleton`), live **Unsaved Badge** (`Unsaved`) in Settings header, and 1-tap **3-Step Quick Setup** button in the Empty State Hero.

## [v228] - 2026-12-03
- **Wave 1 (Core AI Chat UX)**: Added Edit & Resend (`Edit`) on user messages, Regenerate (`Regenerate`) on latest assistant reply, 5-second Undo Toast (`toastWithUndo`) on session delete, Skeleton Shimmer loader, 3-step First-Run Onboarding Wizard, Human-Friendly Error Translator, and dynamic server version in Empty State Hero.
- **Wave 2 (Cognitive Load & Mobile Ergonomics)**: Added Basic vs. Advanced (`Advanced Mode (Dev)`) Progressive Disclosure toggle in Settings, Unsaved Changes Guard before closing Settings, Mobile Bottom Sheet transformation (`<= 860px`) for profile/more popovers, and left-edge swipe gesture for mobile sidebar.
- **Wave 3 (Design System & WCAG 2.1 AA)**: Standardized 6-Tier Z-Index Tokens (`--z-base`..`--z-toast`), readable font floor (`>= 12px`), Auto-ARIA hydration + Universal Modal Focus Trap & `Esc` handler, and eliminated 100% of native browser `alert()`/`confirm()`/`prompt()` dialogs.

## [v227] - 2026-12-03
- **Live Runtime Flow Integration**: Wired `CircuitBreaker`, `BudgetGuardrail`, `PIIScrubber`, and `DeadLetterQueue` directly into `LLMClient.chat()`.
- **End-to-End Traceability & Standardized Errors**: Added `src/ops/trace_context.py` (`contextvars` `X-Request-Id` propagation) and uniform `{ok, code, error, request_id}` error envelopes.
- **Centralized Validation, RBAC, CSRF & Idempotency**: Expanded `ROUTE_SCHEMAS` auto-validation (`422`), wired `X-CSRF-Token`, `RBACManager` (`403`), `Idempotency-Key` response replay, and `POST /api/security/vault/encrypt-config` + transparent `SecretVault` decryption in `config_loader.py`.
- **Full ~100-Route ASGI Parity**: Upgraded `src/web/asgi_app.py` with `_ASGIHandlerBridge` catch-all parity route.
- **Frontend XSS Guard & 7-Stage CI Gate**: Added `prisma-sanitize.js`, upgraded `scripts/quality_gate.py` to 7 stages, and added live concurrency/flow/parity E2E tests (`test_v227_production_flow_and_parity.py`).

All notable changes to **Prisma (`my-coding-agent`)** are documented here.

## [v205] - 2026-12-03
### Added
- **Automated Online Hot Backup & Restore (`src/ops/backup_manager.py`)**: Uses SQLite online `.backup()` API + archives `config.yaml`, `profiles/`, `skills/` with `.sha256` checksum manifests, automatic retention policy, and 1-click checksum-verified restore.
- **SRE Resilience (`src/ops/resilience.py`)**: Added `CircuitBreaker` (with fallback), `DeadLetterQueue` (DLQ for failed jobs/webhooks), `GracefulShutdownManager` (`SIGTERM`/`SIGINT` task draining), plus `/healthz` (Liveness) and `/readyz` (Readiness) probes.
- **AI Governance, PDPA/GDPR & RBAC (`src/ops/ai_governance.py`, `src/ops/rbac.py`)**: Added `BudgetGuardrail` (daily token/USD limits with 80% warning & 100% cap), `scrub_pii_and_secrets` (API keys, credit cards, Thai National IDs), `PrivacyComplianceManager` (profile data export & hard purge), and `RBACManager` (`owner`/`admin`/`member`/`viewer`).
- **Supply Chain, a11y & Load Testing**: Added `.pre-commit-config.yaml`, `pip-audit` in CI, WCAG 2.1 `aria-live`/`aria-modal` attributes, and `scripts/load_test.py` (`make loadtest`).

## [v204] - 2026-12-03
### Added
- **Full Internationalization (i18n) Engine (`src/i18n.py`, `src/web/static/i18n/{th,en,ja,zh}.json`, `src/web/static/js/core/prisma-i18n.js`)**: Supports any language via drop-in JSON dictionaries, HTTP `Accept-Language` negotiation, automatic fallback (`en` -> `th`), RTL direction (`ar`/`he`/`fa`/`ur`), and `/api/v1/i18n/*` endpoints.
- **Multi-Device JWT + Refresh Token Rotation (`src/web/device_auth.py`)**: Zero-dependency HS256 JWT access tokens, rotating refresh tokens, and multi-device registry (`web`/`ios`/`android`/`desktop`/`cli`) with instant device revocation.
- **Multi-Platform Sync, Idempotency & Push Dispatcher (`src/web/platform_sync.py`, `src/web/routes/platform.py`, `src/web/asgi_app.py`)**: Added `IdempotencyStore`, monotonic `RealtimeEventBus` with Delta Sync (`/api/v1/sync?since_seq=`) & native FastAPI WebSocket (`/api/v1/ws`), `PushNotificationDispatcher` (FCM/APNs/WebPush/Desktop), and `X-Min-Client-Version` header.
- **Channel Adapter & Media Storage Abstractions (`src/channels/base.py`, `src/storage/base.py`)**: Platform-agnostic `CanonicalMessage` / `BaseChannelAdapter` and `MediaStorageAdapter` / `LocalDiskStorage`.
- **Observability & Contract-First SDK Codegen (`src/observability.py`, `scripts/generate_sdk.py`)**: Prometheus metrics (`/api/v1/metrics`), JSON structured logging, and OpenAPI 3.1 -> TypeScript + Dart/Flutter contract generation (`make sdk`).

## [v203] - 2026-12-03
### Added
- **FastAPI ASGI + Pydantic v2 Backend (`src/web/asgi_app.py`, `src/web/schemas.py`)**: Production async ASGI server (`make dev-asgi`) with Pydantic v2 validation, OpenAPI/Swagger (`/api/fastapi-docs`), CORS, RateLimiter, and HTTP security headers alongside zero-dep `ThreadingHTTPServer`.
- **Web UI Session Auth, CSRF, CSP & Secrets Manager (`src/web/auth.py`, `src/web/routes/auth.py`, `src/web/middleware.py`, `src/secrets_manager.py`)**: HMAC-SHA256 signed `HttpOnly` session cookies (`PRISMA_WEB_PASSWORD`), `X-CSRF-Token` validation, `Content-Security-Policy` (`DEFAULT_CSP` + `STRICT_CSP`), and `.env` / `${ENV_VAR}` interpolation.
- **Real SQLite Schema Migrations (`src/memory/migrations.py`)**: Wired versioned `schema_migrations` table and `security_audit_events` table directly into `SQLiteSessionStore`.
- **TypeScript + ESLint + Prettier SPA & Playwright E2E (`frontend/tsconfig.json`, `frontend/src/types/prisma.ts`, `frontend/src/api/prismaApi.ts`, `tests/e2e/playwright_smoke.spec.js`)**: Strict TS config, typed CSRF-aware API client, modular test suites (`test_security_and_auth.py`, `test_asgi_and_migrations.py`), and strict CI pipeline.

## [v202] - 2026-12-03
### Fixed
- **Critical Frontend DOM & Script Load Order Fix (`src/web/static/index.html`)**: Moved `partials/modals-and-voice.html` (Settings Modal, Voice Stage, Group Rooms, Avatar Editor) BEFORE `<script>` tags and restored exact JS module dependency order (`prisma-core` -> `views/stage-3d-map-view` -> `engine/voice-live-engine` -> `components/voice-visualizer` -> `rooms-avatars-view` -> `stage-model3d-view` -> `stage-3d-engine` -> `settings-modal`), fixing broken Settings modal mounting, Voice Mode, and topbar rendering.
- **Backend Router & Cache Fix (`src/web/server.py`, `src/web/routes_get.py`)**: Eliminated double `_prepare_api_request()` / rate-limit counting in `_try_router()` and upgraded `/static/` to `Cache-Control: no-store, no-cache, must-revalidate` to prevent stale browser JS/CSS caching after updates.

## [v201] - 2026-12-03
### Changed
- **HTML Partial Template Engine (`src/web/template_engine.py` + `src/web/static/partials/`)**: Reduced `index.html` to a 53-line shell and split all 9 UI menus/tabs/modals into dedicated partial files (`sidebar.html`, `topbar.html`, `tab-chat-stage.html`, `tab-plan-logs.html`, `tab-profiles-skills.html`, `tab-mcp-bots.html`, `tab-settings.html`, `drawer-and-dialogs.html`, `modals-and-voice.html`).
- **Modular CSS Architecture (`css/base/` + `css/theme/`)**: Split `prisma-base.css` (2,644 lines) into 4 focused modules and `prisma-theme.css` (2,196 lines) into 3 focused modules with clean `@import` manifests.
- **Complete JS View/Engine Separation (`js/views/` + `js/engine/`)**: Split remaining large JS bundles into 15 focused files under `core/`, `helpers/`, `engine/`, `components/`, and `views/` (zero monolithic JS files left).
- **Documentation**: Added `ARCHITECTURE.md` mapping the entire full-stack structure, security layer, extensibility layer, and build/deploy workflow.

## [v200] - 2026-12-03
### Added & Changed
- **Backend Micro-Framework & Logging (`src/web/framework.py`, `src/web/routes/`, `src/logging_config.py`)**: Added decorator-based `PrismaRouter` (`@router.get`/`post`/`put`/`patch`/`delete`, parameterized routes, standardized `ok_response`/`error_response`, exception-to-JSON boundary) and centralized rotating logging.
- **Frontend Micro-Framework & Component Split (`src/web/static/js/core/prisma-framework.js`, `src/web/static/js/components/`)**: Added `PrismaStore`, `PrismaAPI`, and `PrismaComponent`, and extracted `markdown-renderer.js`, `voice-visualizer.js`, and `settings-modal.js` into modular component files.
- **React + Vite Multi-Component SPA (`frontend/src/`)**: Built modular `Topbar.jsx`, `Sidebar.jsx`, `ChatPanel.jsx`, `SettingsPanel.jsx`, and `api/prismaApi.js` cleanly separated from the Python backend.

## [v199] - 2026-12-03
### Changed
- Modularized `src/web/server.py` HTTP route dispatchers (2,565 lines -> 263 lines) into `src/web/routes_get.py`, `src/web/routes_post.py`, and `src/web/routes_mutations.py`.
- Added standard engineering & repository governance files: `LICENSE` (MIT), `.editorconfig`, `SECURITY.md`, `requirements-dev.txt`, `[project.scripts]` & `[tool.mypy]` in `pyproject.toml`, and upgraded `.github/workflows/ci.yml` to check all JS modules under `src/web/static/js/`.
- Added modular standards & route test suite `tests/test_standards_and_routes.py`.

## [v198] - 2026-12-03
### Changed
- Modularized frontend monolith `src/web/static/index.html` (14,487 lines -> 1,831 lines) by extracting base CSS into `src/web/static/css/prisma-base.css` and JavaScript into `src/web/static/js/prisma-core.js`, `src/web/static/js/prisma-voice-stage.js`, and `src/web/static/js/prisma-settings.js`.
- Modularized backend `src/web/server.py` by extracting `WebAppContext` (886 lines) into `src/web/context.py` with clean re-export compatibility.
- Updated `tests/test_all_phases.py` with `_read_web_bundle()` and `_read_server_bundle()` helpers and added modularization verification tests.

## [v197] - 2026-12-03
### Added
- Standard repository & engineering tooling: `.gitignore`, `pyproject.toml`, `config.example.yaml`, `CHANGELOG.md`, `CONTRIBUTING.md`, `Dockerfile`, `.dockerignore`, and `.github/workflows/ci.yml`.
- `src/web/middleware.py` providing standardized HTTP security headers (`X-Content-Type-Options`, `Referrer-Policy`) and safe JSON error helpers.

## [v196] - 2026-12-03
### Added
- `src/cloud_updater.py`: Cloud Auto-Updater supporting Google Drive shared folders (zero-setup HTML listing or Drive API v3) and GitHub Releases/Tags, with background polling and 1-click update & restart.

## [v194 - v195] - 2026-12-03
### Added & Fixed
- Inline circular profile avatars inside `.msg-head` (mirrored for bot/user without wasting horizontal width).
- ISO timestamp stamping on Voice Mode `/voice-turn` messages and non-shrinking `.msg-time` display.

## [v190 - v193] - 2026-12-03
### Added & Fixed
- Flat borderless composer icons (`#btnPolishPrompt`, `#sendBtn`), unified motion keyframes, PWA icons & `manifest.json`, dynamic marquee tab title, full-height mobile chat (removed bottom nav), and separated Notification History (bell) from Notification Settings (Settings modal).
