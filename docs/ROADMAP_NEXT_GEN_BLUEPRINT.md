# Prisma Next-Generation Engineering Roadmap & Blueprint

> **Status**: Planned Architecture Blueprint (Pre-Implementation)
> **Target Baseline**: `v1.0.0-alpha+`
> **Priority Order**: Phase 1 (Hardest) -> Phase 2 (Medium) -> Phase 3 (Easiest)

This document defines the exact architecture, module boundaries, token-saving contracts, and safety guardrails for Prisma's next three major capabilities so implementation stays modular, verifiable, and aligned with the existing ReAct, Memory Pyramid, WebRTC, and Core API v1 systems.

---

## Phase 1: Remote Desktop Control & Computer Use (Highest Complexity)

> **Detailed Step-by-Step Plan & Risk Matrix**: [PHASE1_REMOTE_DESKTOP_PLAN.md](./PHASE1_REMOTE_DESKTOP_PLAN.md)

### 1.1 Goals
1. **Autonomous AI Computer Use**: Enable Prisma's ReAct loop to inspect the live desktop, execute batched mouse/keyboard actions, and verify visual results iteratively.
2. **Low-Latency Remote Viewing (Optional Stream)**: Extend Prisma's existing `aiortc` WebRTC bridge with a `ScreenVideoTrack` so users can watch or take over the desktop live inside the Stage panel.
3. **Strict Safety & Token Discipline**: Prevent runaway clicking, protect sensitive actions via `ExecutionController`, and keep Vision token usage flat across long multi-step runs.

### 1.2 Execution Architecture (`See -> Batch Act -> Verify`)
```
User Request
   │
   ▼
BaseAgent ReAct Loop (src/agents/base_agent_parts/react_loop.py)
   ├─ 1. See: `desktop_control(action="screenshot")`
   │      └─ Downscale to 1280x720 + draw current cursor crosshair + optional 0..1000 grid
   ├─ 2. Think & Batch Act: `desktop_control(action="batch", steps=[click, type, hotkey])`
   │      └─ ExecutionController Kill Switch + Approval Gate check before input injection
   └─ 3. Verify: Auto-capture post-action screenshot (after short settle delay + diff check)
          └─ Sliding Image Window prunes screenshots older than latest 1-2 turns
          └─ Work Scratchpad retains compact text receipts (`Step N: clicked (x,y) -> ok`)
```

### 1.3 Planned Modules & Contracts
| Component | Target File | Responsibilities |
|---|---|---|
| **Desktop Tool** | `src/tools/desktop_tools.py` | Register `desktop_control` (`screenshot`, `click`, `double_click`, `right_click`, `move`, `drag`, `type`, `hotkey`, `scroll`, `batch`). Normalize coordinates on a `0..1000` scale so resolution changes never break targeting. |
| **OS Input/Capture Adapter** | `src/tools/desktop_os_adapter.py` | Auto-detect OS & display server: `mss` + `pyautogui`/`pynput` (X11/Windows/macOS), `grim` + `ydotool` (Linux Wayland). Fail clearly with actionable permission/display diagnostics when headless. |
| **Vision Token Guard** | `src/agents/base_agent_parts/react_loop.py` | Keep at most 1-2 recent desktop screenshots in `l1_messages` while preserving text action receipts in `Work Scratchpad`. |
| **Safety & Kill Switch** | `src/agents/execution_controller.py` | Add desktop approval gates (passwords, destructive hotkeys, non-whitelisted apps) and instant Kill Switch (`POST /api/execution/stop` + corner failsafe / hotkey). |
| **WebRTC Screen Stream** | `src/web/webrtc_voice_bridge.py` | Optional `ScreenVideoTrack` using H.264/VP8 delta frames over the existing `aiortc` peer connection for Stage live viewing. |
| **Operational Skill** | `skills/desktop_computer_use/SKILL.md` | Instruct AI to prefer `run_shell`/CLI over GUI when possible, use `batch` actions to reduce LLM round-trips, use keyboard shortcuts (`Ctrl+L`, `Alt+Tab`), and stop/re-plan if two consecutive screenshots show zero change. |

### 1.4 Verification Plan
- Unit tests mocking OS capture/input adapters for coordinate normalization (`0..1000` -> pixels), batch execution, Kill Switch abort, and sliding-window screenshot pruning.
- Pre-flight doctor check reporting `DISPLAY`/`WAYLAND_DISPLAY` and macOS/Linux permissions cleanly.

---

## Phase 2: Incremental 3D CAD Upgrade & Token-Saver (Medium Complexity)

> **Detailed Step-by-Step Plan & Risk Matrix**: [PHASE2_3D_CAD_PLAN.md](./PHASE2_3D_CAD_PLAN.md)

### 2.1 Goals
1. Upgrade `edit_3d_scene` (`src/tools/stage_tools.py`) so AI can **incrementally refine and extend** existing 3D CAD models without misaligning parts or wasting tokens on full JSON dumps.
2. Integrate seamlessly with Prisma's existing `Work Scratchpad` and `stage_scenes` SQLite persistence.

### 2.2 Planned Enhancements
| Feature | Target File | Design |
|---|---|---|
| **Compact Scene Manifest** | `src/tools/stage_tools.py` | Upgrade `get_scene(summary=True)` to return 1 compact line per part (`id | label | parent | type | pos | bbox_min..bbox_max | material`), omitting heavy `keyframes` and `lathe`/`extrude` point arrays (~70-85% token reduction). |
| **World Bounding Box (`bbox`)** | `src/tools/stage_tools.py` | Compute `bbox_min` and `bbox_max` per part (accounting for `parent` transforms) so new parts attach flush without floating or clipping. |
| **Lazy Drill-Down (`get_part`)** | `src/tools/stage_tools.py` | Add `action="get_part"` to inspect the full JSON geometry/keyframes of a single `part_id` on demand. |
| **Symmetry (`clone_part`)** | `src/tools/stage_tools.py` | Add `action="clone_part"` (`source_id`, `new_id`, `mirror_axis="x"|"y"|"z"`) so symmetric limbs/wheels/wings require 1 tool call instead of duplicating JSON. |
| **On-Demand Visual QA** | `src/web/static/js/engine/stage-3d-scene-io.js` | Capture PNG snapshot from `#prismaModel3DCanvas` only when requested for final visual QA rather than every edit step. |
| **CAD Workflow Skill** | `skills/3d_cad_upgrade/SKILL.md` | Enforce `get_scene(summary=True)` -> `get_part` -> `add_parts`/`update_part`/`clone_part` -> QA check; forbid `action="create"` overwrites when upgrading an existing model. |

---

## Phase 3: Prisma MCP Server (Lowest Complexity)

> **Detailed Step-by-Step Plan & Risk Matrix**: [PHASE3_MCP_SERVER_PLAN.md](./PHASE3_MCP_SERVER_PLAN.md)

### 3.1 Goals
Expose Prisma's unique capabilities (Memory Pyramid, Knowledge Graph, Per-Room Project Prompts, Skills, Multi-Profile Delegation, and Telegram) as a standard **MCP Server** so external clients (Cursor, Claude Desktop, Windsurf, VS Code) can use Prisma as a shared brain.

### 3.2 Dual Transport & Security Architecture
1. **Streamable HTTP (`POST /mcp`)**: Mounted on Prisma's existing HTTP/ASGI server, authenticated via **Core API v1 Bearer Keys** and RBAC scopes (`read_only`, `memory_only`, `full`).
2. **Stdio (`python3 run.py --mcp-server`)**: Local JSON-RPC 2.0 transport (`initialize`, `tools/list`, `tools/call`) for zero-port integration in `claude_desktop_config.json` and IDE configs.

### 3.3 Curated High-Value Tool Surface
To avoid bloating external client context windows or exposing dangerous host tools by default, `src/mcp/mcp_server.py` exposes a curated set:
- **Memory & Context**: `prisma_recall_memory`, `prisma_query_graph`, `prisma_get_room_prompt`, `prisma_update_room_prompt`
- **Skills**: `prisma_list_skills`, `prisma_read_skill`
- **Delegation & Channels**: `prisma_ask_profile`, `prisma_send_telegram`
- *(Host-destructive tools such as `run_shell` and `delete_path` remain disabled by default unless explicitly opted in via `mcp_server.allow_shell: true`.)*
