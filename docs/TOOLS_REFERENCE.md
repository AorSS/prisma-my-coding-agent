# Complete Tools & Commands Reference — Prisma (`prisma-my-coding-agent-opensource` `v1.0.0-alpha`)

Verified 1-to-1 catalog of all **63 Chat Tools**, **18 Real-Time Voice Live Tools**, **Telegram Slash Commands**, **Web UI Controls**, and **CLI Flags** available in **Prisma `v1.0.0-alpha`**.

---

## 1. Filesystem, Code Search & Shell Tools (11 Tools)

| Tool Name | Purpose & Behavior |
|---|---|
| `read_file_range` | Read a specific 1-indexed line range of a file (default 1–400, max 600 lines); auto-resolves per-profile `workspace/` paths when running inside Prisma's root |
| `create_file` | Create a new file (fails safely if file already exists); auto-routes bare relative paths into `workspace_memory/agents/<profile_id>/workspace/` inside Prisma's root |
| `patch_file` | Surgically replace an exact unique `search_block` with `replace_block` |
| `delete_path` | Delete a file or directory within permitted workspace boundaries |
| `move_or_copy_path` | Move, rename, or copy a file or directory |
| `list_directory` | List files and folders (relative or absolute paths, optional recursion) |
| `find_files` | Case-insensitive filename/glob search (e.g., `*.py`, `config*`) |
| `search_code` | Search literal text or regex across the workspace or a target path |
| `get_repo_map` | Read `workspace_memory/repo_map.md` (Directory Tree + Code Skeleton) |
| `import_file` | Import a local file/folder or download an `http(s)://` URL into the workspace |
| `run_shell` | Execute shell commands (`pytest`, linters, `git diff`, builds) with interactive safety confirmation |

---

## 2. Live Web Search, Images & Weather Tools (4 Tools)

| Tool Name | Purpose & Behavior |
|---|---|
| `web_search` | Live web search (DuckDuckGo / Tavily / SearXNG) for docs, errors, and current facts |
| `web_fetch` | Fetch a webpage URL and extract clean readable text (token-economy bounded) |
| `search_images` | Search verified external image URLs (photos, posters, products, places) via DuckDuckGo |
| `get_weather` | Live weather and 3-day forecast for any world city or localized subdistrict/district/province |

---

## 3. Stage Board & 3D CAD Studio Tools (2 Tools)

| Tool Name | Purpose & Behavior |
|---|---|
| `manage_stage_board` | Control the session-bound Left Stage Board and Iron Man Live 3D File Map |
| `edit_3d_scene` | SolidWorks-style incremental 3D CAD & Keyframe Animation Studio (primitives, groups, PBR materials, lighting, animations, glTF/OBJ/STL) |

---

## 4. 5-Tier Memory Pyramid, Virtual RAM & Knowledge Graph Tools (11 Tools)

| Tool Name | Purpose & Behavior |
|---|---|
| `manage_memory` | Inspect status, read, write, append, compact, or search across L1/L2/L3 memory |
| `curate_memory_pyramid` | Curate the 5-tier Memory Pyramid: close finished topics into L1 cards or refine summaries |
| `update_memory` | Update `project_rules.md` or `session_summary.md` in `workspace_memory/` |
| `pin_memory_anchor` | Pin a permanent `★ Anchor Memory` milestone, decision, or rule |
| `unpin_memory_anchor` | Remove an outdated Anchor Memory by `anchor_id` (e.g., `ANC-1A2B3C`) |
| `write_scratchpad` | Stage intermediate analysis, diffs, or retry hypotheses in L2 Virtual RAM |
| `read_scratchpad` | Read the active subtask's L2 Virtual RAM scratchpad |
| `flush_virtual_ram` | Hard-flush ephemeral L2 Virtual RAM immediately |
| `upsert_knowledge_node` | Idempotently store a persistent L3 Knowledge Graph node (module, decision, quirk, blocker) |
| `query_knowledge_graph` | Query persistent L3 Knowledge Graph nodes by entity, type, or keyword |
| `recall_chat_history` | Search or drill down into the permanent L4 SQLite WAL archive (verbatim messages & cards) |

---

## 5. Profiles, 2-Layer Skills, Inter-Agent Bus & AI Cron Tools (8 Tools)

| Tool Name | Purpose & Behavior |
|---|---|
| `list_agents` | List all equal first-class agent profiles with their isolated folders and default workspaces |
| `manage_profile` | List, read, create, update, delete, or switch isolated agent profiles |
| `talk_to_agent` | Send a message to another isolated agent profile via `AgentBus` and receive its reply |
| `list_skills` | List all enabled global and private Markdown skills |
| `load_skill` | Load full `SKILL.md` instructions for a specific skill |
| `manage_skill` | Full skill lifecycle: `list`, `read`, `create`, `update`, `delete`, `enable`, `disable`, `use`, `copy`, or `import_skill` (Claude Code compatible) |
| `record_lesson` | Record a verified bug fix, workflow rule, or user preference for self-improvement |
| `auto_improve_profile` | Safely append a verified rule to `profiles/<role>.md` (creates automatic `.bak` backup) |

---

## 6. Todo DAG, Sub-Agent Delegation, Roadmap & Checkpoint Tools (11 Tools)

| Tool Name | Purpose & Behavior |
|---|---|
| `add_tasks` | Add structured tasks with dependencies into `todo_list.json` and auto-render `task_plan.md` |
| `get_next_task` | Retrieve the next runnable pending task whose dependencies are satisfied |
| `update_task` | Update task status (`pending`, `in_progress`, `in_review`, `blocked`, `done`) |
| `replan_task` | Split a complex task into smaller subtasks and rewire dependencies |
| `run_background_todo_loop` | Execute the autonomous Todo Auto-Loop (supports live web search/fetch inside sub-agents) |
| `delegate_task` | Delegate an isolated subtask to internal roles (`architect`, `coder`, `qa_reviewer`) |
| `create_roadmap` | Write or update `workspace_memory/roadmap.md` |
| `update_blackboard` | Write or update a Markdown handoff file in `workspace_memory/blackboard/` |
| `create_checkpoint` | Layer-2 file snapshot before mutating code for safe rollback |
| `list_checkpoints` | List all saved workspace checkpoints |
| `rollback_checkpoint` | Roll back workspace files to a specific or latest clean checkpoint |

---

## 7. History, Config, Channels, Tunnel, Cron, MCP & Auto-Start Tools (16 Tools)

| Tool Name | Purpose & Behavior |
|---|---|
| `manage_session` | Manage persistent sessions (`list`, `new`, `resume`, `save`) |
| `list_sessions_history` | List past sessions across Web, TUI, and external bot channels (Telegram/LINE/Facebook/Cron) |
| `read_session_history` | Read recent messages from any past session by `session_id` without switching active context |
| `search_sessions_history` | Full-text search across all past sessions and bot channels |
| `get_system_status` | Inspect active profile, models, translators, RAM, tokens, sessions, skills, MCP, and bots |
| `read_system_logs` | Read Audit logs, Shell execution logs, and QA verification logs |
| `cleanup_ram` | Trigger Python garbage collection and optional L1 context compaction to free RAM |
| `switch_model` | Hot-swap an agent role or profile's LLM provider and model |
| `manage_config` | Full Web-UI parity config tool: read or live-update flows, providers, saved models, and limits |
| `update_config_value` | Safely update a specific setting in `config.yaml` and apply live |
| `manage_channel` | Manage external bot channels (multi-profile Telegram, LINE, Facebook, Custom) |
| `telegram_action` | Direct Telegram bot control: inspect/update bot display name, description, commands, and chats |
| `manage_cron` | Create, list, enable, disable, delete, run, or inspect history of Per-Profile AI Cron Jobs |
| `manage_mcp` | Manage external MCP servers (`list`, `add`, `enable`, `disable`, `sync`) |
| `manage_tunnel` | Manage Universal Tunnel & Reverse Proxy Hub (Built-in + Standalone `tunnel_hub.py`, `check_ports`) |
| `manage_autostart` | Configure Selectable Auto-Start toggles (In-App subsystems & OS Boot services) |

---

## 8. Real-Time Voice Live Tools (17 Tools)

Available natively during Gemini Live / WebRTC voice conversations via `/api/voice/tool-exec`:
1. `present_visual_card` — Display rich Markdown cards, summaries, or checklists on the Present Canvas
2. `present_code_diff` — Render syntax-highlighted code snippets or diffs on stage
3. `present_mermaid_diagram` — Render flowcharts, sequence diagrams, or architecture graphs live
4. `present_image` — Display verified images safely via `/api/proxy/image`
5. `present_weather` — Show live weather & 3-day forecast cards
6. `voice_web_search` — Low-latency live web search while speaking
7. `voice_search_images` — Find and present real photos/diagrams during voice chat
8. `voice_read_file` — Inspect workspace source files on demand
9. `voice_search_code` — Search project files or symbols by voice
10. `voice_list_files` — Browse repository directories by voice
11. `voice_recall_memory` — Query L1–L4 memory, Knowledge Graph, or past sessions
12. `voice_pin_anchor` — Pin an important spoken decision as a permanent `★ Anchor Memory`
13. `voice_dispatch_job` — Dispatch heavy coding/shell/research tasks to a non-blocking background worker
14. `voice_job_status` — Check progress or results of running background voice jobs
15. `voice_edit_3d_scene` — Build or modify 3D CAD models & animations by voice
16. `voice_stage_board` — Update the Left Stage Board or 3D File Map by voice
17. `voice_system_status` — Report active profile, model, RAM, tunnel, and bot health

---

## 9. Telegram Slash Commands (`/`)

Supported across every bound Telegram bot profile:
- `/start` — Greet user and display active profile & quick help
- `/help` — Show all available commands
- `/status` — Show active profile, model, flow mode, token usage, and bot health
- `/new` — Start a fresh conversation session for this bot's profile
- `/sessions` — List recent sessions for this profile
- `/flow <direct|balanced|deep_team>` — Switch execution flow mode live
- `/model <preset_or_id>` — Hot-swap model from `saved_models` or explicit model ID
- `/compact` — Trigger immediate L1 context compaction
- `/stop` — Cancel an in-progress run immediately
- `/approve` / `/deny` — Respond to pending interactive shell/external action approvals (also available via inline buttons)

---

## 10. CLI Flags (`run.py` & `scripts/bootstrap.py`)

```bash
# run.py
--web                 Start Web UI server (default)
--host <addr>         Bind host address (default: 127.0.0.1; use 0.0.0.0 for LAN)
--port <num>          Bind HTTP port (default: 8080)
--tui                 Start Textual Terminal UI
--api-only            Start headless Core API v1 server (no browser auto-open)
--setup               Run interactive CLI setup wizard
--update <path>       Apply safe Manifest-Sync update from a ZIP file or extracted folder
--test                Run the automated unittest suite
--config <path>       Specify an alternate config.yaml path

# scripts/bootstrap.py
--doctor              Run Preflight Doctor environment & dependency diagnostics only
--skip-webrtc         Skip optional WebRTC (aiortc/av/numpy) installation
--no-launch           Provision .venv and dependencies without launching Prisma
```
