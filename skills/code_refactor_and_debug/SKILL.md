---
name: code_refactor_and_debug
description: Systematic bug hunting, surgical patching, and test verification
enabled: true
---

# Skill: Code Refactor & Debugging
- Locate relevant files with `find_files` / `search_code` and read up to 600 lines per call with `read_file_range`.
- Apply minimal surgical edits with `patch_file`, then verify with `run_shell` (unit tests or syntax checks) before reporting success.
