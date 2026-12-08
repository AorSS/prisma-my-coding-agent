# Phase 3 Detailed Implementation Plan: Prisma MCP Server

> **Status**: Detailed Pre-Implementation Plan (No Production Code Written Yet)
> **Parent Blueprint**: [ROADMAP_NEXT_GEN_BLUEPRINT.md](./ROADMAP_NEXT_GEN_BLUEPRINT.md)
> **Target Baseline**: `v1.0.0-alpha+`

---

## 1. Design Philosophy & Curated Brain Surface

External MCP hosts (Cursor, Claude Desktop, Windsurf, VS Code) already have their own local file-editing and terminal tools. Exposing all 60+ Prisma internal tools over MCP would bloat the external client's context window and widen the host attack surface.

Instead, `src/mcp/mcp_server.py` exposes **Prisma's unique shared brain** as a curated, RBAC-scoped MCP toolset:
- **Memory & Context**: 5-Tier Memory Pyramid (`L0-L4`), Knowledge Graph, and Per-Room Project Prompts.
- **Skills**: Progressive-disclosure Skills Library (`skills/*/SKILL.md` + profile skills).
- **Delegation & Channels**: Multi-profile AI delegation (`@prisma`, custom profiles) and Telegram notifications/messaging.

---

## 2. Step-by-Step Implementation Plan

### Step 3A: Core JSON-RPC 2.0 MCP Handler (`src/mcp/mcp_server.py`)
- Implement a transport-agnostic `PrismaMCPServer` class speaking JSON-RPC `2.0` (`protocolVersion: "2024-11-05"`, matching `src/mcp/mcp_client.py`):
  - `initialize`: Return `serverInfo` (`name: "prisma-mcp-server"`, `version`), `protocolVersion`, and `capabilities` (`{"tools": {"listChanged": false}, "resources": {"listChanged": false}}`).
  - `notifications/initialized` & `ping`: Acknowledge cleanly (`{}` for `ping`; no response for notifications).
  - `tools/list`: Return JSON Schema definitions filtered by the caller's RBAC scope.
  - `tools/call`: Validate arguments, enforce RBAC scope, execute inside `profile_context(profile_id)`, and return standard MCP envelope:
    ```json
    {"content": [{"type": "text", "text": "..."}], "isError": false}
    ```
  - `resources/list` & `resources/read` (optional read-only URIs): Expose `prisma://room/<sid>/prompt` and `prisma://skills/<name>`.

### Step 3B: Curated Tool Surface & RBAC Scopes
| Scope | Exposed MCP Tools | Purpose |
|---|---|---|
| `read_only` | `prisma_recall_memory`, `prisma_query_graph`, `prisma_get_room_prompt`, `prisma_list_skills`, `prisma_read_skill` | Safe cross-session recall, graph lookup, and skill reading for any IDE. |
| `memory_write` | All `read_only` + `prisma_update_room_prompt`, `prisma_save_memory` | Allow external agents to update Room Project Prompt `.md` and persist learnings. |
| `full` | All `memory_write` + `prisma_ask_profile`, `prisma_send_telegram` | Delegate tasks to a specific Prisma profile or send Telegram updates. |

- **Default Security Rule**: Host-destructive tools (`run_shell`, `delete_path`, `desktop_control`) are **excluded** by default and only exposed if explicitly enabled via `mcp_server.allow_shell: true` in `config.yaml`.

### Step 3C: Stdio Transport (`python3 run.py --mcp-server`)
- Add `--mcp-server` and `--mcp-profile <profile_id>` flags to `run.py` (alongside `--api-only`, `--web`, `--tui`).
- Read newline-delimited JSON-RPC 2.0 requests from `sys.stdin` and write single-line JSON responses to the real `sys.stdout` (flushed immediately).
- **Stdout Isolation Guard (Critical)**: Before initializing `Orchestrator` or `MemoryManager`, save `_rpc_out = sys.stdout` and redirect `sys.stdout = sys.stderr` plus route all Python `logging` handlers to `sys.stderr`. This guarantees startup banners or debug `print()` calls never corrupt the JSON-RPC stream.

### Step 3D: Streamable HTTP Transport (`POST /mcp`)
- Mount `POST /mcp` (and `GET /mcp` SSE / health if needed) on Prisma's HTTP/ASGI server (`src/web/routes/`).
- Authenticate every request using **Core API v1 Bearer / `X-API-Key`** (`src/web/core_api.py`), mapping the key's role/scope (`read_only` / `memory_write` / `full`) directly to `PrismaMCPServer.handle_request(payload, scope=...)`.
- Enforce sliding-window rate limiting and return HTTP `401`/`403` cleanly when unauthenticated or out-of-scope.

### Step 3E: Settings UI & One-Click Client Config Generator
- Add a **"Prisma MCP Server"** section in Settings -> MCP tab:
  - Toggle to enable/disable `POST /mcp` HTTP endpoint.
  - Default profile & max RBAC scope selector.
  - One-click copyable JSON snippets for `claude_desktop_config.json`, `.cursor/mcp.json`, and VS Code (both local `stdio` command and remote `http` + Bearer header).

### Step 3F: Audit Logging & Recursion Guard
- Record every external `tools/call` (timestamp, transport `stdio|http`, key label, tool name, profile, status, duration ms) into Prisma's Layer 6 audit log.
- Attach a depth/origin guard (`_mcp_call_depth`) when executing `prisma_ask_profile` so an external MCP call cannot trigger an unbounded MCP loop back into itself.

---

## 3. Potential Problems & Mitigation Matrix

| # | Potential Problem | Root Cause | Mitigation & Design Solution |
|---|---|---|---|
| 1 | **Corrupted Stdio JSON-RPC Stream** | Startup banners, `print()`, or `logging` write non-JSON text to `stdout` during `--mcp-server`. | Capture `_rpc_out = sys.stdout` at entrypoint, redirect `sys.stdout = sys.stderr` and all `logging` streams to `sys.stderr` before importing heavy modules. |
| 2 | **SQLite Lock Contention (Web + Stdio)** | User runs Prisma Web server (`:8765`) AND Cursor launches a separate `python3 run.py --mcp-server` process touching the same SQLite DB. | Rely on Prisma's existing SQLite **WAL mode** + `busy_timeout`, AND recommend HTTP `POST /mcp` in the UI config generator whenever the Prisma Web server is already running. |
| 3 | **Unauthenticated Remote Exposure via Tunnel** | User exposes Prisma via Cloudflare Tunnel (`tunnel_hub.py`) and leaves `POST /mcp` open. | Require Core API v1 Bearer / `X-API-Key` on `POST /mcp` at all times (never allow anonymous `/mcp` access), even on localhost unless explicitly configured. |
| 4 | **External Client Context Window Bloat** | Returning huge Memory Pyramid dumps or 50+ tool schemas slows down Cursor/Claude Desktop. | Curate strictly 5-9 high-value tools, cap `prisma_recall_memory` results (e.g., top `k=5` concise snippets, max ~4,000 chars), and support `summary` mode. |
| 5 | **Prompt Injection / Scope Escalation** | Untrusted external input tricks `prisma_ask_profile` into running shell commands. | Enforce RBAC scopes per API key; default `--mcp-server` to `memory_write` unless `full` is explicitly granted; keep `run_shell`/`desktop_control` off MCP by default. |
| 6 | **Windows CRLF / Buffering Deadlocks** | Python `stdin`/`stdout` buffering or `\r\n` line endings stall MCP handshakes on Windows. | Open `sys.stdin`/`sys.stdout` in UTF-8 with `line_buffering=True` (`PYTHONUNBUFFERED=1`), strip `\r\n`, and `flush()` after every JSON-RPC line. |

---

## 4. Verification & CI Compliance Plan

1. **Unit & Contract Tests (`tests/test_mcp_server.py`)**:
   - JSON-RPC 2.0 `initialize`, `ping`, `tools/list`, `tools/call`, and unknown-method error (`-32601`).
   - RBAC scope enforcement (`read_only` blocks `prisma_update_room_prompt` and `prisma_ask_profile`).
   - Stdio transport test verifying zero non-JSON bytes leak to `stdout` even when internal loggers emit warnings.
   - HTTP `POST /mcp` contract test verifying `401` without Bearer key and `200` with valid Core API v1 key.
2. **CI Quality Gate (`python3 scripts/quality_gate.py`)**:
   - Pure English in `docs/` and `skills/`.
   - Silent-except count strictly `<= 135`.
   - Zero `'gemini-2.5'` references in `src/`.
