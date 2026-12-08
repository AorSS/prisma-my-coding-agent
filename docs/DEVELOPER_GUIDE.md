# Developer & Extensibility Guide — Prisma (`prisma-my-coding-agent-opensource` `v1.0.0-alpha`)

This guide is for developers extending **Prisma (`prisma-my-coding-agent-opensource` `v1.0.0-alpha`)** with drop-in Python plugins, lifecycle hooks, custom skills, MCP tool servers, custom chat tools, or external applications built on **Core API v1** and the generated **TypeScript / Dart SDKs**.

---

## 1. Drop-In Python Plugins & Lifecycle Hooks (`src/extensibility.py`)

Prisma's `PluginManager` automatically discovers and loads drop-in Python modules placed under `plugins/*.py` (files prefixed with `_` are ignored) whenever the `plugin_autoload` feature flag is enabled.

### Minimal Plugin Example (`plugins/hello_audit.py`)
Every plugin exposes a single `register(hooks, router=None)` entrypoint:

```python
"""Example Prisma drop-in plugin: logs custom hook events and registers an API route."""

from __future__ import annotations
from typing import Any


def register(hooks: Any, router: Any = None) -> None:
    def on_turn_complete(payload: dict[str, Any]) -> None:
        profile = payload.get("profile_id", "prisma")
        print(f"[hello_audit] Turn completed for profile={profile}")

    hooks.register("chat.turn_complete", on_turn_complete)

    if router is not None and hasattr(router, "get"):
        @router.get("/api/plugins/hello")
        def hello_handler(_req: Any) -> dict[str, Any]:
            return {"ok": True, "plugin": "hello_audit"}
```

### Runtime Feature Flags (`FeatureFlags`)
Toggle core subsystems without editing source code using environment variables (`PRISMA_FF_<FLAG>=0|1`):

| Environment Variable | Default | Controls |
|---|---|---|
| `PRISMA_FF_RATE_LIMITING` | `1` | Sliding-window HTTP 429 rate limiter |
| `PRISMA_FF_CLOUD_AUTO_UPDATE` | `1` | Cloud Auto-Updater endpoints & UI |
| `PRISMA_FF_VOICE_MODE` | `1` | Gemini Live & WebRTC Voice endpoints |
| `PRISMA_FF_STAGE_3D` | `1` | 3D File Map & 3D CAD Studio stage |
| `PRISMA_FF_PLUGIN_AUTOLOAD` | `1` | Automatic discovery of `plugins/*.py` |
| `PRISMA_FF_REACT_SPA_SERVING` | `1` | Serving compiled `frontend/dist/` assets |

---

## 2. Authoring 2-Layer Skills (Global, Private & Claude Code Compatible)

Skills are lightweight Markdown playbooks stored in:
- **Global Base Skills:** `skills/<skill_name>/SKILL.md` (available to all profiles)
- **Profile-Private Skills:** `workspace_memory/agents/<profile_id>/skills/<skill_name>/SKILL.md` (scoped to one profile)

```markdown
---
name: release_checklist
description: Pre-release verification checklist for Python & Web apps
enabled: true
allowed_roles:
  - orchestrator
  - coder
  - qa_reviewer
tags:
  - release
  - qa
---

# Skill: Release Checklist

1. Run `python3 scripts/quality_gate.py` and confirm 7/7 gates pass.
2. Verify `.gitignore` excludes `config.yaml`, `.env`, and `workspace_memory/`.
3. Update `CHANGELOG.md` and `pyproject.toml` version numbers cleanly.
```

> **Tip:** You can also import external **Claude Code `SKILL.md`** packages (including bundled `scripts/`) via **Settings -> Skills Studio -> Import** or `manage_skill(action="import_skill")`. Prisma automatically adapts tool names (`Read`/`Edit`/`Bash`).

---

## 3. Integrating External Tool Servers via MCP (`src/mcp/mcp_client.py`)

Connect any Model Context Protocol (MCP) server over stdio or SSE without modifying Prisma's Python code:
1. Add your server in **Settings -> MCP Servers** (or call `manage_mcp(action="add", ...)`).
2. Click **Sync MCP Tools** (`POST /api/mcp/sync`).
3. Discovered MCP tools become immediately callable in both Chat Mode and Gemini Live Voice Mode.

---

## 4. Building External Apps with Core API v1 & Real-Time SSE

Run Prisma in headless API mode for mobile apps, custom web portals, Slack/Discord bridges, or CI bots:

```bash
python3 run.py --api-only --host 0.0.0.0 --port 8080
```

Interactive OpenAPI 3.1 documentation is live at **`http://127.0.0.1:8080/api/v1/docs`**.

### Authentication Options
- **API Keys (Server-to-Server / Scripts):** Generate a key via `POST /api/core/keys` and pass `Authorization: Bearer <api_key>` or `X-API-Key: <api_key>`.
- **Multi-Device JWT + Refresh Rotation (Mobile / Desktop Clients):**
  1. `POST /api/auth/device/token` -> returns short-lived HS256 `access_token` + rotating `refresh_token`.
  2. `POST /api/auth/device/refresh` -> rotates credentials cleanly.
  3. `DELETE /api/auth/devices/{device_id}` -> revokes a lost device immediately.

### Quick `curl` Examples

```bash
# 1. Health & capabilities check
curl -s http://127.0.0.1:8080/api/v1/health

# 2. Send a chat message to a specific profile
curl -s -X POST http://127.0.0.1:8080/api/v1/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $PRISMA_API_KEY" \
  -d '{"message": "Summarize the project architecture", "profile_id": "prisma", "flow_mode": "balanced"}'

# 3. Subscribe to real-time Unified SSE events
curl -N -H "X-API-Key: $PRISMA_API_KEY" http://127.0.0.1:8080/api/v1/events/stream

# 4. Delta sync for mobile/offline-first clients
curl -s -H "X-API-Key: $PRISMA_API_KEY" "http://127.0.0.1:8080/api/v1/sync?since=0"
```

### Generated TypeScript & Dart SDKs
Regenerate strongly typed client SDKs whenever you add or change Core API v1 contracts:

```bash
python3 scripts/generate_sdk.py
```

Outputs:
- TypeScript SPA SDK: `frontend/src/sdk/prisma_sdk.ts` & `frontend/src/api/generated_contract.ts`
- Flutter Mobile SDK: `mobile_flutter/lib/sdk/prisma_sdk.dart` & `mobile_flutter/lib/services/generated_contract.dart`

---

## 5. Adding a Native Backend Chat Tool (`src/tools/`)

To contribute a new built-in chat tool to Prisma:
1. Implement your tool handler in the appropriate module under `src/tools/` (respecting `get_memory_tool_context()` for thread-local `profile_id` isolation and strict `.resolve()` path containment).
2. Register the tool definition (name, concise description, JSON schema, handler) in `Orchestrator` and add its name to the appropriate permission set(s) in `src/tools/registry.py`.
3. Add a unit test under `tests/` covering both happy-path and edge/security cases.
4. Document the tool in `docs/TOOLS_REFERENCE.md`.

---

## 6. Local Dev, Benchmarking & 7-Stage CI Quality Gate

```bash
# Install dev & optional testing tools
pip install -r requirements/dev.txt

# Run the mandatory 7-stage CI Quality Gate (must pass 100% before PR/release)
python3 scripts/quality_gate.py

# Verify & build the React 19 + Vite + TypeScript SPA
python3 scripts/build_frontend.py

# Run baseline API load & concurrency test
python3 scripts/load_test.py
```

### Release Hygiene Invariants
- Keep the silent-`except` count at or below the CI ceiling (`<= 135`).
- Maintain 100% key parity across all 10 locales in `src/web/static/i18n/*.json` (140 keys each).
- Keep all documentation (`README.md`, `CHANGELOG.md`, `docs/*.md`), `requirements*.txt`, and built-in `skills/*/SKILL.md` in pure English (verified automatically by `tests/test_v297_english_docs_and_license.py`).
- Never commit `config.yaml`, `.env`, `workspace_memory/`, or personal profiles outside `profiles/prisma.md` and `profiles/_internal/`.
