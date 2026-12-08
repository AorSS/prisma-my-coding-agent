# Contributing to Prisma (`prisma-my-coding-agent-opensource`)

Thank you for helping improve **Prisma (`prisma-my-coding-agent-opensource`)**! Whether you are fixing a bug, adding a skill, building a plugin, or improving documentation, follow this workflow to keep the codebase clean and release-ready.

## 1. Local Development Setup
1. Copy `config.example.yaml` to `config.yaml` and add your API key(s).
2. Install core and development dependencies:
   ```bash
   pip install -r requirements/dev.txt
   ```
3. Launch Prisma in development mode:
   ```bash
   python3 run.py --web
   ```
4. For plugin, skill, MCP, and Core API v1 extension details, see **[Developer & Extensibility Guide](DEVELOPER_GUIDE.md)**.

## 2. Mandatory Quality Gate
Before committing or opening a pull request, run the full 7-stage CI Quality Gate:
```bash
python3 scripts/quality_gate.py
```
This verifies AST undefined-name hygiene, 10-locale × 148-key i18n parity, Python `compileall`, all 56 runtime JS modules, silent-`except` ceilings (`<= 135`), and the entire automated test suite.

## 3. Release & Security Safety Rules
- Never commit `config.yaml`, `.env`, `workspace_memory/`, or personal profile files other than `profiles/prisma.md` and `profiles/_internal/`.
- Keep all documentation (`README.md`, `CHANGELOG.md`, `docs/*.md`), `requirements*.txt`, and built-in `skills/*/SKILL.md` in pure English.
- Keep all directory changes compatible with `src/updater.py` (`UPDATABLE_DIRS` and `UPDATABLE_ROOT_FILES`).
