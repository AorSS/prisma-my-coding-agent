# Prisma (`prisma-my-coding-agent-opensource`) Architecture Guide (`v1.0.0-alpha`)

This guide documents the modular full-stack software architecture of **Prisma (`prisma-my-coding-agent-opensource` `v1.0.0-alpha`)**, built and maintained as an independent open-source project by **Siripongs Suksumran** ([GitHub](https://github.com/oaonlinegame) | [Facebook](https://www.facebook.com/oa.zazajung)).

At `v1.0.0-alpha`, Prisma comprises **216 Python modules**, **63 Chat Tools**, **18 Voice Live Tools**, **17 domain route modules (108+ API endpoints)**, **14 Universal LLM Translators**, **56 runtime JS modules**, **35 modular CSS files**, **17 HTML partials**, **10 i18n locales (148 keys each + `phrases-en.json`)**, **5 centralized `prompts/*.md` templates**, **17 built-in skills**, and **78 automated test suites (459+ tests)**.

---

## 1. Architectural Design Principles

1. **Zero Black-Box Transparency**: Prompts, personas, skills, memory tiers, backups, and update manifests are stored as inspectable local Markdown, YAML, JSON, and SQLite WAL files.
2. **Equal First-Class Multi-Profile Isolation**: Every agent profile owns an independent configuration, memory file, private skills folder, and default working directory (`workspace_memory/agents/<id>/workspace/`), with strict thread-local isolation during parallel execution.
3. **Zero-Compiler Local-First Portability**: Core dependencies (`httpx`, `pyyaml`, `rich`, `textual`) are pure Python / universal wheels; heavy native packages (`aiortc`, `av`, `numpy`, `tiktoken`, `tree-sitter`) are strictly optional with automatic pure-Python fallbacks.
4. **Decoupled Transport & Presentation**: The same Core API v1 and SSE/WebRTC backend powers the Runtime Web PWA, React 19 TypeScript SPA, Flutter Mobile App, Electron Desktop App, Textual TUI, and external Telegram/LINE/Facebook bots.
5. **Safe-by-Default Operations**: Path traversal guards, SSRF image proxying, pre-delete update backups, non-destructive profile deletion, Online SQLite Hot Backups with SHA-256 verification, and a mandatory 7-stage CI Quality Gate protect every release.

---

## 2. Layered System Architecture

```text
+---------------------------------------------------------------------------------+
|  PRESENTATION & CLIENT LAYER                                                    |
|  - Runtime Web PWA (template_engine.py -> 17 Partials, 35 CSS, 56 JS, /sw.js)   |
|  - React 19 + Vite + Tailwind v4 + TS SPA (frontend/)                           |
|  - Flutter Android/iOS Mobile App + Dart SDK (mobile_flutter/)                  |
|  - Electron Desktop Wrapper (desktop/, contextIsolation + sandbox)              |
|  - Textual Terminal UI (src/tui.py) & CLI (run.py)                              |
+----------------------------------------+----------------------------------------+
                                         |
+----------------------------------------v----------------------------------------+
|  GATEWAY, SECURITY & REALTIME TRANSPORT LAYER (src/web/, tunnel_hub.py)         |
|  - Lean HTTP Server (server.py) + Full ASGI Parity Bridge (asgi_app.py)         |
|  - 18 Domain Route Modules (src/web/routes/) + OpenAPI 3.1 (/api/v1/docs)       |
|  - Auth: HMAC Session Cookie + CSRF | Multi-Device HS256 JWT + Refresh Rotation |
|  - Security: Sliding-Window RateLimiter (429), CSP Headers, Path Guard,         |
|    SSRF-Safe /api/proxy/image, Secret Masking                                   |
|  - Realtime: Unified SSE (/api/events/stream), Execution Stream, Delta Sync,    |
|    Python aiortc WebRTC Voice Bridge (48kHz 128kbps Stereo Opus)                |
|  - Decoupled Zero-Downtime Tunnel Hub (tunnel_hub.py :8000) + TunnelWatchdog    |
+----------------------------------------+----------------------------------------+
                                         |
+----------------------------------------v----------------------------------------+
|  APPLICATION & MULTI-AGENT ORCHESTRATION LAYER (src/agents/, src/channels/)     |
|  - Orchestrator (+orchestrator_parts/) & BaseAgent (+base_agent_parts/)         |
|  - ExecutionController: 3 Unlimited Flows, Safe Coalescing, Approval Gates      |
|  - Thread-Local Profile Context (get_memory_tool_context) for Parallel Runs     |
|  - AgentBus & RoomManager (Multi-Agent Group Rooms + Peer-to-Peer Messaging)    |
|  - Multi-Profile BotBridge (Telegram Polling/Webhook, LINE, Facebook)           |
|  - Per-Profile AI CronManager & Parallel Non-Blocking Voice Job Dispatcher      |
+----------------------------------------+----------------------------------------+
                                         |
+----------------------------------------v----------------------------------------+
|  DOMAIN SERVICES, TOOLS & MEMORY LAYER (src/memory/, src/tools/, src/core/)     |
|  - 5-Tier Unified Memory Pyramid (L0–L4) + SQLite WAL + RAM Hot Cache + BM25    |
|  - 63 Chat Tools + 17 Voice Live Tools + External MCP Client Bridge             |
|  - 14 Universal LLM Translators + Multi-Provider API Key Vault (key_router.py)  |
|  - 2-Layer SkillManager (Global + Private + Claude Code Importer)               |
+----------------------------------------+----------------------------------------+
                                         |
+----------------------------------------v----------------------------------------+
|  INFRASTRUCTURE, SRE, EXTENSIBILITY & LIFECYCLE LAYER (src/ops/, src/framework/)|
|  - DI Container, EventBus, ModuleRegistry, FeatureFlags, HookRegistry, Plugins  |
|  - Online SQLite Hot Backup + SHA-256 + Restore, CircuitBreaker, DLQ,           |
|    GracefulShutdownManager, RBAC, PDPA PII Scrubber, Budget Guardrails, Metrics |
|  - SecretVault (encrypted at-rest credentials + tamper detection)               |
|  - 1-Click Bootstrap (scripts/bootstrap.py) & Manifest Smart Updater            |
+---------------------------------------------------------------------------------+
```

---

## 3. Concurrency, Thread-Local Isolation & Data Flow

### 3.1 Multi-Profile Concurrency Model
Prisma routinely serves concurrent requests across the Web UI, SSE streams, WebRTC voice sessions, Telegram/LINE/Facebook bot adapters, and AI Cron triggers. To guarantee zero cross-profile contamination:
- Each agent execution binds its `profile_id` and `session_id` into thread-local storage via `set_memory_tool_context()` / `get_memory_tool_context()`.
- `Orchestrator._resolve_thread_profile_workspace_dir()` reads the thread-local `profile_id` first before falling back to `self.active_profile`, ensuring `FileSystemTools` routes relative paths into the exact calling profile's `workspace_memory/agents/<profile_id>/workspace/`.
- `ExecutionController` serializes mutations within a single session using Safe-Process Message Coalescing while allowing independent profiles and sessions to execute in parallel.
- `SQLiteStore` runs in **WAL (Write-Ahead Logging)** mode with busy timeouts and a RAM Hot Cache for concurrent reads without lock stalls.

### 3.2 Request & Audio Pipelines
- **Chat Turn Flow**: `Client -> /api/chat -> ExecutionController -> Orchestrator (thread-local profile context) -> MemoryManager (L0-L4 + 48k cap + 512-token image cap) -> KeyRouter + Universal Translator -> ToolRegistry (63 tools / MCP) -> SSE Stream -> SQLite WAL + BackgroundCompactor`.
- **WebRTC Voice Flow**: `Browser Mic (AEC3) -> WebRTC Opus 48kHz -> webrtc_voice_bridge.py -> Gemini Live WebSocket (AIza key priority + 1007 non-loop guard) -> 24kHz PCM -> 4-Tap Catmull-Rom Upsampling (48kHz) -> Soft-Knee tanh Limiter -> 128kbps Stereo Opus -> Browser 5-Band Mastering EQ -> Speaker + Universal Present Canvas`.
- **Update & Migration Flow**: `Cloud Updater / Local ZIP -> src/updater.py -> Pre-Delete Backup (backups/backup_<ts>/_deleted/) -> Diff against workspace_memory/.prisma_update_manifest.json -> Mirror Code Dirs + Clean Legacy Root Files + Prune Empty Dirs + Preserve +x -> Update Manifest (100% User Data Protected)`.

---

## 4. Security Boundaries & Enterprise Governance

- **Filesystem Containment**: Every file/map/preview endpoint resolves symlinks and enforces strict workspace boundary checks; relative paths inside Prisma's own codebase root auto-route into the active profile's `workspace/` folder unless explicit project paths are targeted.
- **Network & SSRF Hardening**: `/api/proxy/image` validates URL schemes, blocks private/loopback/link-local IP ranges, enforces content-type and byte-size caps, and strips unsafe headers.
- **Credential Hygiene**: `SecretVault` encrypts sensitive credentials at rest with tamper detection; `src/web/security.py` masks API keys and tokens before logs or config payloads reach clients; `ai_governance.py` provides PDPA-ready PII scrubbing and token/cost budget guardrails.
- **Authentication**: Web sessions use HMAC-signed cookies with CSRF verification; mobile and API clients authenticate with HS256 JWT access tokens and rotating refresh tokens (`/api/auth/device/*`) or scoped API keys (`/api/core/keys`).

---

## 5. Extensibility & Quality Assurance

- **Framework Core (`src/framework/`, `src/extensibility.py`)**: Dependency Injection container, typed `EventBus`, `ModuleRegistry`, `FeatureFlags`, `HookRegistry`, `PluginManager`, and `MigrationRunner` enable modular feature expansion without tight coupling.
- **7-Stage CI Quality Gate (`python3 scripts/quality_gate.py`)**: Every release must pass 100% of AST undefined-name scanning, 10×148 i18n parity, Python `compileall`, 56-file JS syntax checks, static analyzers, silent-`except` ceiling enforcement (`<= 135`), and all 459+ automated tests before packaging.

---

## 5. Centralized Prompt Library & 6-Capability Key Routing

- **Hybrid Prompt Architecture (`prompts/*.md` + `src/prompts/loader.py`)**: Editable behavioral guidelines (`action_first_directive.md`, `voice_live_guidelines.md`, `chat_polish_guidelines.md`, `system_local_host_access.md`) live in `prompts/` with `{{KEY}}` substitution and built-in Python fallbacks, while dynamic runtime assembly (live clock, `SERVER_VERSION`, session/channel binding, memory pyramid) and strict JSON schemas remain in Python.
- **6 Per-Capability Model & Key Loops (`src/core/key_router.py`)**: Independent rotation loops for `chat` (#1, including Web Chat, bots, sub-agents, cross-profile `call_agent`, Cron, and Vision), `voice_live` (#2), `asr` (#3 Shadow ASR), `summary` (#4 Compaction, `/api/chat/polish`, Self-Evolution, Cron/AgentBus summarizers), `image` (#5), and `video` (#6), supporting `Priority`, `Round-Robin`, `Random`, and `Load Balance` strategies with `0s` instant fallback and optional Success Cooldown.
