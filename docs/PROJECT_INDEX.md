# Prisma (`prisma-my-coding-agent-opensource`) — Project & Component Index (`v1.0.0-alpha`)

Complete file and component map for **Prisma `v1.0.0-alpha`**, organized across **Backend Core (216 Python modules)**, **Centralized Prompts (`prompts/*.md`)**, **Voice & 3D Engines**, **Runtime Web UI (17 Partials / 35 CSS / 56 JS / 10 Locales × 148 Keys)**, **React 19 + TS SPA**, **Flutter Mobile**, **Electron Desktop**, **Deployment/Requirements**, and **Build/CI Scripts**.

---

## 1. Backend Core & Agents (`src/` — 211 Python Modules)

| Category | Files / Directories | Responsibilities |
|---|---|---|
| Entrypoints, CLI & Bootstrap | `run.py`, `src/main.py`, `src/tui.py`, `tunnel_hub.py`, `scripts/bootstrap.py` | CLI launcher (`--web`, `--tui`, `--api-only`, `--setup`, `--update`, `--test`), 1-click `.venv`/WebRTC bootstrap & Preflight Doctor, Textual TUI, Standalone Tunnel Hub (`:8000`) |
| Agents, Profiles & Flows | `src/agents/{base_agent,orchestrator,execution_controller,agent_bus,voice_session_credentials}.py`, `base_agent_parts/`, `orchestrator_parts/` (`profile_presets.py`, `profile_lifecycle.py`, etc.) | 3 Unlimited Flows, Safe-Process Message Coalescing, Equal First-Class Profiles, Per-Profile Default Workspace + Thread-Local Isolation, Selective Profile Clone, Safe Rename/Delete, Todo DAG, Self-Evolution |
| WebRTC Voice & Jobs | `src/web/webrtc_voice_bridge.py`, `src/web/voice_jobs.py`, `src/memory/voice_transcriber.py` | Python `aiortc` WebRTC AEC3 Bridge (128kbps 48kHz Stereo Opus + Catmull-Rom + `tanh`), Parallel Voice Jobs, Shadow Voice ASR |
| Memory & SQLite WAL | `src/memory/{memory_manager,memory_pyramid,sqlite_store,background_compactor,compressor,knowledge_graph,room_manager,session_manager,virtual_ram,bm25}.py`, `manager_parts/` (`system_prompt.py`, etc.), `pyramid_parts/`, `session_parts/` | 5-Tier Pyramid (`L0–L4`), SQLite WAL + RAM Hot Cache, Single-Flight Compaction, 48k System Prompt Cap, 512-Token Base64 Accounting, Group Rooms, Cross-Session RAG |
| Tools & MCP Bridge | `src/tools/` (63 Chat Tools: `registry.py`, `fs_tools`, `search_tools`, `shell_tools`, `web_tools`, `memory_tools`, `skill_tools`, `stage_tools`, `todo_tools`, `checkpoint_tools`, `delegate_tool`, `self_manage/`), `src/mcp/mcp_client.py` | Complete 63-tool suite (`search_images`, `get_weather`, `edit_3d_scene`, `manage_tunnel`, `manage_autostart`, etc.) + External MCP Client |
| LLM Translators & Key Vault | `src/translators/` (17 files: 14 Universal Translators + `model_catalog.py`), `src/core/key_router.py`, `src/llm_client.py` | Protocol translation for OpenAI Chat/Responses, Gemini, Anthropic, DeepSeek, Ollama, Azure, Cohere, Mistral, Qwen, Grok, Kimi, GLM, Legacy + Multi-Key Vault & Cooldown Rotation |
| Channels & Tunnel | `src/channels/{bot_bridge,tunnel_manager,base}.py`, `bridge/` (11 modules), `adapters/{telegram,line,facebook}.py`, `tunnel_parts/` | Multi-Profile Telegram (Polling/Webhook + Approval Routing), LINE, Facebook, Cloudflare Named/Quick Tunnels, `Prisma-TunnelWatchdog` |
| Web Server & API v1 | `src/web/{server,asgi_app,context,core_api,openapi_spec,framework,template_engine,platform_sync,schemas}.py`, `context_parts/`, `routes/` (18 domain route files, 108+ endpoints) | Lean HTTP/ASGI Server, Core API v1, OpenAPI 3.1 (`/api/v1/docs`), Unified SSE, Delta Sync (`/api/sync`), SSRF-Safe `/api/proxy/image` |
| Security & Auth | `src/web/{auth,device_auth,security,middleware}.py`, `src/security/secret_vault.py`, `src/secrets_manager.py` | HMAC Session Cookie + CSRF, Multi-Device HS256 JWT + Refresh Rotation, Sliding-Window RateLimiter, Path Guard, CSP Headers, SecretVault |
| Enterprise SRE / Ops | `src/ops/{backup_manager,resilience,ai_governance,rbac,metrics,trace_context}.py`, `src/observability.py`, `src/logging_config.py` | Online SQLite Hot Backup + SHA-256 + Restore, CircuitBreaker, DLQ, GracefulShutdownManager, PDPA PII Scrubbing, Budget Guardrails, RBAC, Prometheus |
| Skills, Cron, Updater & i18n | `src/skills/skill_manager.py`, `src/scheduler/cron_manager.py`, `src/updater.py`, `src/cloud_updater.py`, `src/autostart_manager.py`, `src/extensibility.py`, `src/i18n.py`, `src/framework/` | 2-Layer Skills + Claude Code Importer, Per-Profile AI Cron, Manifest-Based Safe Smart Updater + Cloud Auto-Updater, Selectable Auto-Start, DI/EventBus/Plugins, 10-Locale i18n |

---

## 2. Runtime Web UI (`src/web/static/`)

| Layer | Files | Responsibilities |
|---|---|---|
| HTML Shell & Partials | `index.html`, `partials/` (17 files: `sidebar`, `topbar`, `tab-*`, `modals/*`, `settings/*`, `drawer-and-dialogs`, `overlays-tail`, `scripts`) | Composed dynamically via `template_engine.py` (`<!-- @include ... -->`) |
| Modular CSS (35 files) | `css/prisma-base.css` (`css/base/*`), `css/prisma-theme.css` (`css/theme/*`), `css/theme/mobile-first-app.css`, `css/theme/ux-standards.css`, `css/theme/v254-ui-polish.css` | Responsive layout, Light/Dark themes, Mobile-First PWA, Floating Composer, Per-Profile Wallpaper, Glassmorphic Present Stage |
| Core & Helpers JS | `js/core/{prisma-framework,prisma-i18n,prisma-sanitize}.js`, `js/helpers/{prisma-helpers,format-and-render,fuzzy-search-polish,tts-and-clipboard}.js`, `js/{prisma-core,prisma-state-sync}.js` | State/Event bus, 10-Locale i18n, XSS Sanitizer, Smart Toast Filter, Spotlight Search & AI Prompt Polish |
| UI Library & Components | `js/components/ui/{ui-avatar,ui-badge,ui-card,ui-language-switcher,ui-backup-panel,ui-select,ui-tooltip}.js`, `js/components/{dialogs-and-menus,markdown-renderer,markdown-inline-mermaid,media-lightbox,memory-pyramid-modal,mobile-first-ux,notification-center,settings-modal,ux-enhancements,voice-visualizer,voice-viz-crystal-wave,voice-viz-orb-beam}.js` | Reusable `PrismaUI`, Markdown/Mermaid Auto-Heal, 6 Prism 3D Voice Visualizers, `PrismaBackNav`, Settings Search, Notification Center |
| Engines (8 files) | `js/engine/{voice-live-engine,voice-pcm-audio,voice-quick-controls,voice-visual-canvas,stage-3d-engine,stage-3d-scene-io,stage-present-artifacts,tunnel-autostart-engine}.js`, `js/prisma-3d-studio.js` | Gemini Live + 128kbps Opus WebRTC + 5-Band Studio EQ, Universal Present Canvas, Three.js 3D Map & SolidWorks CAD Studio, Tunnel/Auto-Start |
| Views (15+ files) | `js/views/{chat-execution-view,chat-approval-and-send,profiles-skills-config-view,saved-models-and-quota-view,skills-studio-view,rooms-avatars-view,group-rooms-view,avatar-editor-view,session-actions-view,stage-3d-map-view,stage-3d-drilldown-view,stage-3d-inspector-view,stage-3d-sync-and-modal-init,stage-board-activity-view,stage-model3d-view,voice-settings-and-topbar-view,cloud-update-view,messenger-dock-view,mobile-nav-and-3d-controls}.js` | Domain-separated UI controllers for every view surface |
| i18n & PWA | `i18n/{th,en,ja,zh,ko,vi,es,fr,de,ar}.json`, `i18n/phrases-en.json`, `/sw.js`, `/manifest.json` | 10 locales × 140 keys + Unified Service Worker (`PRISMA_CLEAR_BADGE`) |

---

## 3. Multi-Platform Clients (`frontend/`, `mobile_flutter/`, `desktop/`)

| Platform | Core Files | Responsibilities |
|---|---|---|
| React 19 + TS SPA | `frontend/src/components/ui/*`, `frontend/src/components/{ChatPanel,SettingsPanel,Sidebar,Topbar}.jsx`, `frontend/src/{types/prisma.ts,api/prismaApi.ts,api/generated_contract.ts,sdk/prisma_sdk.ts}` | Contract-first TypeScript SPA, Reusable UI Library & Generated TS SDK |
| Flutter Mobile | `mobile_flutter/lib/{main.dart,widgets/*,services/{i18n_service,sync_service,generated_contract}.dart,sdk/prisma_sdk.dart,screens/*,models/*}` | Android & iOS client with Multi-Device JWT, Delta Sync & Generated Dart SDK |
| Electron Desktop | `desktop/{package.json,main.js,preload.js}` | Cross-platform Desktop Wrapper (`contextIsolation: true`, `sandbox: true`) |

---

## 4. Docs, Deployment, Requirements & CI Gate (`docs/`, `deploy/`, `requirements/`, `scripts/`, `tests/`)

- `docs/`: Pure-English documentation suite (`MASTER_BLUEPRINT.md`, `ROADMAP_NEXT_GEN_BLUEPRINT.md`, `PHASE1_REMOTE_DESKTOP_PLAN.md`, `PHASE2_3D_CAD_PLAN.md`, `PHASE3_MCP_SERVER_PLAN.md`, `ARCHITECTURE.md`, `USER_MANUAL.md`, `TOOLS_REFERENCE.md`, `PROJECT_INDEX.md`, `DEVELOPER_GUIDE.md`, `CONTRIBUTING.md`, `SECURITY.md`)
- `deploy/`: `Dockerfile`, `docker-compose.yml`, `Makefile`, and deployment templates
- `requirements/` + `requirements.txt`: Core pure-Python deps (`requirements.txt`), optional accelerators (`optional.txt`), dev/lint (`dev.txt`), and Studio WebRTC (`webrtc.txt`)
- `scripts/`: `bootstrap.py`, `quality_gate.py` (7-stage CI), `build_frontend.py`, `generate_sdk.py`, `load_test.py`, and `launchers/`
- `tests/`: 74 automated test suites (406 Unit, HTTP Contract, Concurrency, Voice Audio, Mobile UX, Manifest Updater, English Docs & ASGI Parity tests) + Playwright E2E (`tests/e2e/playwright_smoke.spec.js`)
