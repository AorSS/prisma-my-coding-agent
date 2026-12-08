# Complete User Manual — Prisma (`prisma-my-coding-agent-opensource` `v1.0.0-alpha`)

Welcome to **Prisma (`prisma-my-coding-agent-opensource` `v1.0.0-alpha`)** — an independent, local-first, zero-black-box multi-agent AI coding, voice, 3D CAD, and automation platform created by **Siripongs Suksumran** ([GitHub](https://github.com/oaonlinegame) | [Facebook](https://www.facebook.com/oa.zazajung)) under the **MIT License**.

This handbook walks you through installation, daily workflows, voice and 3D studios, multi-profile isolation, bot integrations, safe updates, backups, and troubleshooting.

---

## 1. Installation & 1-Click Launching

### 1-Click Cross-Platform Smart Launchers (Recommended)
Prisma includes a zero-dependency bootstrapper (`scripts/bootstrap.py`) that verifies Python `3.10+`, creates an isolated `.venv`, installs pure-Python core dependencies, installs optional Studio WebRTC voice dependencies (`aiortc`, `av`, `numpy`) using `--prefer-binary` with graceful fallback, runs a **Preflight Doctor**, and launches the Web UI automatically:

- **macOS (Finder Double-Click):** Double-click `Start_Prisma_Mac.command` (or run `./start_mac_linux.sh` in Terminal).
- **Linux (Desktop or Terminal):** Double-click `Start_Prisma_Linux.desktop` or run `./start_mac_linux.sh`.
- **Windows:** Double-click `start_windows.bat`.

> **First-Run Setup:** On your first launch, Prisma automatically copies `config.example.yaml` to `config.yaml` (if absent) and opens the Web UI at `http://127.0.0.1:8080`. Open **Settings -> Core / Providers** to add your API key (Gemini, OpenAI, Anthropic, DeepSeek, Ollama, etc.).

### Popular CLI Commands (`run.py` & `scripts/bootstrap.py`)
```bash
python3 run.py                    # Launch the Web UI (default: http://127.0.0.1:8080)
python3 run.py --port 9000        # Launch on a custom port
python3 run.py --tui              # Launch the Textual Terminal UI (TUI)
python3 run.py --api-only         # Run headless Core API v1 server (ideal for Docker / mobile / bots)
python3 run.py --setup            # Run interactive CLI configuration wizard
python3 run.py --update <zip|dir> # Apply a local safe Manifest-Sync update from ZIP or folder
python3 run.py --test             # Run the automated test suite
python3 scripts/bootstrap.py --doctor  # Run Preflight Doctor diagnostics only
```


### UI Themes, 10 Prism Loaders & Session Origin Tags (`v1.0.0-alpha`)
- **English-First Standard Defaults:** Fresh installations start in English (`en` UI, `en-US` Voice/ASR/TTS, `@prisma` default profile, and `New Chat` room titles) while supporting instant 10-language switching in the top bar.
- **10 Wireframe Prism Loaders:** Open **Theme & Appearance** to pick from 10 pure-SVG animated wireframe prism loaders (`Orbit Dash`, `Spin & Bounce`, `Rainbow Ring`, `Shatter Burst`, `Laser Draw`, `Double Helix`, `Spectrum Beam`, `Gyro Rings`, `Pulse Glitch`, `Holo Float`).
- **Session Origin Tags & Filters:** Every chat room displays its origin badge (`web`, `web_voice`, `mobile`, `mobile_voice`, `background`, `cron`, `telegram`, `line`, `facebook`, `tui`) plus an `AI` indicator for AI-created rooms, filterable directly from the sidebar.

---

## 2. Safe Version Updates (Cloud Auto-Update & Manifest Sync)

Prisma uses a **Manifest-Based Safe Sync & Migration Updater** (`workspace_memory/.prisma_update_manifest.json`) that keeps your codebase clean across versions while **100% protecting your personal data** (`workspace_memory/`, `profiles/`, `skills/`, `config.yaml`, and any custom root scripts).

### Option 1: 1-Click Cloud Auto-Updater (Recommended)
1. Open **Settings -> Global Core -> System Update**.
2. Click **Check for Updates** (supports Google Drive and GitHub Releases feeds).
3. Click **Download & Apply Update** — a live localized progress bar tracks download, verification, pre-delete backup, and manifest sync.
4. Click **Restart Server Now** to load the new release.

### Option 2: Manual ZIP / Folder Import
1. In **Settings -> Global Core -> System Update**, upload a `prisma-my-coding-agent-opensource-vXXX.zip` package (or run `python3 run.py --update path/to/prisma-my-coding-agent-opensource-vXXX.zip`).
2. Before removing or relocating obsolete files (including pre-v295 legacy root files), Prisma automatically archives them into `workspace_memory/backups/backup_<timestamp>/_deleted/` so every update is reversible.
3. Executable permissions (`+x`) on `.sh`, `.command`, `.desktop`, and `scripts/bootstrap.py` are restored automatically.

---

## 3. Chatting with Prisma: 3 Unlimited Flows, Vision, AI Polish & Spotlight Search

### Select an Execution Flow (All Modes Have Unlimited Turns)
- **Direct (`direct`)**: Fastest single-agent mode for quick Q&A, file lookups, targeted edits, and shell commands.
- **Balanced (`balanced`)**: Recommended default for software engineering — plans cleanly, verifies with tools, creates checkpoints before risky edits, and summarizes diffs clearly.
- **Deep-Team (`deep_team`)**: Multi-role orchestration that decomposes large projects into Todo DAGs, coordinates via `workspace_memory/blackboard/`, and delegates isolated subtasks to `_internal/architect`, `_internal/coder`, and `_internal/qa_reviewer`.

### Composer & Productivity Features
- **Safe-Process Message Coalescing**: You can send follow-up instructions while Prisma is mid-task; messages queue and merge cleanly at the next safe tool boundary.
- **Pause, Resume, Stop & Approval Gates**: Pause or halt long runs anytime; toggle **Auto-Approve** or review shell/external actions interactively.
- **Multimodal Vision**: Drag-and-drop or paste screenshots, UI mockups, or photos directly into the composer (images are accounted at a fixed 512-token budget so they never blow up your context window).
- **AI Prompt Polish**: Click the **Polish** button (`/api/chat/polish`) to refine rough drafts into crisp, actionable prompts before sending.
- **Spotlight Search & Settings Search**: Open the Spotlight Search modal to fuzzy-search chats, profiles, tools, and settings with persistent search history; inside Settings, use the aligned top search bar to jump straight to any option.
- **Markdown, Code Diffs & Mermaid Auto-Heal**: Code blocks include one-click copy, and Mermaid diagrams auto-repair minor syntax issues on render.

---

## 4. Studio-Grade Real-Time Voice Mode & Universal Present Canvas

### 4.1 Enabling Gemini Live Native Voice
1. Add a valid `AIza...` Google Gemini API key in **Settings -> Providers** or **API Key Vault**.
2. Click the **Microphone / Voice Mode** icon in the top bar or composer.
3. Choose from **6 Prism 3D Voice Visualizers** (including `Crystal Wave` and `Orb Beam`) and adjust voice controls via the RemixIcon quick-control bar.

### 4.2 Studio Audio Quality & WebRTC AEC3
- When `requirements/webrtc.txt` (`aiortc`, `av`, `numpy`) is installed (auto-installed by `scripts/bootstrap.py`), Prisma routes voice through the **Python `aiortc` WebRTC Bridge** at **48kHz, 128kbps Stereo Opus** with **4-tap Catmull-Rom cubic upsampling**, a **soft-knee `tanh` limiter**, and a **5-band Studio Voice Mastering EQ**.
- **Native Browser AEC3 Barge-In**: Speak naturally to interrupt Prisma mid-sentence without speaker echo feedback.
- **Automatic Fallback**: On systems without WebRTC binaries, Prisma seamlessly uses WebSocket PCM audio with zero setup required.

### 4.3 Universal Voice Present Canvas & Parallel Background Jobs
- **Present Canvas**: Ask Prisma during a voice call to show weather, web search results, verified images (loaded safely via `/api/proxy/image`), Markdown cards, Mermaid diagrams, or 3D models — they appear live on the glassmorphic stage while you talk.
- **Parallel Voice Jobs**: Request heavy coding or research tasks by voice; Prisma dispatches them in background workers so you can keep conversing, and prompts for voice/UI approval before executing sensitive actions.

---

## 5. Stage Board, 3D File Map & SolidWorks-Style 3D CAD Studio

- **Left Stage Board**: Pin live task checklists, diagrams, previews, and activity logs side-by-side with your chat (`manage_stage_board`).
- **Iron Man Live 3D File Map**: Explore your entire repository as an interactive Three.js 3D graph. Click any node to drill down, preview source files inline, and watch real-time highlights as Prisma reads or patches files.
- **SolidWorks-Style 3D CAD & Keyframe Animation Studio**: Ask Prisma to build, modify, or animate 3D mechanical parts, architectural layouts, or product prototypes (`edit_3d_scene`). Supports PBR materials, lighting rigs, keyframe animations, and **glTF/GLB, OBJ, STL, and JSON** import/export.

---

## 6. Equal First-Class Profiles, Isolated Workspaces, Key Vault, Skills & Self-Evolution

### 6.1 Equal Profiles & Per-Profile Default Working Directories
Every profile you create (e.g., `@prisma`, `@coder`, `@researcher`, `@trader`) is an **equal first-class agent** with its own isolated sandbox under `workspace_memory/agents/<profile_id>/`:
- **Own Default Workspace (`workspace_memory/agents/<profile_id>/workspace/`)**: Automatically created whenever a profile is added. When Prisma runs inside its own install folder, any new files the agent creates (like `notes.txt`, `calculator.py`, `index.html`) are routed cleanly into that profile's `workspace/` folder instead of cluttering the root directory—even when multiple profiles run in parallel across Web and Telegram.
- **Own Config, Saved Models, Memory & Private Skills**: Each profile has its own `config.yaml`, `memory.md`, `skill_prefs.json`, `skills/`, custom wallpaper, and avatar.
- **Selective Profile Clone**: Clone a profile's model presets and private skills into a new profile *without* copying its `workspace/`, chat history, `memory.md`, or bot tokens.
- **Safe Rename & Delete**: Renaming a profile moves its entire `agents/<old>/` folder (including `workspace/`) and updates SQLite sessions, bots, and Cron jobs automatically. Deleting a profile removes `profiles/<id>.md` while keeping `agents/<id>/` intact as a safety net.
- **Group Chat Rooms**: Create multi-agent rooms where several profiles collaborate, debate, and execute tasks together.

### 6.2 Multi-Provider API Key Vault & Saved Models
- Store multiple API keys per provider in **Settings -> API Key Vault**. If one key hits a rate limit (HTTP 429) or quota cap, Prisma automatically rotates to the next healthy key and tracks cooldowns.
- Save favorite provider/model presets per profile (`saved_models`) for one-click hot-swapping from the top bar or via `switch_model`.

### 6.3 2-Layer Skills & Claude Code Skill Importer
- **Global Base Skills (`skills/`)** are available to all profiles; **Private Skills (`agents/<id>/skills/`)** belong exclusively to one profile.
- Open **Skills Studio** (or use `manage_skill`) to create, edit, toggle, copy skills between profiles, or import external **Claude Code `SKILL.md`** playbooks directly.

### 6.4 3-Mode Self-Evolution
Configure under **Settings -> Evolution**:
- **`off`**: Persona and skills remain static.
- **`prompt`**: Prisma proposes verified lessons and persona refinements (`auto_improve_profile`) with automatic `.bak` backups for your approval.
- **`auto`**: Prisma autonomously logs verified fixes and preferences into `memory.md` and `SKILL.md`.

---

## 7. 5-Tier Memory Pyramid (`L0–L4`) & Pinned ★ Anchors

Open the **Memory Pyramid Inspector** from the top bar to view or manage all 5 memory layers:
- **L0 (Active Window):** Live verbatim conversation turns.
- **L1 (Topic Cards):** Compact summaries of finished topics (auto-compacted or curated on demand via **Compact Now**).
- **L2 (Virtual RAM Scratchpad):** Ephemeral working notes for active subtasks, flushed automatically when done.
- **L3 (Knowledge Graph & ★ Anchors):** Long-term entities, architectural decisions, and permanent pinned milestones (`pin_memory_anchor`).
- **L4 (SQLite WAL Archive):** Full searchable history across all sessions and bot channels (`recall_chat_history`, `search_sessions_history`).

---

## 8. Mobile-First PWA, Quiet UX & 10-Locale i18n

- **Install as an App (PWA):** On Android Chrome or iOS Safari, tap **Add to Home Screen** to run Prisma full-screen with its unified `/sw.js` Service Worker (zero sticky notification badges).
- **Native Mobile Settings & Chat Ergonomics:** Mobile Settings uses a clean native flat list with hairline bottom dividers and edge-to-edge detail panes. Chat message actions (`Copy`, `Read Aloud`, `Regenerate`, `Edit`) stay on a single compact row, and follow-up suggestion chips swipe smoothly left-to-right.
- **Beginner-Friendly Quick Voice Settings:** Tap the gear icon in Voice Mode to adjust the 4 everyday settings (`Voice Style`, `Primary Language`, `Visualizer Style`, `Speaker Boost`); expand **Advanced Audio & Echo Control** only when tuning AEC3, Software AEC, or microphone/speaker delays.
- **Cross-Language Settings Search:** Search Settings using keywords like `voice`, `model`, `backup`, or `security` regardless of which UI language is active.
- **Native Back Gesture (`PrismaBackNav`):** Pressing Back on Android smoothly closes open modals, lightboxes, and drawers step-by-step.
- **Quiet UX:** Routine background status updates are filtered out by the Smart Toast Filter; OS desktop notifications remain off unless you explicitly opt in.
- **10 Languages + Full Arabic RTL:** Switch instantly between **Thai (`th`), English (`en`), Japanese (`ja`), Chinese (`zh`), Korean (`ko`), Vietnamese (`vi`), Spanish (`es`), French (`fr`), German (`de`), and Arabic (`ar`, with full Right-to-Left layout mirroring and isolated `@profile` badges)**.

---

## 9. Multi-Profile Bots, AI Cron Jobs, Tunnel Hub & Selectable Auto-Start

### 9.1 Multi-Profile Telegram, LINE & Facebook Messenger
- Bind **multiple Telegram bots simultaneously** (Hermes-style), each linked to a distinct Prisma profile, workspace, and model. Supports both Polling and Webhook modes, inline approval buttons, voice notes, images, and `/` slash commands.
- Configure **LINE** and **Facebook Messenger** webhooks in **Settings -> Channels** (or via `manage_channel`).

### 9.2 Per-Profile AI Cron Jobs
- Schedule recurring autonomous agent tasks per profile in **Settings -> AI Cron** (or via `manage_cron`), with run history and manual "Run Now" triggers.

### 9.3 Universal Tunnel & Reverse Proxy Hub + Tunnel Auto-Reconnect Watchdog
- Run `python3 tunnel_hub.py` (port `:8000`) as a standalone zero-downtime gateway, or use the built-in Cloudflare Tunnel manager in **Settings -> Tunnel**.
- The **Tunnel Auto-Reconnect Watchdog** (`Prisma-TunnelWatchdog`) continuously monitors tunnel health, reconnects automatically on drops, and rebinds Telegram/LINE/Facebook webhooks whenever the public URL changes.

### 9.4 Selectable Auto-Start
- Configure **Selectable Auto-Start** in **Settings -> Auto-Start** (or via `manage_autostart`) to choose exactly which subsystems launch on startup (Telegram bots, AI Cron, Hot-Reload, Tunnel) and whether Prisma registers as an **OS Boot Service** (`systemd` on Linux, `LaunchAgent` on macOS, Startup shortcut on Windows).

---

## 10. Online Hot Backup, Restore & Security

- **Online SQLite Hot Backup:** In **Settings -> Operations / Backup**, click **Create Backup** to snapshot `config.yaml`, `profiles/`, `skills/`, and `workspace_memory/*.db` live (without stopping Prisma) with **SHA-256 checksum verification** and one-click restore.
- **Security Controls:** Enable Web UI login protection (HMAC cookie + CSRF), issue revocable Multi-Device JWTs for Flutter/mobile clients, encrypt credentials in `SecretVault`, scrub PII (PDPA-aligned), and set per-day/month token budget guardrails.

---

### 10.1 Customizing Prompt Templates (`prompts/`)
- Editable Markdown prompt guidelines live in `prompts/` (`action_first_directive.md`, `voice_live_guidelines.md`, `chat_polish_guidelines.md`, `system_local_host_access.md`). Edit them directly to tune Prisma's behavioral rules without touching Python source files.

---

## 11. Troubleshooting & FAQ

- **WebRTC Voice falls back to WebSocket PCM:** Run `python3 scripts/bootstrap.py --doctor` or install `pip install --prefer-binary -r requirements/webrtc.txt`. Prisma works normally in WebSocket mode even without WebRTC binaries.
- **Port `8080` is already in use:** Launch with `python3 run.py --port 8081` or stop the previous instance.
- **API Rate Limits (HTTP 429):** Add secondary API keys in **Settings -> API Key Vault** for automatic rotation and cooldown tracking.
- **Where are files created by my agent stored?** When running inside Prisma's own folder, new files are automatically saved in `workspace_memory/agents/<profile_id>/workspace/`. When running inside an external project repository, files are created directly in that project workspace.
- **How do I verify everything is healthy after an update?** Run `python3 scripts/quality_gate.py` (7-stage verification) or `python3 run.py --test`.
