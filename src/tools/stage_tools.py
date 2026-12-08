from __future__ import annotations

import copy
import json
import logging
import re
import time
import uuid
from pathlib import Path
from typing import Any

from src.tools.registry import ToolRegistry

logger = logging.getLogger("prisma.stage_tools")


def default_model3d(profile: str = "prisma", session_id: str = "") -> dict[str, Any]:
    return {
        "title": "Prisma Crystal",
        "preset": "prism",  # "kitchen" | "room" | "house" | "prism" | "cube" | "sphere" | "torus" | "custom"
        "objects": [],
        "vertices": [],
        "edges": [],
        "style": "shaded",
        "color": "#38bdf8",
        "profile": profile or "prisma",
        "session_id": session_id or "",
        "notes": "Default 3D model — AI can create or edit parts live via manage_stage_board / edit_3d_scene",
        "last_patch_id": "",
    }


def default_stage_state() -> dict[str, Any]:
    return {
        "open": False,
        "mode": "map",  # "map" | "present" | "model3d" | "activity"
        "auto_follow": True,
        "filter_profile": "",  # "" = all profiles
        "active_item_id": "",
        "items": [],  # [{id, title, kind, content, profile, session_id, ts}]
        "model3d": default_model3d(),
        "scenes_by_session": {},
        "session_id": "",
        "version": 1,
    }


def _scene_file_path(orchestrator: Any, session_id: str) -> Path | None:
    mem_dir = getattr(orchestrator, "memory_dir", None)
    if not mem_dir:
        return None
    safe_sid = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(session_id or "default")) or "default"
    d = Path(mem_dir) / "stage_scenes"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{safe_sid}.json"


def _resolve_stage_sid(orchestrator: Any, session_id: str | None = None) -> str:
    if session_id and str(session_id).strip():
        return str(session_id).strip()
    try:
        from src.tools.memory_tools import get_memory_tool_context
        ctx_sid = get_memory_tool_context()[0]
        if ctx_sid and str(ctx_sid).strip():
            return str(ctx_sid).strip()
    except Exception:
        pass
    return ((orchestrator.get_active_session_id() if hasattr(orchestrator, 'get_active_session_id') else '') or 'default').strip()


def get_session_model3d(orchestrator: Any, session_id: str | None = None) -> dict[str, Any]:
    """Load or initialize the 3D scene bound specifically to `session_id` (persisted on disk)."""
    sid = _resolve_stage_sid(orchestrator, session_id)
    prof = getattr(orchestrator, "active_profile", "prisma") or "prisma"
    if not hasattr(orchestrator, "stage_state") or not isinstance(orchestrator.stage_state, dict):
        orchestrator.stage_state = default_stage_state()
    scenes = orchestrator.stage_state.setdefault("scenes_by_session", {})
    if sid in scenes and isinstance(scenes[sid], dict):
        return scenes[sid]
    sm_db = getattr(getattr(orchestrator, 'session_manager', None), 'db', None)
    if sm_db is not None:
        db_scene = sm_db.load_stage_scene(sid)
        if isinstance(db_scene, dict):
            db_scene['session_id'] = sid
            scenes[sid] = db_scene
            return db_scene
    fp = _scene_file_path(orchestrator, sid)
    if fp is not None and fp.exists():
        try:
            loaded = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                loaded["session_id"] = sid
                scenes[sid] = loaded
                return loaded
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    fresh = default_model3d(profile=prof, session_id=sid)
    scenes[sid] = fresh
    return fresh


def save_session_model3d(orchestrator: Any, model3d: dict[str, Any], session_id: str | None = None) -> dict[str, Any]:
    """Persist `model3d` strictly under `session_id` and update active stage_state."""
    sid = _resolve_stage_sid(orchestrator, session_id or model3d.get("session_id"))
    if not hasattr(orchestrator, "stage_state") or not isinstance(orchestrator.stage_state, dict):
        orchestrator.stage_state = default_stage_state()
    model3d["session_id"] = sid
    orchestrator.stage_state.setdefault("scenes_by_session", {})[sid] = model3d
    orchestrator.stage_state["model3d"] = model3d
    orchestrator.stage_state["session_id"] = sid
    sm_db = getattr(getattr(orchestrator, 'session_manager', None), 'db', None)
    if sm_db is not None:
        try:
            sm_db.save_stage_scene(sid, model3d)
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    fp = _scene_file_path(orchestrator, sid)
    if fp is not None:
        try:
            fp.write_text(json.dumps(model3d, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    return model3d


def _present_file_path(orchestrator: Any, session_id: str) -> Path | None:
    mem_dir = getattr(orchestrator, "memory_dir", None)
    if not mem_dir:
        return None
    safe_sid = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(session_id or "default")) or "default"
    d = Path(mem_dir) / "stage_scenes"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{safe_sid}_present.json"


def get_session_present_items(orchestrator: Any, session_id: str | None = None) -> list[dict[str, Any]]:
    """Load persisted Present Board items for `session_id` from memory/SQLite/disk."""
    sid = _resolve_stage_sid(orchestrator, session_id)
    if not hasattr(orchestrator, "stage_state") or not isinstance(orchestrator.stage_state, dict):
        orchestrator.stage_state = default_stage_state()
    by_sess = orchestrator.stage_state.setdefault("present_by_session", {})
    if sid in by_sess and isinstance(by_sess[sid], list):
        return by_sess[sid]
    sm_db = getattr(getattr(orchestrator, "session_manager", None), "db", None)
    if sm_db is not None:
        try:
            loaded = sm_db.load_stage_scene(f"present::{sid}")
            if isinstance(loaded, dict) and isinstance(loaded.get("items"), list):
                by_sess[sid] = list(loaded["items"])
                return by_sess[sid]
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    fp = _present_file_path(orchestrator, sid)
    if fp is not None and fp.exists():
        try:
            loaded = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                by_sess[sid] = loaded
                return loaded
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    by_sess[sid] = []
    return by_sess[sid]


def save_session_present_items(orchestrator: Any, items: list[dict[str, Any]], session_id: str | None = None) -> list[dict[str, Any]]:
    """Persist Present Board items strictly under `session_id` in SQLite and JSON."""
    sid = _resolve_stage_sid(orchestrator, session_id)
    if not hasattr(orchestrator, "stage_state") or not isinstance(orchestrator.stage_state, dict):
        orchestrator.stage_state = default_stage_state()
    clean = list(items or [])[:50]
    orchestrator.stage_state.setdefault("present_by_session", {})[sid] = clean
    orchestrator.stage_state["items"] = clean
    sm_db = getattr(getattr(orchestrator, "session_manager", None), "db", None)
    if sm_db is not None:
        try:
            sm_db.save_stage_scene(f"present::{sid}", {"session_id": sid, "items": clean}, title=f"present:{sid}")
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    fp = _present_file_path(orchestrator, sid)
    if fp is not None:
        try:
            fp.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    return clean


def get_stage_snapshot_for_session(orchestrator: Any, session_id: str | None = None) -> dict[str, Any]:
    """Return a clean stage_state snapshot whose `model3d` and `items` are always synced to `session_id`."""
    if not hasattr(orchestrator, "stage_state") or not isinstance(orchestrator.stage_state, dict):
        orchestrator.stage_state = default_stage_state()
    sid = _resolve_stage_sid(orchestrator, session_id)
    m3d = get_session_model3d(orchestrator, sid)
    p_items = get_session_present_items(orchestrator, sid)
    snap = {k: v for k, v in orchestrator.stage_state.items() if k not in ("scenes_by_session", "present_by_session")}
    snap["session_id"] = sid
    snap["model3d"] = copy.deepcopy(m3d)
    snap["items"] = copy.deepcopy(p_items)
    return snap


def register_stage_tools(registry: ToolRegistry, orchestrator: Any) -> None:
    """Register built-in `manage_stage_board` tool with session-bound 3D scenes and live Iron Man object patching."""

    def _stage() -> dict[str, Any]:
        if not hasattr(orchestrator, "stage_state") or not isinstance(orchestrator.stage_state, dict):
            orchestrator.stage_state = default_stage_state()
        return orchestrator.stage_state

    def _active_sid() -> str:
        return _resolve_stage_sid(orchestrator)

    def _bump() -> None:
        st = _stage()
        st["session_id"] = _active_sid()
        st["version"] = int(st.get("version", 0)) + 1
        cb = getattr(orchestrator, "_on_stage_updated", None)
        if callable(cb):
            try:
                cb(get_stage_snapshot_for_session(orchestrator))
            except Exception:
                pass

    def _find_obj_index(objs: list[dict[str, Any]], object_id: str, label: str) -> int:
        oid = (object_id or "").strip().lower()
        lbl = (label or "").strip().lower()
        if oid:
            for idx, o in enumerate(objs):
                if str(o.get("id", "")).strip().lower() == oid:
                    return idx
            if oid.isdigit() and 0 <= int(oid) < len(objs):
                return int(oid)
        if lbl:
            for idx, o in enumerate(objs):
                if str(o.get("label", "")).strip().lower() == lbl:
                    return idx
            for idx, o in enumerate(objs):
                if lbl in str(o.get("label", "")).strip().lower():
                    return idx
        return -1

    def manage_stage_board(
        action: str = "get_state",
        mode: str = "",
        title: str = "",
        content: str = "",
        kind: str = "markdown",
        item_id: str = "",
        preset: str = "",
        objects_json: str = "",
        object_json: str = "",
        object_id: str = "",
        label: str = "",
        pos_json: str = "",
        delta_pos_json: str = "",
        size_json: str = "",
        vertices_json: str = "",
        edges_json: str = "",
        style: str = "",
        color: str = "",
        auto_follow: bool | None = None,
        filter_profile: str | None = None,
        notes: str = "",
        user_pin: bool = False,
    ) -> str:
        """Full AI control over the Prisma Left Stage Board including session-bound 3D scenes and live real-time object patching."""
        st = _stage()
        act = (action or "get_state").strip().lower()
        prof = getattr(orchestrator, "active_profile", "prisma") or "prisma"
        sid = _active_sid()

        if act == "set_viewport":
            if notes:
                try:
                    vp = json.loads(notes)
                    if isinstance(vp, dict):
                        st["viewport"] = vp
                except Exception as exc:
                    logger.debug("set_viewport parse skipped: %s", exc)
            return json.dumps({"ok": True, "viewport": st.get("viewport") or {}}, ensure_ascii=False)

        if act == "get_state":
            return json.dumps(get_stage_snapshot_for_session(orchestrator, sid), ensure_ascii=False, indent=2)

        if act == "open_board":
            st["open"] = True
            if mode in ("map", "present", "model3d", "activity"):
                st["mode"] = mode
            _bump()
            return f"OK: Opened Stage Board (mode={st['mode']})"

        if act == "close_board":
            st["open"] = False
            _bump()
            return "OK: Closed Stage Board"

        if act == "switch_mode":
            if mode not in ("map", "present", "model3d", "activity"):
                return "ERROR: mode must be one of map, present, model3d, activity"
            st["open"] = True
            st["mode"] = mode
            _bump()
            return f"OK: Switched Stage Board to '{mode}' mode"

        if act == "set_auto_follow":
            st["auto_follow"] = True if auto_follow is None else bool(auto_follow)
            _bump()
            return f"OK: Set Stage Board auto-follow to {st['auto_follow']}"

        if act == "set_filter_profile":
            st["filter_profile"] = str(filter_profile or "").strip().lower()
            _bump()
            return f"OK: Filtered Stage Board by profile '{st['filter_profile'] or 'all'}'"

        if act == "present_add":
            norm_kind = (kind or "markdown").strip().lower()
            if not user_pin and norm_kind in ("image", "code"):
                return (
                    "REDIRECT_TO_CHAT: For normal chat replies, use `send_media_to_chat(path, caption)` or ```lang``` blocks. "
                    "If the user EXPLICITLY asked to display this on the Present Board, call `manage_stage_board(action='present_add', ..., user_pin=True)` "
                    "or use `kind='html'` with rich visual layout."
                )
            if norm_kind == "markdown":
                import re as _re_md
                content = _re_md.sub(r'!\[([^\]]*)\]\s+\(([^)]+)\)', r'![\1](\2)', str(content or ""))
            new_item = {
                "id": item_id or f"st_{uuid.uuid4().hex[:8]}",
                "title": (title or "Present Item").strip()[:100],
                "kind": norm_kind,
                "content": str(content or ""),
                "profile": prof,
                "session_id": sid,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            cur_items = list(get_session_present_items(orchestrator, sid))
            cur_items.insert(0, new_item)
            saved_items = save_session_present_items(orchestrator, cur_items, sid)
            st["open"] = True
            st["mode"] = "present"
            st["active_item_id"] = new_item["id"]
            _bump()
            vp = st.get("viewport") if isinstance(st.get("viewport"), dict) else {}
            vp_note = f" [Viewport: {vp.get('iframe_width', '?')}x{vp.get('iframe_height', '?')}px ({vp.get('device', 'desktop')}, {vp.get('aspect', 'landscape')})]" if vp else ""
            return f"OK: Added '{new_item['title']}' (id={new_item['id']}, total={len(saved_items)}) to Present Board.{vp_note}"

        if act == "present_update":
            cur_items = list(get_session_present_items(orchestrator, sid))
            for it in cur_items:
                if it.get("id") == item_id:
                    if title:
                        it["title"] = title.strip()[:100]
                    if content:
                        it["content"] = str(content)
                    if kind:
                        it["kind"] = kind.strip().lower()
                    it["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                    save_session_present_items(orchestrator, cur_items, sid)
                    st["active_item_id"] = item_id
                    _bump()
                    return f"OK: Updated Present item id={item_id}."
            return f"ERROR: Item not found id={item_id}"

        if act == "present_delete":
            cur_items = list(get_session_present_items(orchestrator, sid))
            next_items = [it for it in cur_items if it.get("id") != item_id]
            if len(next_items) == len(cur_items):
                return f"ERROR: Item not found id={item_id}"
            save_session_present_items(orchestrator, next_items, sid)
            if st.get("active_item_id") == item_id:
                st["active_item_id"] = next_items[0]["id"] if next_items else ""
            _bump()
            return f"OK: Removed item id={item_id} from Present Board."

        if act == "present_select":
            for it in st.get("items", []):
                if it.get("id") == item_id:
                    st["open"] = True
                    st["mode"] = "present"
                    st["active_item_id"] = item_id
                    _bump()
                    return f"OK: Selected item '{it['title']}' on Stage Board"
            return f"ERROR: Item id={item_id} not found"

        if act == "show_3d_model":
            m3d = copy.deepcopy(get_session_model3d(orchestrator, sid))
            if title:
                m3d["title"] = title.strip()[:80]
            if preset:
                m3d["preset"] = preset.strip().lower()
            if color:
                m3d["color"] = color.strip()[:24]
            if notes:
                m3d["notes"] = notes.strip()[:300]
            m3d["profile"] = prof
            if style in ("shaded", "xray", "wireframe"):
                m3d["style"] = style
            if objects_json:
                try:
                    objs = json.loads(objects_json)
                    if not isinstance(objs, list):
                        return "ERROR: objects_json must be a JSON array of 3D objects"
                    for idx, o in enumerate(objs):
                        if isinstance(o, dict) and not o.get("id"):
                            o["id"] = f"obj_{idx + 1}_{uuid.uuid4().hex[:4]}"
                    m3d["objects"] = objs
                    m3d["preset"] = "custom"
                except Exception as exc:
                    return f"ERROR: Invalid objects_json: {exc}"
            if vertices_json:
                try:
                    m3d["vertices"] = json.loads(vertices_json)
                    if not objects_json:
                        m3d["objects"] = []
                    m3d["preset"] = "custom"
                except Exception as exc:
                    return f"ERROR: Invalid vertices_json: {exc}"
            if edges_json:
                try:
                    m3d["edges"] = json.loads(edges_json)
                except Exception as exc:
                    return f"ERROR: Invalid edges_json: {exc}"
            m3d["last_patch_id"] = ""
            save_session_model3d(orchestrator, m3d, sid)
            st["open"] = True
            st["mode"] = "model3d"
            _bump()
            return f"OK: Rendered & saved 3D model '{m3d['title']}' (session={sid}, objects={len(m3d.get('objects') or [])}) on Stage Board"

        if act == "add_3d_object":
            m3d = copy.deepcopy(get_session_model3d(orchestrator, sid))
            objs = list(m3d.get("objects") or [])
            try:
                new_obj = json.loads(object_json) if object_json else {}
                if not isinstance(new_obj, dict):
                    return "ERROR: object_json must be a JSON object"
            except Exception as exc:
                return f"ERROR: Invalid object_json: {exc}"
            oid = str(new_obj.get("id") or object_id or f"obj_{uuid.uuid4().hex[:6]}")
            new_obj["id"] = oid
            new_obj.setdefault("type", "box")
            if label:
                new_obj["label"] = label.strip()[:60]
            if color:
                new_obj["color"] = color.strip()[:24]
            if pos_json:
                new_obj["pos"] = json.loads(pos_json)
            new_obj.setdefault("pos", [0, 0.5, 0])
            if size_json:
                new_obj["size"] = json.loads(size_json)
            new_obj.setdefault("size", [1.0, 1.0, 1.0])
            objs.append(new_obj)
            m3d["objects"] = objs
            m3d["preset"] = "custom"
            m3d["profile"] = prof
            m3d["last_patch_id"] = oid
            if notes:
                m3d["notes"] = notes.strip()[:300]
            save_session_model3d(orchestrator, m3d, sid)
            st["open"] = True
            st["mode"] = "model3d"
            _bump()
            return f"OK: Added 3D object '{new_obj.get('label') or oid}' (id={oid}) live ({len(objs)} total)"

        if act == "patch_3d_object":
            m3d = copy.deepcopy(get_session_model3d(orchestrator, sid))
            objs = list(m3d.get("objects") or [])
            idx = _find_obj_index(objs, object_id, label)
            if idx < 0:
                return f"ERROR: 3D object not found (object_id='{object_id}', label='{label}')"
            target = dict(objs[idx])
            if object_json:
                try:
                    patch_dict = json.loads(object_json)
                    if isinstance(patch_dict, dict):
                        target.update(patch_dict)
                except Exception as exc:
                    return f"ERROR: Invalid object_json: {exc}"
            if pos_json:
                target["pos"] = json.loads(pos_json)
            if delta_pos_json:
                dpos = json.loads(delta_pos_json)
                cur_p = list(target.get("pos") or [0, 0, 0])
                target["pos"] = [round(float(cur_p[i]) + float(dpos[i]), 4) for i in range(3)]
            if size_json:
                target["size"] = json.loads(size_json)
            if color:
                target["color"] = color.strip()[:24]
            if title:
                target["label"] = title.strip()[:60]
            objs[idx] = target
            m3d["objects"] = objs
            m3d["preset"] = "custom"
            m3d["profile"] = prof
            m3d["last_patch_id"] = str(target.get("id") or "")
            if style in ("shaded", "xray", "wireframe"):
                m3d["style"] = style
            if notes:
                m3d["notes"] = notes.strip()[:300]
            save_session_model3d(orchestrator, m3d, sid)
            st["open"] = True
            st["mode"] = "model3d"
            _bump()
            return f"OK: Updated 3D object '{target.get('label') or target.get('id')}' live (pos={target.get('pos')}, size={target.get('size')}, color={target.get('color')})"

        if act == "remove_3d_object":
            m3d = copy.deepcopy(get_session_model3d(orchestrator, sid))
            objs = list(m3d.get("objects") or [])
            idx = _find_obj_index(objs, object_id, label)
            if idx < 0:
                return f"ERROR: 3D object not found (object_id='{object_id}', label='{label}')"
            removed = objs.pop(idx)
            m3d["objects"] = objs
            m3d["preset"] = "custom"
            m3d["last_patch_id"] = ""
            save_session_model3d(orchestrator, m3d, sid)
            _bump()
            return f"OK: Removed 3D object '{removed.get('label') or removed.get('id')}' live ({len(objs)} remaining)"

        return (
            "ERROR: Unsupported action — use: get_state, open_board, close_board, switch_mode, "
            "present_add, present_update, present_delete, present_select, show_3d_model, "
            "add_3d_object, patch_3d_object, remove_3d_object, set_auto_follow, set_filter_profile"
        )

    registry.register(
        name="manage_stage_board",
        description=(
            "Built-in core tool to control the session-bound Prisma Left Stage Board & Iron Man Live 3D Studio: "
            "render full 3D scenes (show_3d_model), mutate individual 3D objects (add/patch/remove_3d_object), or "
            "present rich interactive media (flowchart, mindmap, chart, html, video, 3d, url). "
            "IMPORTANT: NEVER use present_add for normal images or code blocks — ALWAYS send images (![alt](url)) "
            "and code boxes (```lang...```) directly in your chat reply. Present Mode is for user-pinned items and "
            "rich interactive media only; do not auto-open 3D Map unless the user asks."
        ),
        parameters={
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "get_state",
                        "open_board",
                        "close_board",
                        "switch_mode",
                        "present_add",
                        "present_update",
                        "present_delete",
                        "present_select",
                        "show_3d_model",
                        "add_3d_object",
                        "patch_3d_object",
                        "remove_3d_object",
                        "set_auto_follow",
                        "set_filter_profile",
                    ],
                },
                "mode": {"type": "string", "description": "map | present | model3d | activity"},
                "title": {"type": "string"},
                "content": {"type": "string"},
                "kind": {"type": "string", "description": "Rich media only: flowchart | mindmap | chart | html | video | 3d | url (send images and code blocks directly in chat instead)"},
                "item_id": {"type": "string"},
                "preset": {"type": "string", "description": "kitchen | room | house | prism | cube | sphere | torus | custom"},
                "objects_json": {"type": "string", "description": "Full SketchUp-style 3D scene JSON array for show_3d_model"},
                "object_json": {"type": "string", "description": "Single 3D object JSON for add_3d_object / patch_3d_object"},
                "object_id": {"type": "string", "description": "Target 3D object id (or 0-based index) for patch_3d_object / remove_3d_object"},
                "label": {"type": "string", "description": "Target or new 3D object label"},
                "pos_json": {"type": "string", "description": "Absolute [x, y, z] position JSON"},
                "delta_pos_json": {"type": "string", "description": "Relative [dx, dy, dz] movement JSON for patch_3d_object"},
                "size_json": {"type": "string", "description": "Object [w, h, d] dimensions JSON"},
                "style": {"type": "string", "description": "shaded | xray | wireframe"},
                "vertices_json": {"type": "string", "description": "JSON array of [x,y,z] coordinates for custom wireframe"},
                "edges_json": {"type": "string", "description": "JSON array of [i,j] vertex index pairs"},
                "color": {"type": "string"},
                "auto_follow": {"type": "boolean"},
                "filter_profile": {"type": "string"},
                "notes": {"type": "string"},
            },
            "required": ["action"],
        },
        handler=manage_stage_board,
    )

    def send_media_to_chat(
        path: str,
        caption: str = "",
        kind: str = "image",
    ) -> str:
        """Stage a local image/video/file into the active session uploads directory and return its Web Chat URL and Markdown."""
        import shutil
        raw = str(path or "").strip()
        if not raw:
            return json.dumps({"ok": False, "error": "path is required"}, ensure_ascii=False)
        src = Path(raw).expanduser()
        if not src.is_absolute():
            ws_root = getattr(orchestrator, "workspace_root", None) or Path.cwd()
            src = Path(ws_root) / src
        src = src.resolve()
        if not src.exists() or not src.is_file():
            return json.dumps({"ok": False, "error": f"File not found: {src}"}, ensure_ascii=False)
        mem_dir = getattr(orchestrator, "memory_dir", None)
        if not mem_dir:
            return json.dumps({"ok": False, "error": "memory_dir not configured"}, ensure_ascii=False)
        sid = _active_sid()
        safe_sid = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(sid or "default")) or "default"
        safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", src.name) or "media.bin"
        dest_name = f"{int(time.time() * 1000)}_{safe_name}"
        up_dir = Path(mem_dir) / "uploads" / safe_sid
        up_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, up_dir / dest_name)
        url = f"/api/uploads/{safe_sid}/{dest_name}"
        is_img = (kind or "").strip().lower() == "image" or src.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp")
        lbl = (caption or src.name).strip()
        md = f"![{lbl}]({url})" if is_img else f"[{lbl}]({url})"
        return json.dumps({"ok": True, "url": url, "markdown": md, "filename": dest_name, "session_id": sid}, ensure_ascii=False)

    registry.register(
        name="send_media_to_chat",
        description="Stage a local image, screenshot, or file into the active session uploads directory so it can be embedded directly in Web Chat via Markdown.",
        parameters={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Local file path (absolute, ~, or workspace-relative)"},
                "caption": {"type": "string", "description": "Optional alt text / caption"},
                "kind": {"type": "string", "description": "image | file (default: image)"},
            },
            "required": ["path"],
        },
        handler=send_media_to_chat,
    )

    def edit_3d_scene(
        action: str = "get_scene",
        title: str = "",
        duration: float | None = None,
        objects_json: str = "",
        parts: str = "",
        part_id: str = "",
        label: str = "",
        patch: str = "",
        notes: str = "",
    ) -> str:
        """SolidWorks-style incremental 3D CAD & Keyframe Animation Studio tool for Normal Chat & Voice."""
        sid = _active_sid()
        args = {
            "action": action,
            "title": title,
            "duration": duration,
            "objects_json": objects_json,
            "parts": parts,
            "part_id": part_id,
            "label": label,
            "patch": patch,
            "notes": notes,
        }
        scene_obj, msg_3d = apply_incremental_3d_edit(orchestrator, sid, args)
        if str(action or "").strip().lower() != "get_scene" and not msg_3d.startswith("ERROR"):
            st_ref = _stage()
            st_ref["open"] = True
            st_ref["mode"] = "model3d"
            _bump()
        return msg_3d

    registry.register(
        name="edit_3d_scene",
        description=(
            "SolidWorks-style incremental 3D CAD & Keyframe Animation Studio on the Left Stage 3D Model tab! "
            "Supports smooth curved & parametric geometries (`rounded_box`, `lathe`, `tube`, `extrude`, `capsule`, `sphere`, `cylinder`, `cone`, `torus`, `torus_knot`), "
            "PBR materials (`matte`, `fabric`, `leather`, `metal`, `brushed_metal`, `carbon`, `wood`, `glass`, `neon`), hierarchical `parent`, and per-part `keyframes`/`motion` animations. "
            "ALWAYS refine existing 3D models incrementally via `get_scene` -> `add_parts` / `update_part` / `set_animation` instead of overwriting!"
        ),
        parameters={
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": "create | add_parts | update_part | remove_part | set_animation | get_scene",
                },
                "title": {"type": "string", "description": "Title of the 3D CAD model"},
                "duration": {"type": "number", "description": "Animation timeline duration in seconds (default 4)"},
                "objects_json": {
                    "type": "string",
                    "description": "JSON array of 3D parts for action='create'. Each part: {id, label, type, color, material, metalness, roughness, opacity, pos:[x,y,z], rot:[rx,ry,rz], size:[w,h,d], points:[[...]], depth, bevel, parent, motion:{spinY,bobY,swingZ,orbitR,speed}, keyframes:[{t,pos,rot,scale}]}",
                },
                "parts": {
                    "type": "string",
                    "description": "JSON array of new 3D parts to append (for add_parts) OR animation specs [{part_id, label, keyframes, motion}] (for set_animation)",
                },
                "part_id": {"type": "string", "description": "Target part id for update_part / remove_part / set_animation"},
                "label": {"type": "string", "description": "Target part label for update_part / remove_part / set_animation"},
                "patch": {"type": "string", "description": "JSON object of fields to patch on an existing part"},
                "notes": {"type": "string", "description": "Short description/notes for the 3D scene"},
            },
            "required": ["action"],
        },
        handler=edit_3d_scene,
    )


def apply_incremental_3d_edit(orchestrator: Any, session_id: str | None, args: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Incremental SolidWorks-style 3D CAD & Keyframe Animation scene editor (never overwrites unless action=='create')."""
    sid = str(session_id or orchestrator.get_active_session_id()).strip()
    act = str(args.get("action") or "get_scene").strip().lower()
    scene = copy.deepcopy(get_session_model3d(orchestrator, sid))
    if not isinstance(scene, dict):
        scene = copy.deepcopy(DEFAULT_MODEL3D)
    objs = list(scene.get("objects") or [])

    def _parse_any(val: Any) -> Any:
        if isinstance(val, str) and val.strip():
            try:
                return json.loads(val)
            except Exception:
                return val
        return val

    def _find_idx(oid: str = "", olbl: str = "") -> int:
        tid = str(oid or "").strip().lower()
        tlb = str(olbl or "").strip().lower()
        for i, o in enumerate(objs):
            if tid and str(o.get("id") or "").strip().lower() == tid:
                return i
        for i, o in enumerate(objs):
            if tlb and str(o.get("label") or "").strip().lower() == tlb:
                return i
        for i, o in enumerate(objs):
            if tlb and tlb in str(o.get("label") or "").strip().lower():
                return i
        return -1

    if act == "get_scene":
        return scene, json.dumps(scene, ensure_ascii=False)

    if args.get("title"):
        scene["title"] = str(args["title"]).strip()[:80]
    if args.get("duration") is not None:
        try:
            scene["duration"] = max(1.0, float(args["duration"]))
        except Exception as exc:
            logger.debug("stage_tools non-fatal error: %s", exc)
    if args.get("notes"):
        scene["notes"] = str(args["notes"]).strip()[:300]

    if act == "create":
        raw_objs = _parse_any(args.get("objects") or args.get("objects_json") or [])
        if isinstance(raw_objs, list):
            new_objs = []
            for idx, o in enumerate(raw_objs):
                if isinstance(o, dict):
                    item = dict(o)
                    if not item.get("id"):
                        item["id"] = f"part_{idx + 1}_{uuid.uuid4().hex[:4]}"
                    new_objs.append(item)
            objs = new_objs
        scene["objects"] = objs
        scene["preset"] = "custom"
        saved = save_session_model3d(orchestrator, scene, sid)
        return saved, f"Created 3D scene '{saved.get('title', '3D CAD')}' ({len(objs)} parts)"

    if act in ("add_parts", "add", "add_part"):
        raw_parts = _parse_any(args.get("parts") or args.get("objects") or args.get("part") or [])
        if isinstance(raw_parts, dict):
            raw_parts = [raw_parts]
        added = 0
        if isinstance(raw_parts, list):
            for o in raw_parts:
                if isinstance(o, dict):
                    item = dict(o)
                    if not item.get("id"):
                        item["id"] = f"part_{len(objs) + 1}_{uuid.uuid4().hex[:4]}"
                    objs.append(item)
                    added += 1
        scene["objects"] = objs
        scene["preset"] = "custom"
        saved = save_session_model3d(orchestrator, scene, sid)
        return saved, f"Added {added} part(s) to existing model ({len(objs)} total parts)"

    if act in ("update_part", "patch_part", "modify_part"):
        patch = _parse_any(args.get("patch") or args.get("part") or {})
        if not isinstance(patch, dict):
            patch = {}
        target_id = str(args.get("part_id") or args.get("object_id") or patch.get("id") or "")
        target_lbl = str(args.get("label") or patch.get("label") or "")
        idx = _find_idx(target_id, target_lbl)
        if idx < 0:
            return scene, f"ERROR: Part '{target_id or target_lbl}' not found in current model"
        for k, v in patch.items():
            if k != "id" and v is not None:
                objs[idx][k] = v
        for k in ("color", "material", "metalness", "roughness", "opacity", "type", "pos", "rot", "scale", "size", "points", "bevel", "parent", "motion", "keyframes"):
            if k in args and args[k] is not None:
                objs[idx][k] = _parse_any(args[k])
        scene["objects"] = objs
        saved = save_session_model3d(orchestrator, scene, sid)
        return saved, f"Updated part '{objs[idx].get('label', objs[idx].get('id'))}' (preserved all other parts)"

    if act in ("remove_part", "delete_part"):
        target_id = str(args.get("part_id") or args.get("object_id") or "")
        target_lbl = str(args.get("label") or "")
        idx = _find_idx(target_id, target_lbl)
        if idx < 0:
            return scene, f"ERROR: Part '{target_id or target_lbl}' not found"
        removed = objs.pop(idx)
        scene["objects"] = objs
        saved = save_session_model3d(orchestrator, scene, sid)
        return saved, f"Removed part '{removed.get('label', removed.get('id'))}' ({len(objs)} parts remaining)"

    if act in ("set_animation", "animate"):
        anims = _parse_any(args.get("animations") or args.get("parts") or [])
        if isinstance(anims, dict):
            anims = [anims]
        if not anims and (args.get("part_id") or args.get("label")):
            anims = [{
                "part_id": args.get("part_id") or "",
                "label": args.get("label") or "",
                "keyframes": _parse_any(args.get("keyframes")),
                "motion": _parse_any(args.get("motion")),
            }]
        updated_cnt = 0
        if isinstance(anims, list):
            for a in anims:
                if not isinstance(a, dict):
                    continue
                idx = _find_idx(str(a.get("part_id") or a.get("id") or ""), str(a.get("label") or ""))
                if idx >= 0:
                    if a.get("keyframes") is not None:
                        objs[idx]["keyframes"] = a["keyframes"]
                    if a.get("motion") is not None:
                        objs[idx]["motion"] = a["motion"]
                    updated_cnt += 1
        scene["objects"] = objs
        saved = save_session_model3d(orchestrator, scene, sid)
        return saved, f"Configured timeline animation for {updated_cnt} part(s) (duration {saved.get('duration', 4)}s)"

    return scene, f"ERROR: Unknown action '{act}'"
