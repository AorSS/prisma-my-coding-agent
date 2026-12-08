# Prisma Prompt Templates (`prompts/`)

This folder holds editable static/guideline Markdown prompts loaded at runtime by `src/prompts/loader.py`.

## Files
- `action_first_directive.md` — Core tool-calling discipline (Anti-Preamble, Read vs Write separation, retry discipline, Anti-Hallucination).
- `voice_live_guidelines.md` — Gemini Live Voice Commander rules, Thai-English ASR lock, Present UI (`show_voice_app`), and 3D CAD Studio rules (`{{LANG}}`, `{{WORKSPACE_ROOT}}`).
- `chat_polish_guidelines.md` — 3-option AI Prompt Polish guidelines (`/api/chat/polish`).
- `system_local_host_access.md` — Local machine host-access directive (`{{EXT_READ_STATE}}`, `{{EXT_WRITE_STATE}}`).

## Design Note (Hybrid Architecture)
- Static behavioral rules and guidelines live here in `prompts/*.md` so you can read and customize them cleanly in one place.
- Runtime dynamic assembly (live clock, `SERVER_VERSION`, session/channel binding, memory pyramid, and strict JSON output schemas for background parsers) remains in Python with built-in fallbacks.
