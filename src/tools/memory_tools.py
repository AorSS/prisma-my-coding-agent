"""Memory & Blackboard tools: update_blackboard, update_memory."""

from __future__ import annotations

import threading
from pathlib import Path

_MEMORY_TOOL_CTX = threading.local()


def get_memory_tool_context() -> tuple[str | None, str | None]:
    return (getattr(_MEMORY_TOOL_CTX, 'session_id', None), getattr(_MEMORY_TOOL_CTX, 'profile_id', None))


def set_memory_tool_context(session_id: str | None, profile_id: str | None) -> tuple[str | None, str | None]:
    prev = (getattr(_MEMORY_TOOL_CTX, 'session_id', None), getattr(_MEMORY_TOOL_CTX, 'profile_id', None))
    _MEMORY_TOOL_CTX.session_id = session_id
    _MEMORY_TOOL_CTX.profile_id = profile_id
    return prev



class MemoryTools:
    """Transparent file-based blackboard and L2/L3 memory writers."""

    ALLOWED_MEMORY_FILES = {"project_rules.md", "session_summary.md"}

    def __init__(self, workspace_memory_dir: str | Path) -> None:
        self.memory_dir = Path(workspace_memory_dir).resolve()
        self.blackboard_dir = self.memory_dir / "blackboard"
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.blackboard_dir.mkdir(parents=True, exist_ok=True)

    def update_blackboard(self, filename: str, content: str) -> str:
        """Write or overwrite a Markdown file inside workspace_memory/blackboard/."""
        try:
            clean_name = Path(filename).name
            if not clean_name.endswith(".md"):
                clean_name += ".md"
            target = (self.blackboard_dir / clean_name).resolve()
            target.relative_to(self.blackboard_dir)
            target.write_text(content.strip() + "\n", encoding="utf-8")
            return f"OK: Updated blackboard/{clean_name} ({len(content.splitlines())} lines)."
        except Exception as exc:
            return f"ERROR: Failed to update blackboard '{filename}': {exc}"

    def update_memory(self, filename: str, content: str, append: bool = False) -> str:
        """Update allowed L2/L3 memory files (project_rules.md or session_summary.md)."""
        try:
            clean_name = Path(filename).name
            if clean_name not in self.ALLOWED_MEMORY_FILES:
                return (
                    f"ERROR: '{clean_name}' is not writable via update_memory. "
                    f"Allowed files: {sorted(self.ALLOWED_MEMORY_FILES)}. "
                    "Use todo_tools for roadmap/todo updates or update_blackboard for specs/reports."
                )
            target = self.memory_dir / clean_name
            if append and target.exists():
                with target.open("a", encoding="utf-8") as fh:
                    fh.write("\n" + content.strip() + "\n")
                return f"OK: Appended to workspace_memory/{clean_name}."
            target.write_text(content.strip() + "\n", encoding="utf-8")
            return f"OK: Updated workspace_memory/{clean_name}."
        except Exception as exc:
            return f"ERROR: Failed to update memory '{filename}': {exc}"


    def attach_pyramid(self, pyramid: object, session_manager: object, get_active_session_fn: object = None, get_active_profile_fn: object = None) -> None:
        self._pyramid = pyramid
        self._session_manager = session_manager
        self._get_active_session_fn = get_active_session_fn
        self._get_active_profile_fn = get_active_profile_fn

    def recall_chat_history(
        self,
        query: str = "",
        node_id: str = "",
        include_tools: bool = False,
        cross_session: bool = False,
        limit: int = 8,
    ) -> str:
        """Drill down into L4 SQLite permanent archive: expand L1/L2/L3 node_id, search raw_messages, or inspect full _tool_traces."""
        pyramid = getattr(self, "_pyramid", None)
        sm = getattr(self, "_session_manager", None)
        get_sid = getattr(self, "_get_active_session_fn", None)
        sid = getattr(_MEMORY_TOOL_CTX, "session_id", None) or (get_sid() if callable(get_sid) else "")
        out_lines: list[str] = []

        if node_id and pyramid is not None:
            node = pyramid.get_node_with_children(str(node_id).strip())
            if node:
                out_lines.append(
                    f"=== Node {node['id']} (L{node['level']} | msg #{node['start_msg_idx']}-#{node['end_msg_idx']}) ===\n"
                    f"Keywords: {', '.join(node.get('keywords') or [])}\n"
                    f"Summary: {node['summary']}"
                )
                if node.get("children"):
                    out_lines.append("Child Nodes:")
                    for ch in node["children"]:
                        out_lines.append(f"  - [{ch['id']} | L{ch['level']} | msg #{ch['start_msg_idx']}-#{ch['end_msg_idx']}] {ch['summary']}")
                # Also fetch verbatim raw_messages in that range
                if sm is not None:
                    sdata = sm.load_session(node["session_id"], activate=False)
                    if sdata:
                        raws = sdata.get("raw_messages") or sdata.get("l1_messages") or []
                        lo = max(0, int(node["start_msg_idx"]) - 1)
                        hi = min(len(raws), int(node["end_msg_idx"]))
                        if lo < hi:
                            out_lines.append("Verbatim Messages (L4 Raw Archive):")
                            for idx, m in enumerate(raws[lo:hi], start=lo + 1):
                                out_lines.append(f"  #{idx} [{m.get('role', '?')}] {str(m.get('content') or '')[:420]}")
                                if include_tools and m.get("_tool_traces"):
                                    for tr in m["_tool_traces"][:5]:
                                        out_lines.append(f"      -> tool {tr.get('name')}({str(tr.get('args'))[:120]}) = {str(tr.get('output') or '')[:180]}")

        if sm is not None and (query or include_tools or not out_lines):
            q_low = str(query or "").strip().lower()
            sessions_to_scan = []
            if sid:
                s0 = sm.load_session(sid, activate=False)
                if s0:
                    sessions_to_scan.append(s0)
            if cross_session:
                for meta in sm.list_sessions()[:12]:
                    if meta.get("id") != sid:
                        sx = sm.load_session(meta["id"], activate=False)
                        if sx:
                            sessions_to_scan.append(sx)

            matched_msgs: list[str] = []
            for sdata in sessions_to_scan:
                raws = sdata.get("raw_messages") or sdata.get("l1_messages") or []
                for idx, m in enumerate(raws, start=1):
                    c = str(m.get("content") or "")
                    tr_list = m.get("_tool_traces") or []
                    if q_low and q_low not in c.lower() and not any(q_low in str(t).lower() for t in tr_list):
                        continue
                    if not q_low and include_tools and not tr_list:
                        continue
                    entry = f"[{sdata.get('title', 'Session')} | #{idx} | {m.get('role', '?')}] {c[:420]}"
                    if include_tools and tr_list:
                        tr_lines = [f"   - {t.get('name')}({str(t.get('args'))[:140]}) [{t.get('status')}] -> {str(t.get('output') or '')[:220]}" for t in tr_list[:6]]
                        entry += "\n" + "\n".join(tr_lines)
                    matched_msgs.append(entry)
            if matched_msgs:
                out_lines.append("=== Raw Archive Matches (L4 SQLite) ===\n" + "\n".join(matched_msgs[-max(1, int(limit)):]))

        if include_tools and pyramid is not None and sid:
            wl = pyramid.query_work_ledger(sid, target_filter=query, limit=12)
            if wl["files"] or wl["failed"]:
                wl_lines = ["=== Structured Work Ledger (SQLite) ==="]
                for f in wl["files"]:
                    wl_lines.append(f"  [FILE] {f['target']} ({f['status']}, {f['count']}x) {f['note']}")
                for fl in wl["failed"]:
                    wl_lines.append(f"  [FAILED] {fl['target']} ({fl['count']}x): {fl['note']}")
                out_lines.append("\n".join(wl_lines))

        return "\n\n".join(out_lines) if out_lines else "ไม่พบข้อมูลที่ตรงเงื่อนไขในคลังความจำถาวร (L4)"

    def pin_memory_anchor(
        self,
        title: str,
        content: str,
        keywords: str = "",
        always_on: bool = True,
    ) -> str:
        """Pin an important landmark decision/rule as a permanent Anchor Memory."""
        pyramid = getattr(self, "_pyramid", None)
        get_sid = getattr(self, "_get_active_session_fn", None)
        get_prof = getattr(self, "_get_active_profile_fn", None)
        if pyramid is None:
            return "ERROR: Memory Pyramid is not initialized."
        sid = getattr(_MEMORY_TOOL_CTX, "session_id", None) or (get_sid() if callable(get_sid) else "default")
        prof = getattr(_MEMORY_TOOL_CTX, "profile_id", None) or (get_prof() if callable(get_prof) else "prisma")
        kws = [k.strip() for k in str(keywords or "").split(",") if k.strip()]
        anc = pyramid.pin_anchor(sid, prof, title=title, content=content, keywords=kws, always_on=bool(always_on))
        return f"OK: ปักหมุดความจำสำเร็จ [{anc['id']}] ★ {anc['title']} (keywords={anc['keywords']}, always_on={anc['always_on']})"

    def unpin_memory_anchor(self, anchor_id: str) -> str:
        """Unpin / archive a previously pinned Anchor Memory."""
        pyramid = getattr(self, "_pyramid", None)
        if pyramid is None:
            return "ERROR: Memory Pyramid is not initialized."
        ok = pyramid.unpin_anchor(str(anchor_id).strip())
        return f"OK: ถอดหมุด {anchor_id} เรียบร้อยแล้ว" if ok else f"ไม่พบหมุด {anchor_id}"


    def curate_memory_pyramid(
        self,
        action: str,
        summary: str = "",
        node_ids: str = "",
        keywords: str = "",
        status: str = "done",
        anchor: str = "",
        topic: str = "",
        decision: str = "adopted",
    ) -> str:
        """AI-driven semantic curation for L1/L2/L3 memory pyramid: close_episode, merge_to_l2, update_l3, or mark_status."""
        pyramid = getattr(self, "_pyramid", None)
        get_sid = getattr(self, "_get_active_session_fn", None)
        get_prof = getattr(self, "_get_active_profile_fn", None)
        sm = getattr(self, "_session_manager", None)
        if pyramid is None:
            return "ERROR: Memory Pyramid is not initialized."
        sid = getattr(_MEMORY_TOOL_CTX, "session_id", None) or (get_sid() if callable(get_sid) else "default")
        prof = getattr(_MEMORY_TOOL_CTX, "profile_id", None) or (get_prof() if callable(get_prof) else "prisma")
        act = str(action or "").strip().lower()
        kws = [k.strip() for k in str(keywords or "").split(",") if k.strip()]
        id_list = [x.strip() for x in str(node_ids or "").split(",") if x.strip()]

        if act == "close_episode":
            if not str(summary or "").strip():
                return "ERROR: กรุณาระบุ summary ของตอนที่ต้องการปิดเป็น L1"
            raw_len = 0
            if sm is not None:
                sdata = sm.load_session(sid, activate=False) or {}
                raw_len = len(sdata.get("raw_messages") or sdata.get("l1_messages") or [])
            node = pyramid.ai_close_episode(
                session_id=sid,
                profile_id=prof,
                summary=summary,
                keywords=kws,
                status=status,
                start_msg_idx=max(1, raw_len - 10) if raw_len else 0,
                end_msg_idx=raw_len,
                anchor=anchor,
                topic=topic,
                decision=decision,
            )
            return f"OK: ปิดตอนคุยเป็น L1 เรียบร้อย [{node['id']}] (status={node['status']}, keywords={node['keywords']})"

        if act == "merge_to_l2":
            if not id_list or not str(summary or "").strip():
                return "ERROR: กรุณาระบุ node_ids (เช่น EP-AAA,EP-BBB) และ summary ที่ต้องการรวมเป็น L2"
            try:
                node = pyramid.ai_merge_to_l2(sid, prof, id_list, summary, keywords=kws, topic=topic, decision=decision)
                return f"OK: รวมการ์ด L1 ({', '.join(id_list)}) ขึ้นเป็น L2 [{node['id']}] เรียบร้อยแล้ว"
            except Exception as exc:
                return f"ERROR: {exc}"

        if act == "update_l3":
            if not str(summary or "").strip():
                return "ERROR: กรุณาระบุ summary สำหรับภาพรวม L3"
            node = pyramid.ai_update_l3(sid, prof, summary, keywords=kws, archive_l2_ids=id_list or None)
            return f"OK: อัปเดตภาพรวม L3 [{node['id']}] เรียบร้อยแล้ว"

        if act == "mark_status":
            if not id_list:
                return "ERROR: กรุณาระบุ node_ids ที่ต้องการเปลี่ยนสถานะ"
            updated = [nid for nid in id_list if pyramid.ai_mark_status(nid, status)]
            return f"OK: เปลี่ยนสถานะเป็น '{status}' สำเร็จ ({', '.join(updated)})" if updated else "ไม่พบการ์ดที่ระบุ"

        return "ERROR: action ต้องเป็นหนึ่งใน close_episode | merge_to_l2 | update_l3 | mark_status"

    def manage_room_prompt(
        self,
        action: str = "read",
        content: str = "",
        session_id: str = "",
    ) -> str:
        """Read, write, append, or clear the current room's Markdown project prompt file."""
        from src.memory.room_prompt import read_room_prompt, write_room_prompt

        ctx_sid, ctx_pid = get_memory_tool_context()
        raw_sid = (session_id or "").strip()
        if raw_sid.lower() in ("", "-", "default", "current", "active", "this"):
            raw_sid = ""
        sid = (raw_sid or ctx_sid or "").strip()
        pid = (ctx_pid or "prisma").strip().lower() or "prisma"
        if not sid or sid == "-":
            return "ERROR: No active session_id found for room project prompt."
        act = (action or "read").strip().lower()
        try:
            if act == "read":
                info = read_room_prompt(self.memory_dir, sid, pid)
                if not info["content"]:
                    return f"(Empty room project prompt at `{info['rel_path']}` — use action='write' to create it.)"
                return f"Room Project Prompt (`{info['rel_path']}`):\n\n{info['content']}"
            if act in ("write", "replace", "append", "clear"):
                mode = "replace" if act == "write" else act
                info = write_room_prompt(self.memory_dir, sid, content=content, profile_id=pid, mode=mode)
                if mode == "clear" or not info["exists"]:
                    return f"OK: Cleared room project prompt `{info['rel_path']}`."
                line_count = len(info["content"].splitlines())
                return f"OK: Saved room project prompt `{info['rel_path']}` ({line_count} lines)."
            return f"ERROR: Unsupported action '{action}'. Use read, write, append, or clear."
        except (OSError, ValueError) as exc:
            return f"ERROR: Failed to manage room project prompt: {exc}"
