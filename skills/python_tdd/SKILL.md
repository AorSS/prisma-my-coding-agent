---
name: python_tdd
description: Python TDD workflow (write tests first, minimal patch, verify)
enabled: true
allowed_roles:
  - architect
  - coder
  - qa_reviewer
tags:
  - python
  - testing
---

# Skill: Python TDD Workflow

1. Before modifying any function, identify at least 2 concrete edge cases (e.g., empty input, invalid type, boundary values, or concurrency).
2. Create or extend unit tests under `tests/` covering the expected behavior before editing production code.
3. Apply the smallest, cleanest surgical change with `patch_file` until all tests pass.
4. Run `python3 -m unittest` or `python3 scripts/quality_gate.py` to confirm zero regressions.
