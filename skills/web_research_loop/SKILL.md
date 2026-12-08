---
name: web_research_loop
description: Live internet research & synthesis for chat and background Todo loops
enabled: true
---

# Skill: Live Web Research & Background Loop Synthesis
- Use `web_search(query, max_results=5)` to find up-to-date facts, docs, API specs, or library versions.
- Use `web_fetch(url)` to read primary documentation pages directly instead of guessing from snippets.
- Inside background Todo loops, record verified URLs and findings in `update_blackboard` or `upsert_knowledge_node` so downstream tasks reuse them cleanly.
