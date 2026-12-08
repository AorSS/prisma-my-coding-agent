---
name: git_commit_convention
description: Conventional Commits format (feat, fix, refactor, test, docs)
enabled: true
allowed_roles:
  - orchestrator
  - coder
  - qa_reviewer
tags:
  - git
  - workflow
---

# Skill: Conventional Commits

When summarizing changes or preparing commit messages, follow this format:
`<type>(<scope>): <concise summary under 72 characters>`

- `feat`: Add a new feature or capability
- `fix`: Fix a bug or regression
- `refactor`: Restructure code without changing external behavior
- `test`: Add or improve automated tests
- `docs`: Update documentation, manuals, or blueprints
