---
name: workspace_and_memory_ops
description: Manage Memory Pyramid, Anchors, Knowledge Graph, Checkpoints, and Sessions
enabled: true
---

# Skill: Workspace, Memory Pyramid & Session Operations

Load this skill when the user asks to inspect/pin memories, search past sessions, review Knowledge Graph entities, or check rollback checkpoints.

## 1. Memory Pyramid & Pinned Anchors
- **Inspect / Pin**: Use `manage_memory` to store enduring facts, or open the Memory Inspector UI (`manage_all_settings(action="open_ui", target="drawer_memory")` or `"memory_anchors"`).
- **Pre-fill Anchor Input**: `manage_all_settings(action="fill_ui", target="memory_anchors", data_json='{"fields": {"memory_anchor_text": "...", "memory_anchor_keywords": "..."}}')`.

## 2. Knowledge Graph, Checkpoints & Logs
- **Open Knowledge Graph / Checkpoints**: `manage_all_settings(action="open_ui", target="knowledge_graph"|"drawer_ckpt"|"drawer_queue"|"drawer_logs"|"raw_logs_drawer"|"audit_logs"|"exec_logs"|"verify_logs")`.
- **Search Past Sessions**: Use `list_sessions_history`, `search_sessions_history`, and `read_session_history`, or open `"global_search"` / `"session_search"` / `"session_filters"` in the UI.
