# MASTER BLUEPRINT — Prisma (`prisma-my-coding-agent-opensource` `v1.0.0-alpha`)

> **Zero Black-Box, Local-First, Multi-Agent AI Operating System**
> Author: **Siripongs Suksumran** (Independent Open-Source Developer — [GitHub](https://github.com/oaonlinegame) | [Facebook](https://www.facebook.com/oa.zazajung))
> License: **MIT License** | Release: **`v1.0.0-alpha`**
> Codebase Scale: **216 Python Modules** | **63 Chat Tools** | **18 Voice Live Tools** | **17 Route Modules (108+ API Endpoints)** | **14 Universal LLM Translators** | **56 Runtime JS Modules** | **35 Modular CSS Files** | **17 HTML Partials** | **10 i18n Locales (148 Keys Each + `phrases-en.json`)** | **5 `prompts/*.md` Templates** | **17 Built-in Skills** | **78 Test Suites (459+ Automated Tests)**

---

## 1. Full-Stack System Architecture

Prisma is engineered as a **transparent, zero-black-box, local-first AI agent platform**. Every prompt, memory tier, tool call, configuration override, voice audio frame, and update manifest is stored in human-readable files or inspectable SQLite WAL databases under your direct control.

```text
+---------------------------------------------------------------------------------------------------+
|                                     MULTI-PLATFORM CLIENTS                                        |
|  Runtime Web PWA (17 Partials / 35 CSS / 56 JS / 10 Locales + RTL / Unified /sw.js)               |
|  React 19 + Vite + Tailwind v4 + TS SPA  |  Flutter Android/iOS App  |  Electron Desktop  |  TUI  |
+------------------------------------------------+--------------------------------------------------+
                                                 |
                       HTTP/1.1 + ASGI + SSE (/api/events/stream, /api/execution/stream)
                       WebRTC 48kHz 128kbps Opus (/api/voice/webrtc/offer) + Core API v1
                                                 v
+---------------------------------------------------------------------------------------------------+
|                           WEB, SECURITY & PLATFORM LAYER (src/web/)                               |
|  server.py / asgi_app.py  |  18 Domain Route Modules (108+ Endpoints)  |  OpenAPI 3.1 (/api/v1)   |
|  Auth: HMAC Cookie + CSRF | Multi-Device HS256 JWT + Refresh Rotation  |  RateLimiter (HTTP 429)  |
|  CSP & Security Headers   | Path Traversal Guard | SSRF-Safe /api/proxy/image | Secret Masking    |
|  Platform Sync: IdempotencyStore | RealtimeEventBus | Delta Sync (/api/sync)  | Push Dispatcher   |
+------------------------------------------------+--------------------------------------------------+
                                                 |
                                                 v
+---------------------------------------------------------------------------------------------------+
|                        ORCHESTRATION & MULTI-PROFILE CORE (src/agents/)                           |
|  Orchestrator (+orchestrator_parts/)  |  BaseAgent (+base_agent_parts/)  |  ExecutionController   |
|  3 Unlimited Flows: Direct / Balanced / Deep-Team  |  Safe-Process Message Coalescing             |
|  Equal First-Class Profiles | Thread-Local Profile Context (get_memory_tool_context)              |
|  Per-Profile Default Workspace (workspace_memory/agents/<id>/workspace/) | Selective Clone        |
|  2-Layer Skills (Base + Private + Claude Code Importer) | 3-Mode Self-Evolution | Group Rooms     |
|  AgentBus (Inter-Agent Messaging) | Todo DAG Auto-Loop | File Checkpoints & Rollback              |
+------------------+---------------------------+---------------------------+------------------------+
                   |                           |                           |
                   v                           v                           v
+-----------------------------+  +---------------------------+  +-----------------------------------+
|  5-TIER MEMORY PYRAMID      |  |  63 CHAT TOOLS + MCP      |  |  STUDIO VOICE & 3D ENGINES        |
|  (src/memory/)              |  |  (src/tools/, src/mcp/)   |  |  (webrtc_voice_bridge, stage_3d)  |
|  L0: Active Window          |  |  FS, Search, Shell, Web   |  |  Gemini Live WebSocket + 1007     |
|  L1: Topic Cards            |  |  Images, Weather, 3D CAD  |  |  Python aiortc WebRTC Bridge:     |
|  L2: Virtual RAM Scratchpad |  |  Memory, KG, Skills, Cron |  |   48kHz 128kbps Stereo Opus       |
|  L3: Knowledge Graph &      |  |  Todo DAG, Checkpoints    |  |   4-Tap Catmull-Rom Upsampling    |
|      Pinned ★ Anchors       |  |  Profiles, Channels,      |  |   Soft-Knee tanh Limiter          |
|  L4: SQLite WAL Archive +   |  |  Tunnel, AutoStart, MCP   |  |   5-Band Studio Mastering EQ      |
|      RAM Hot Cache + BM25   |  |  External MCP Servers     |  |  Native Browser AEC3 Barge-In     |
|  48k System Prompt Ceiling  |  |                           |  |  17 Voice Live Tools + Parallel   |
|  512-Token Base64 Cap       |  |                           |  |  Voice Jobs + Present Canvas      |
+-----------------------------+  +---------------------------+  |  Three.js 3D Map & CAD Studio     |
                                                                +-----------------------------------+
                   |                           |                           |
                   v                           v                           v
+-----------------------------+  +---------------------------+  +-----------------------------------+
|  LLM ROUTING & KEY VAULT    |  |  BOTS, CRON & TUNNEL HUB  |  |  ENTERPRISE SRE, OPS & UPDATER    |
|  (src/translators/, core/)  |  |  (src/channels/, sched/)  |  |  (src/ops/, updater, bootstrap)   |
|  14 Universal Translators   |  |  Multi-Profile Telegram   |  |  1-Click Bootstrap & Doctor       |
|  Model Catalog & Hot-Swap   |  |  LINE & Facebook Adapters |  |  Manifest-Based Safe Smart Sync   |
|  API Key Vault & Cooldown   |  |  Per-Profile AI Cron Jobs |  |  Cloud Auto-Updater (Drive/GH)    |
|  Smart Multi-Key Rotation   |  |  tunnel_hub.py (:8000)    |  |  Online SQLite Hot Backup+SHA-256 |
|  Per-Profile Saved Models   |  |  Prisma-TunnelWatchdog    |  |  CircuitBreaker, DLQ, RBAC, PII   |
+-----------------------------+  |  Selectable Auto-Start    |  |  Budget Guardrails, Prometheus    |
                                 +---------------------------+  +-----------------------------------+
```

---

## 2. Verified Directory Layout (`v1.0.0-alpha`)

Since `v295`, the repository root is kept strictly decluttered (`<= 15` visible root files) with documentation, deployment configs, dependency manifests, and OS launchers grouped into dedicated folders:

```text
prisma-my-coding-agent-opensource/
├── run.py                           # Primary CLI (--web, --tui, --api-only, --setup, --update, --test)
├── tunnel_hub.py                    # Standalone Zero-Downtime Tunnel & Reverse Proxy Gateway (:8000)
├── config.example.yaml              # Clean, pure-English configuration template (never overwritten)
├── pyproject.toml                   # Project metadata, build config & independent MIT attribution
├── requirements.txt                 # Pure-Python core dependencies (Windows/macOS/Linux zero-compiler)
├── README.md / CHANGELOG.md / LICENSE
├── start_mac_linux.sh               # 1-Click macOS/Linux Smart Launcher (invokes scripts/bootstrap.py)
├── start_windows.bat                # 1-Click Windows Smart Launcher (invokes scripts/bootstrap.py)
├── Start_Prisma_Mac.command         # macOS Finder double-click launcher
├── Start_Prisma_Linux.desktop       # Linux desktop entry launcher
│
├── docs/                            # 100% Pure-English Documentation Suite
│   ├── MASTER_BLUEPRINT.md          # Complete architectural & engineering blueprint (this file)
│   ├── ARCHITECTURE.md              # Deep architectural layers, concurrency, security & extensibility
│   ├── USER_MANUAL.md               # End-to-end user handbook & troubleshooting guide
│   ├── TOOLS_REFERENCE.md           # Full catalog of 63 Chat Tools, 17 Voice Tools, Slash & CLI flags
│   ├── PROJECT_INDEX.md             # Complete module & component inventory
│   ├── CONTRIBUTING.md              # Contribution workflow, coding standards & CI gates
│   └── SECURITY.md                  # Security policy, threat model & responsible disclosure
│
├── deploy/                          # Container, Makefile & CI/CD deployment definitions
│   ├── Dockerfile / docker-compose.yml / Makefile
│   └── ...
├── requirements/                    # Modular dependency manifests
│   ├── dev.txt                      # pytest, ruff, mypy
│   ├── optional.txt                 # Optional accelerators (tiktoken, tree-sitter, pytest)
│   └── webrtc.txt                   # Studio WebRTC Voice Bridge (aiortc, av, numpy)
├── scripts/                         # Automation, Bootstrap, SDK & Quality Gate scripts
│   ├── bootstrap.py                 # Stdlib-only 1-Click Installer, WebRTC Installer & Preflight Doctor
│   ├── quality_gate.py              # 7-Stage CI Quality Gate (100% pass required per release)
│   ├── build_frontend.py            # JS syntax verification & React SPA production build
│   ├── generate_sdk.py              # Contract-first TypeScript & Dart SDK generator
│   ├── load_test.py                 # API load & concurrency benchmark tool
│   └── launchers/                   # Auxiliary platform launcher helpers
│
├── profiles/                        # Agent persona markdown files (user-owned, 100% protected on update)
│   ├── prisma.md                    # Default equal first-class agent profile
│   └── _internal/                   # Internal delegation personas (architect, coder, qa_reviewer)
├── skills/                          # Global Base Skills (2-layer skill system; protected on update)
│   └── <skill_name>/SKILL.md        # Markdown playbooks with YAML frontmatter
│
├── workspace_memory/                # Runtime user data (100% protected from updates & Git)
│   ├── prisma.db                    # SQLite WAL persistent archive (sessions, messages, L1-L4, KG, anchors)
│   ├── .prisma_update_manifest.json # Manifest-based sync tracker for clean updates/migrations
│   ├── cron_jobs.json               # Per-profile AI Cron job definitions & schedules
│   ├── backups/                     # Online SQLite Hot Backups + SHA-256 checksums + _deleted/ safety nets
│   └── agents/
│       └── <profile_id>/            # Complete per-profile isolated data sandbox
│           ├── config.yaml          # Profile-specific providers, models, saved_models, channels, MCP
│           ├── memory.md            # Profile-specific long-term memory & learned rules
│           ├── skill_prefs.json     # Per-profile enabled/disabled skill preferences
│           ├── skills/              # Profile-private skills (overrides or extends global skills/)
│           └── workspace/           # Default per-profile working directory (auto-provisioned)
│
├── src/                             # 211 Python Backend Modules
│   ├── agents/                      # Orchestrator (+orchestrator_parts/), BaseAgent (+base_agent_parts/),
│   │                                # ExecutionController, AgentBus, voice_session_credentials.py
│   ├── core/                        # KeyRouter (Multi-Provider API Key Vault & Rotation)
│   ├── framework/                   # DI Container, EventBus, Lifecycle, ModuleRegistry
│   ├── memory/                      # 5-Tier Pyramid, SQLiteStore, BackgroundCompactor, KnowledgeGraph,
│   │                                # RoomManager, SessionManager, VirtualRAM, VoiceTranscriber, BM25
│   ├── tools/                       # 63 Chat Tools across 12 modules + self_manage/
│   ├── translators/                 # 14 Universal LLM Translators + Model Catalog
│   ├── channels/                    # Multi-Profile BotBridge (11 bridge/ modules), Telegram/LINE/FB,
│   │                                # TunnelProxyManager (+tunnel_parts/ + Prisma-TunnelWatchdog)
│   ├── mcp/                         # Model Context Protocol (MCP) Client & Tool Bridge
│   ├── ops/                         # BackupManager, Resilience (CircuitBreaker/DLQ/Shutdown),
│   │                                # AIGovernance (PII/Budget), RBAC, Metrics, TraceContext
│   ├── scheduler/                   # Per-Profile AI CronManager (+cron_parts/)
│   ├── security/                    # SecretVault (encrypted at-rest credentials + tamper detection)
│   ├── skills/                      # 2-Layer SkillManager + Claude Code Skill Importer
│   ├── web/                         # HTTP/ASGI Server, Context, 18 Routes, WebRTC Bridge, Voice Jobs,
│   │                                # Auth, DeviceAuth, Core API v1, OpenAPI 3.1, Platform Sync,
│   │                                # and static/ (17 HTML Partials, 35 CSS, 56 JS, 10 Locales)
│   ├── updater.py / cloud_updater.py / autostart_manager.py / extensibility.py / i18n.py
│   └── main.py / tui.py / llm_client.py / config_loader.py / observability.py / logging_config.py
│
├── frontend/                        # Decoupled React 19 + Vite + Tailwind v4 + TypeScript SPA
├── mobile_flutter/                  # Flutter Android & iOS Mobile App + Generated Dart SDK
├── desktop/                         # Electron Desktop Wrapper (contextIsolation + sandbox)
└── tests/                           # 74 Automated Test Files (406 Unit, HTTP, Voice, Mobile UX, RTL, Concurrency & E2E)
```

---

## 3. Core Agent Engine & 3 Unlimited Execution Flows

### 3.1 Three Purpose-Built Unlimited Flows (`src/agents/base_agent.py`)
Every execution flow runs with **unlimited turns** (bounded only by explicit user stop/pause or safety circuit breakers) so multi-hour refactors and deep research tasks never stall prematurely:

1. **Direct Flow (`direct`)**: Ultra-fast single-agent execution for quick coding edits, Q&A, lookups, shell diagnostics, and file operations with minimal planning overhead.
2. **Balanced Flow (`balanced`)**: Default engineering mode combining structured reasoning, automatic checkpointing before risky mutations, tool-first verification, and clean diff reporting.
3. **Deep-Team Flow (`deep_team`)**: Full multi-role orchestration enabling automatic decomposition into Todo DAGs (`add_tasks`, `run_background_todo_loop`), blackboard handoffs (`update_blackboard`), and isolated specialist delegation (`delegate_task` -> `_internal/architect`, `_internal/coder`, `_internal/qa_reviewer`).

### 3.2 Natural Safe-Process Message Coalescing (`src/agents/execution_controller.py`)
- When a user sends multiple rapid follow-up messages while the agent is mid-turn (via Web UI or Telegram/LINE/Facebook), `ExecutionController` buffers and coalesces them safely at the next clean tool boundary instead of crashing or spawning conflicting parallel mutations on the same session.
- Supports **Pause**, **Resume**, **Stop/Cancel**, **Interactive Approval Gates** (for destructive shell commands or external actions), and **Auto-Approve** toggles per session.

### 3.3 Long-Run Resilience, Anti-Loop Guards & Checkpoints (`src/agents/base_agent_parts/`)
- **Duplicate Tool-Call Detector**: Tracks recent `(tool_name, args_hash)` signatures and breaks repetitive failure loops by injecting a diagnostic reflection hint.
- **Work Scratchpad & Work Ledger**: Offloads intermediate analysis, stack traces, and diff hypotheses into L2 Virtual RAM (`write_scratchpad` / `read_scratchpad`) so the active conversation window stays clean.
- **Layer-2 Workspace Checkpoints**: `create_checkpoint`, `list_checkpoints`, and `rollback_checkpoint` snapshot modified files before large edits for instant one-command recovery.

---

## 4. Equal First-Class Profiles, Per-Profile Isolation, Skills & Self-Evolution

### 4.1 Complete Per-Profile Isolation Architecture
All user-created profiles (including the default `prisma` profile) are **equal first-class agents**. Every profile owns an isolated sandbox under `workspace_memory/agents/<profile_id>/`:

| Subsystem | Isolated Per Profile? | Storage Path / Mechanism |
|---|---|---|
| Persona & System Instructions | Yes | `profiles/<profile_id>.md` |
| LLM Providers, Models & `saved_models` | Yes | `workspace_memory/agents/<profile_id>/config.yaml` |
| Default Working Directory | Yes | `workspace_memory/agents/<profile_id>/workspace/` (auto-provisioned) |
| Long-Term Memory & Rules | Yes | `workspace_memory/agents/<profile_id>/memory.md` |
| Chat Sessions & L1–L4 Archive | Yes (partitioned by `profile_id`) | `workspace_memory/prisma.db` |
| Private Skills & Skill Preferences | Yes | `agents/<id>/skills/` & `agents/<id>/skill_prefs.json` |
| Bound Bot Channels & AI Cron Jobs | Yes | Bound via `profile_id` in config & `cron_jobs.json` |
| UI Wallpaper & Custom Avatar | Yes | Stored per profile in UI/profile metadata |
| Global Base Skills & System Core | Shared (read-only base) | `skills/`, `src/`, `config.yaml` (core defaults) |

### 4.2 Per-Profile Default Workspace & Thread-Local Concurrency Isolation (`v298–v1.0.0-alpha`)
- `MemoryManager.get_agent_workspace_dir(profile_id)` automatically provisions `workspace_memory/agents/<profile_id>/workspace/` during profile creation (`create_profile`) and discovery (`list_profiles`), and injects a compact `<!-- DEFAULT PROFILE WORKSPACE -->` anchor into the system prompt.
- **Smart Relative-Path Routing**: When Prisma runs with its working directory pointed at its own application root (`run.py` + `src/`), `FileSystemTools` (`create_file`, `read_file_range`, `patch_file`) automatically routes bare or non-codebase relative paths (e.g., `notes.txt`, `app/demo.py`) into the active profile's `workspace/` folder so user-generated artifacts never clutter the Prisma root directory—while still allowing explicit edits to Prisma codebase paths (`src/...`, `tests/...`, `docs/...`) when requested.
- **Thread-Local Parallel Isolation (`v1.0.0-alpha`)**: `Orchestrator._resolve_thread_profile_workspace_dir()` resolves the active `profile_id` from thread-local `get_memory_tool_context()` first before falling back to `self.active_profile`. Parallel tasks (e.g., a `@coder` Telegram bot creating files while the Web UI is switched to `@prisma`) are strictly isolated to their respective profile workspaces.

### 4.3 Selective Profile Clone, Safe Rename & Safe Delete (`orchestrator_parts/`)
- **Selective Profile Clone (`profile_presets.py`)**: Clones *only* `config.yaml` (preserving providers & `saved_models` while stripping `channels` and `mcp_servers` to prevent token collisions), `skill_prefs.json`, and `agents/<src>/skills/`. Never copies `workspace/`, `memory.md`, chat sessions, or `prisma.db`.
- **Safe Rename (`profile_lifecycle.py`)**: Atomically moves `workspace_memory/agents/<old>` -> `agents/<new>` (carrying `workspace/` and private skills), updates SQLite session ownership, rebinds bot channels, and rewrites `cron_jobs.json`.
- **Safe Delete**: Removes `profiles/<safe>.md` while intentionally preserving `workspace_memory/agents/<safe>/` as a non-destructive safety net.

### 4.4 2-Layer Skills, Claude Code Importer, 3-Mode Self-Evolution & Group Rooms
- **2-Layer Skills (`src/skills/skill_manager.py`)**: Combines global `skills/<name>/SKILL.md` with per-profile `agents/<id>/skills/<name>/SKILL.md`. Supports YAML frontmatter (`name`, `description`, `enabled`, `allowed_roles`, `tags`), hot enable/disable, copying between profiles, and importing external **Claude Code `SKILL.md`** packages directly via `manage_skill`.
- **3-Mode Self-Evolution**:
  - `off`: Read-only persona and skills.
  - `prompt`: Agent proposes verified lessons (`record_lesson`) and profile refinements (`auto_improve_profile`) with automatic `.bak` snapshots and user approval.
  - `auto`: Autonomous recording of verified bug fixes and workflow preferences into `memory.md` and `SKILL.md`.
- **Group Chat Rooms & Inter-Agent Bus (`room_manager.py`, `agent_bus.py`)**: Run multi-agent collaborative rooms where multiple profiles discuss, critique, and execute tasks together, or communicate peer-to-peer via `talk_to_agent`.

---

## 5. 5-Tier Unified Memory Pyramid & Context Token Guard (`src/memory/`)

Prisma prevents context-window bloat and token bill spikes with a deterministic 5-tier memory pyramid backed by SQLite WAL (`workspace_memory/prisma.db`) and an in-memory RAM Hot Cache:

| Tier | Name | Purpose & Retention |
|---|---|---|
| **L0** | Active Window | Verbatim recent turns in the active session, immediately available to the LLM |
| **L1** | Topic Cards | Compressed, structured summaries of completed topics/subtasks curated automatically or via `curate_memory_pyramid` |
| **L2** | Virtual RAM Scratchpad | Ephemeral per-subtask working memory (`write_scratchpad`, `read_scratchpad`, `flush_virtual_ram`) auto-flushed on task completion |
| **L3** | Knowledge Graph & ★ Anchors | Persistent entities/decisions/quirks (`upsert_knowledge_node`, `query_knowledge_graph`) and permanent pinned milestones (`pin_memory_anchor`, `unpin_memory_anchor`) |
| **L4** | Permanent SQLite WAL Archive | Full verbatim cross-session history searchable via BM25/FTS (`recall_chat_history`, `search_sessions_history`) |

- **Dual-Trigger Single-Flight Compaction (`background_compactor.py`)**: Triggers compaction cleanly on turn/token thresholds without race conditions or duplicate summaries.
- **Hard 48k-Char System Prompt Ceiling (`system_prompt.py`)**: Enforces a strict upper bound on assembled system prompts while keeping lean prompts compact.
- **Multimodal Base64 Token Fix**: Accounts for inline base64 images at a fixed **512-token** budget instead of counting raw base64 string length (which previously inflated token estimates by 50x–100x).
- **Cross-Session Auto-Recall RAG**: Automatically retrieves relevant L3 Knowledge Graph nodes and historical session snippets into context when matching topics recur.

---

## 6. Studio-Grade Real-Time Voice Mode & WebRTC Audio Pipeline

### 6.1 Dual-Engine Voice Architecture & Credential Resolution
- **Gemini Live WebSocket Engine (`voice-live-engine.js` + `voice_session_credentials.py`)**: Resolves authentic `AIza...` Gemini API keys with deterministic priority (active profile key -> Key Vault -> global config), enforces a **1007 non-loop reconnect guard** so invalid/malformed payloads never cause runaway reconnect storms, and supports Shadow Voice ASR transcription (`voice_transcriber.py`) into the active chat session.
- **17 Real-Time Voice Live Tools**: Dedicated low-latency voice toolset (file inspection, web search, weather, image search, 3D stage control, memory recall, system status, parallel job dispatch) executed through `/api/voice/tool-exec`.

### 6.2 Real Python `aiortc` WebRTC Bridge & Studio DSP (`src/web/webrtc_voice_bridge.py`, `voice-pcm-audio.js`)
- **Transport**: True WebRTC peer connection (`POST /api/voice/webrtc/offer`, `POST /api/voice/webrtc/close`) delivering **48kHz, 128kbps Stereo Opus** for ultra-low-latency full-duplex speech on both desktop and mobile browsers.
- **Studio-Grade Audio Processing**:
  - **4-Tap Catmull-Rom Cubic Upsampling**: Smoothly converts 24kHz Gemini PCM audio to 48kHz WebRTC frames without metallic aliasing.
  - **Soft-Knee `tanh` Limiter**: Prevents harsh digital clipping on loud transients while preserving natural vocal warmth.
  - **5-Band Studio Voice Mastering EQ (`voice-pcm-audio.js`)**: Sub-bass rumble cut, warmth shelf, vocal presence boost, de-esser attenuation, and air shelf.
  - **Native Browser AEC3 Barge-In**: Hardware-assisted Acoustic Echo Cancellation allows natural mid-sentence interruption without speaker feedback loops.
- **Graceful Degradation**: If `aiortc`/`av`/`numpy` are not installed on a constrained host, Prisma seamlessly falls back to standard WebSocket PCM streaming with zero errors.

### 6.3 Parallel Voice Jobs, Universal Present Canvas & 6 Prism 3D Visualizers
- **Non-Blocking Parallel Voice Jobs (`src/web/voice_jobs.py`)**: Heavy coding, shell, or research tasks requested by voice run asynchronously in background workers while the user continues talking; dangerous actions request voice/UI approval via `/api/voice/jobs/approve`.
- **Universal Voice Present Canvas (`voice-visual-canvas.js`, `stage-present-artifacts.js`)**: Displays live Markdown cards, Mermaid diagrams, code diffs, interactive charts, weather widgets, and verified web images proxied safely through the SSRF-hardened `/api/proxy/image` endpoint.
- **6 Prism 3D Voice Visualizers**: Interactive HiDPI audio-reactive 3D visualizers (`Liquid Aurora Orb`, `Optical Liquid Prism`, `Holo-Crystal Lattice`, `Acoustic Silk Mesh`, `Cosmic Prism Halo`, and `Classic Wave`) using normalized unit 3D coordinates (`[-1, 1]`) with perspective-safe `_proj3DPt(..., scale)` projection to eliminate perspective-singularity line artifacts.
- **Beginner-Friendly Quick Voice Settings (`#voiceQuickSettings`)**: Surfaces only the 4 everyday essentials by default (`Voice Style`, `Primary Language`, `Visualizer Style`, and `Speaker Boost`) while tucking technical audio/echo controls (Voice Call Mode, Accurate Thai ASR, Auto-Open Presentation, Headphone Mode, Chrome C++ AEC3, Software AEC, Real-Time Delay Tracking, 3-Stage Auto-Adjust, and delay/strength sliders) inside a collapsible `<details>` accordion (`Advanced Audio & Echo Control`).
- **Honest Live-Testing Scope**: Author-verified primarily on Debian Linux with `gemini-3.5-flash-lite` (chat) and `gemini-3.8-live` (voice); other OSes, models, and the 14 LLM Translators are open for community testing and contributions.

---

## 7. Interactive 3D File Map & SolidWorks-Style 3D CAD Studio

- **Iron Man Live 3D Workspace File Map (`stage-3d-map-view.js`, `workspace_map_api.py`)**: Renders the repository's directory hierarchy and file dependencies as an interactive Three.js 3D spatial graph with click-to-drilldown, live file preview (`/api/workspace/file-preview`), and real-time highlighting of files currently being read or edited by the agent.
- **SolidWorks-Style 3D CAD & Keyframe Animation Studio (`stage-3d-engine.js`, `stage-3d-scene-io.js`, `prisma-3d-studio.js`, `edit_3d_scene`)**:
  - Incremental parametric scene construction (primitives, groups, PBR materials, lighting rigs, camera presets, and multi-track keyframe animations).
  - Full import/export pipeline (`/api/stage/3d/export`, `/api/stage/3d/import`) supporting standard 3D interchange formats (glTF/GLB, OBJ, STL, JSON scene manifests).
- **Session-Bound Stage Board (`manage_stage_board`)**: Dedicated left-stage workspace for pinning diagrams, live previews, task boards, and activity streams alongside chat.

---

## 8. Mobile-First PWA, UX Standards & 10-Locale i18n

- **Modular Runtime Web UI (`src/web/static/`)**: Dynamically assembled by `template_engine.py` (`<!-- @include ... -->`) from 17 HTML partials, 35 modular CSS files, and 56 runtime JS modules—zero monolithic files.
- **Unified Service Worker (`/sw.js`)**: Offline asset caching, clean cache invalidation per version (`v1.0.0-alpha`), and `PRISMA_CLEAR_BADGE` to eliminate sticky OS app badges.
- **Native Mobile-First Navigation & Ergonomics (`mobile-first-app.css`, `mobile-first-ux.js`)**:
  - Real navigation-stack Android/Mobile Back Gesture (`PrismaBackNav`) that closes modals/drawers step-by-step before exiting.
  - **Native Flat Mobile Settings**: Full-bleed edge-to-edge menu rows with hairline bottom dividers (no floating card boxes), flattened edge-to-edge detail panes (eliminating nested cards inside accordions), and a fixed full-width mobile search results dropdown.
  - **Mobile Chat & Voice Ergonomics**: Single-row compact message action bar (`.msg-foot`, `10.5px` tight controls), single-row horizontal swipeable follow-up chip bar (`.prisma-followup-row`), ellipsis-truncated Voice/Present topbar tabs for long languages (e.g., German), and contained Voice Chat input pill.
- **Quiet UX & Cross-Language Productivity**:
  - **Spotlight Search Modal (`fuzzy-search-polish.js`)**: Instant fuzzy search across chats, profiles, tools, and settings with search history and keyboard navigation.
  - **Cross-Language Settings Search & Alias Routing**: Multilingual synonym index (`_SM_PANE_ALIASES` / `_smExtraKeywords`) lets users search English/Thai/German terms (e.g., `voice`, `audio`, `backup`, `security`) across all 10 UI locales; legacy `'voice'` pane triggers automatically route to `#sm-pane-profiles` and expand Voice Settings.
  - **AI Prompt Polish (`/api/chat/polish`)**: One-click prompt refinement before sending.
  - **Smart Toast Filter (`_isImportantPrismaToast`)**: Suppresses noisy routine toasts and surfaces only actionable alerts; OS desktop notifications are strictly opt-in.
- **10-Locale i18n Engine & Full Arabic RTL (`src/i18n.py`, `prisma-i18n.js`, `v254-ui-polish.css`)**: Full parity across 10 languages (**Thai `th`, English `en`, Japanese `ja`, Chinese `zh`, Korean `ko`, Vietnamese `vi`, Spanish `es`, French `fr`, German `de`, Arabic `ar`**), verified at 140 keys per locale by CI, with complete `[dir="rtl"]` layout mirroring (mirrored search icon, back arrows, list chevrons, right-edge mobile sidebar slide-in, mirrored chat bubble corners, and `unicode-bidi: isolate; direction: ltr;` for `@profile` handles and code badges).

---

## 9. Multi-Profile Bot Channels, AI Cron, Tunnel Hub & Auto-Start

### 9.1 Multi-Profile Messaging Channels (`src/channels/`)
- **Hermes-Style Multi-Profile Telegram**: Bind multiple independent Telegram bots simultaneously—each mapped to its own isolated agent profile, workspace, memory, and model. Supports both long-polling and HTTPS Webhook modes, interactive inline approval buttons for shell/file actions, voice note transcription, image vision, and full `/` slash commands.
- **LINE & Facebook Messenger Adapters**: Native webhook adapters (`adapters/line.py`, `adapters/facebook.py`) with signature verification and unified session routing through `BotBridge` (11 modular `bridge/` files).

### 9.2 Per-Profile AI Cron Jobs (`src/scheduler/cron_manager.py`)
- Schedule recurring or one-off autonomous agent runs per profile (e.g., daily repo audits, news digests, health checks, or automated Telegram reports) via Web UI or `manage_cron`.

### 9.3 Universal Tunnel Hub & Auto-Reconnect Watchdog (`tunnel_hub.py`, `src/channels/tunnel_manager.py`)
- **Decoupled Zero-Downtime Gateway (`tunnel_hub.py` on `:8000`)**: Runs independently from the main Prisma Web server so restarting or updating Prisma never drops your public Cloudflare Tunnel URL or breaks bot webhooks.
- **Named & Quick Cloudflare Tunnels + Reverse Proxy**: Route custom domains or quick trycloudflare URLs to Prisma and secondary local web services.
- **`Prisma-TunnelWatchdog`**: Background health monitor that detects dropped tunnels, auto-reconnects with exponential backoff, triggers `_on_tunnel_url_changed` hooks, and automatically rebinds Telegram/LINE/Facebook webhooks.

### 9.4 Selectable Auto-Start (`src/autostart_manager.py`)
- Granular toggles for both **In-App Auto-Start** (Telegram bots, AI Cron, Hot-Reload, Built-in Tunnel) and **OS Boot Auto-Start** (Linux `systemd` user service, macOS `LaunchAgent` plist, Windows Startup shortcut) configurable from Settings or via `manage_autostart`.

---

## 10. LLM Translators, Multi-Provider Key Vault & MCP Bridge

- **14 Universal LLM Translators (`src/translators/`)**: Native protocol translation across OpenAI Chat Completions, OpenAI Responses API, Google Gemini, Anthropic Claude, DeepSeek, Ollama (local), Azure OpenAI, Cohere, Mistral, Qwen, xAI Grok, Moonshot Kimi, Zhipu GLM, and OpenAI-compatible legacy endpoints.
- **Multi-Provider API Key Vault & 6 Per-Capability Rotation Loops (`src/core/key_router.py`, `/api/key-vault/*`)**:
  - Store multiple API keys per provider in the unified **Saved Models Library** + **API Key Vault** (`key_ids`), with support for both `AIza` (Google AI Studio) and `AQ.` keys plus local `/v1` OpenAI-compatible proxies.
  - **6 Independent Capability Loops**: `1. chat` (Web Chat, Telegram/LINE/Facebook bots, `_spawn_subagent`, cross-profile `call_agent`, AI Cron, Voice background jobs, and Vision), `2. voice_live` (Gemini Live WebSocket), `3. asr` (Shadow ASR via `voice_transcriber.py`), `4. summary` (Memory Pyramid compaction, `/api/chat/polish`, Post-Answer Self-Evolution, and Cron/AgentBus summarizers), `5. image`, and `6. video`.
  - **Routing Strategies & Cooldowns**: `Priority` (always start at #1), `Round-Robin`, `Random`, and `Load Balance` (least daily requests), with configurable 429/5xx cooldowns (including `0s` instant fallback) and optional per-success cooldown.
  - **Mobile Reordering**: Touch-drag (`onCapChipTouchStart/Move/End` with `ri-draggable` handle) and 28×28px Up/Down arrow buttons in `#kvCapabilityLoopsContainer`.
- **Centralized Hybrid Prompt Library (`src/prompts/loader.py`, `prompts/*.md`)**: Static behavioral guidelines (`action_first_directive.md`, `voice_live_guidelines.md`, `chat_polish_guidelines.md`, `system_local_host_access.md`) live in `prompts/*.md` with built-in fallbacks, while `system_prompt.py` and `voice_session_credentials.py` inject live `SERVER_VERSION` and runtime state dynamically so both Chat and Voice always report the exact current version.
- **Model Context Protocol (`src/mcp/mcp_client.py`)**: Connect external stdio/SSE MCP servers, dynamically discover their tools, and invoke them seamlessly alongside Prisma's 63 built-in tools.

---

## 11. 1-Click Bootstrap, Manifest Smart Updater, SRE/Ops & CI Quality Gate

### 11.1 1-Click Cross-Platform Smart Launcher & Preflight Doctor (`scripts/bootstrap.py`)
- Zero-dependency Python stdlib bootstrapper invoked by `start_mac_linux.sh`, `start_windows.bat`, `Start_Prisma_Mac.command`, and `Start_Prisma_Linux.desktop`.
- Automatically verifies Python `>= 3.10`, creates/repairs an isolated `.venv`, installs `requirements.txt`, attempts binary-first WebRTC installation (`requirements/webrtc.txt` with `--prefer-binary` and graceful fallback), runs a **Preflight Doctor** (port checks, write permissions, config initialization), and launches Prisma.

### 11.2 Manifest-Based Safe Sync & Migration Smart Updater (`src/updater.py`, `src/cloud_updater.py`)
- **Cloud Auto-Updater**: Checks Google Drive or GitHub Releases for new versions, displays live localized progress bars in the UI, downloads, verifies, and applies updates in one click.
- **Manifest-Based Sync (`workspace_memory/.prisma_update_manifest.json`)**: Tracks managed files across versions so files deleted or relocated in newer releases (including pre-v295 legacy root files via `LEGACY_MIGRATED_FILES`) are cleanly removed or migrated, empty obsolete directories are pruned, and executable permissions (`+x` on `.sh`, `.command`, `.desktop`, `scripts/bootstrap.py`) are preserved.
- **Automatic Pre-Delete Backup & 100% User-Data Protection**: Every removed/overwritten file is snapshotted to `workspace_memory/backups/backup_<ts>/_deleted/`. User directories (`workspace_memory/`, `profiles/`, `skills/`, `config.yaml`, and custom user scripts) are strictly protected and never deleted.

### 11.3 Enterprise Security, SRE & Observability (`src/ops/`, `src/security/`, `src/web/`)
- **Authentication & Access Control**: HMAC-signed session cookies + CSRF protection for Web UI; Multi-Device HS256 JWT + Refresh Token Rotation (`/api/auth/device/*`) for Flutter Mobile & CLI clients; Role-Based Access Control (`rbac.py`).
- **Secrets & Data Protection**: `SecretVault` (encrypted credentials at rest with tamper detection), automated secret masking in logs/API responses, PDPA-aligned PII Scrubber (`ai_governance.py`), Budget Guardrails, sliding-window `RateLimiter` (HTTP 429), Path Traversal Guard, CSP & security headers.
- **Resilience & Backup**: `CircuitBreaker`, Dead-Letter Queue (`DLQ`), `GracefulShutdownManager` (signal handlers draining active requests cleanly), Online SQLite Hot Backup with SHA-256 checksum verification and one-click restore (`backup_manager.py`), Prometheus metrics (`/api/ops/metrics`), and `TraceContext` structured logging.

### 11.4 Core API v1, Multi-Platform SDKs & 7-Stage CI Quality Gate
- **Core API v1 & OpenAPI 3.1**: Versioned `/api/v1/*` contract with interactive documentation at `/api/v1/docs`, API key auth, CORS, headless `--api-only` mode, `IdempotencyStore`, and `/api/sync` delta synchronization.
- **Generated SDKs (`scripts/generate_sdk.py`)**: Contract-first TypeScript SDK (`frontend/src/sdk/prisma_sdk.ts`) and Dart SDK (`mobile_flutter/lib/sdk/prisma_sdk.dart`).
- **7-Stage CI Quality Gate (`python3 scripts/quality_gate.py`)**:
  1. AST undefined-name static scan across `src/`
  2. 10-locale × 148-key i18n parity & JSON integrity check
  3. Full Python bytecode compilation (`compileall`)
  4. Runtime JavaScript syntax verification (`node --check` across all 56 JS modules)
  5. Static analyzer hygiene checks
  6. Silent-`except` ceiling enforcement (`<= 135`)
  7. Full automated test suite (78 files, 459+ unit, HTTP contract, concurrency, voice, mobile UX, RTL, updater & ASGI parity tests)

---

## 12. Complete REST API Reference (`v1.0.0-alpha`)

All routes are served natively under `/api/*` and mirrored via the versioned Core API under `/api/v1/*` (OpenAPI 3.1 spec at `/api/v1/docs`):

| Domain | Endpoints |
|---|---|
| **Health, Docs & Features** | `GET /api/health`, `GET /api/v1/health`, `GET /api/docs`, `GET /api/v1`, `GET /api/v1/docs`, `GET /api/system/features`, `GET /api/framework/status` |
| **Auth & Multi-Device JWT** | `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/status`, `POST /api/auth/device/token`, `POST /api/auth/device/refresh`, `GET /api/auth/devices`, `DELETE /api/auth/devices/{device_id}` |
| **Chat, Polish & Execution** | `POST /api/chat`, `POST /api/chat/polish`, `GET /api/execution/status`, `GET /api/execution/stream`, `POST /api/execution/pause`, `POST /api/execution/resume`, `POST /api/execution/stop`, `POST /api/execution/approve`, `POST /api/execution/auto-approve` |
| **Queue, Sessions & Streams** | `GET /api/events/stream`, `GET /api/sync`, `GET/POST /api/sessions`, `GET/POST /api/queue`, `POST /api/queue/pause`, `POST /api/queue/run`, `GET /api/link-preview`, `GET /api/proxy/image` |
| **Profiles, Rooms & Skills** | `GET/POST/PUT/DELETE /api/profiles`, `GET/POST/DELETE /api/rooms`, `GET/POST/PUT/DELETE /api/skills`, `PUT /api/evolution-config` |
| **Memory, KG & Checkpoints** | `POST /api/compact`, `POST /api/memory/compact-now`, `GET/POST/DELETE /api/memory/anchors`, `GET/POST /api/knowledge-graph`, `GET/POST /api/checkpoints` |
| **Voice Live, WebRTC & TTS** | `POST /api/voice/webrtc/offer`, `POST /api/voice/webrtc/close`, `POST /api/voice/tool-exec`, `POST /api/voice/jobs/approve`, `POST /api/tts` |
| **3D Stage, CAD & File Map** | `GET/POST /api/stage`, `POST /api/stage/3d/export`, `POST /api/stage/3d/import`, `GET /api/workspace/file-map`, `GET /api/workspace/file-preview`, `POST /api/map/refresh` |
| **Config, Models & Key Vault** | `GET/PUT /api/config`, `PUT /api/core/config`, `POST /api/core/keys`, `POST /api/config/flow`, `POST /api/config/quick`, `POST /api/config/security`, `POST /api/config/test`, `POST /api/config/tokens`, `POST /api/model`, `GET /api/key-vault`, `POST /api/key-vault/keys`, `POST /api/key-vault/routing`, `POST /api/key-vault/reset-cooldown`, `POST /api/key-vault/reset-stats` |
| **Channels, Cron, MCP & Tunnel** | `GET/POST /api/channels`, `GET/POST /api/cron`, `GET/POST /api/mcp`, `POST /api/mcp/sync`, `GET/PUT /api/tunnel`, `POST /api/tunnel/restart`, `POST /api/tunnel/bind-webhooks`, `GET/PUT /api/autostart`, `POST /api/autostart/os` |
| **Updates, Server & i18n** | `GET /api/system/auto-update`, `POST /api/system/auto-update/check`, `POST /api/system/auto-update/apply`, `POST /api/system/auto-update/config`, `POST /api/server/restart`, `GET /api/i18n/locales`, `GET /api/i18n/{locale}` |
| **Enterprise SRE & Ops** | `GET/POST /api/ops/backups`, `POST /api/ops/backups/restore`, `GET/POST /api/ops/budget`, `GET/POST /api/ops/dlq`, `GET /api/ops/metrics`, `GET /api/metrics`, `POST /api/ops/pii-scrub`, `GET /api/ops/rbac/roles` |


---

## 13. Next-Generation Architecture Roadmap

See [ROADMAP_NEXT_GEN_BLUEPRINT.md](ROADMAP_NEXT_GEN_BLUEPRINT.md) for the planned 3-phase design covering:
1. **Phase 1 — Remote Desktop Control & Computer Use** (`desktop_control` batch actions, 1280x720 cursor-overlay auto-screenshot, sliding image window, Kill Switch, WebRTC `ScreenVideoTrack`, and `desktop_computer_use` Skill)
2. **Phase 2 — Incremental 3D CAD Upgrade & Token-Saver** (Compact Scene Manifest, World Bounding Boxes, `get_part`, `clone_part`, and `3d_cad_upgrade` Skill)
3. **Phase 3 — Prisma MCP Server** (`POST /mcp` Streamable HTTP + `--mcp-server` stdio JSON-RPC 2.0 with Core API v1 Bearer/RBAC scoping)
