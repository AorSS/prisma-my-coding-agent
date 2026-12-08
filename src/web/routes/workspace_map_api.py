"""3D Workspace file-map and file-preview GET routes."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import time
import urllib.parse
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import yaml

from src.web.middleware import apply_standard_security_headers
from src.web.template_engine import render_html_template


def handle_workspace_map_get(
    self: Any,
    ctx: Any,
    path: str,
    qs: dict[str, Any],
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> bool:
    if path == "/api/workspace/file-map":
        ws = ctx.orchestrator.workspace_root.resolve()
        req_prof = (qs.get("profile") or [""])[0].strip().lower()
        req_sid = (qs.get("session_id") or [""])[0].strip() or ctx.orchestrator.get_active_session_id()
        req_folder = (qs.get("folder") or [""])[0].strip().strip("/")
        req_root = (qs.get("root_dir") or [""])[0].strip()
        req_msg_idx_str = (qs.get("msg_index") or [""])[0].strip()

        # Collect traces either from a specific clicked message (`msg_index`) or from active execution + latest message traces
        touched: dict[str, dict[str, Any]] = {}
        explored_dirs: list[str] = []
        ctrl_snap = ctx.get_controller(req_sid).snapshot()
        ctrl_prof = str(ctrl_snap.get("profile_id") or ctx.orchestrator.active_profile).lower()

        def _ingest_traces(traces_list: list[dict[str, Any]], prof_label: str) -> None:
            for tr in (traces_list or []):
                tname = str(tr.get("tool") or tr.get("name") or "").lower()
                args = tr.get("args") or tr.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        args = {}
                if not isinstance(args, dict):
                    args = {}
                raw_p = str(
                    args.get("path")
                    or args.get("file_path")
                    or args.get("directory")
                    or args.get("dir_path")
                    or args.get("target")
                    or ""
                ).strip()
                if not raw_p:
                    continue
                p_exp = Path(os.path.expanduser(raw_p))
                p_abs = p_exp.resolve() if p_exp.is_absolute() else (ws / p_exp).resolve()
                if p_abs.is_dir():
                    explored_dirs.append(str(p_abs))
                else:
                    if p_abs.parent.is_dir():
                        explored_dirs.append(str(p_abs.parent))
                    status = "editing" if any(k in tname for k in ("write", "edit", "patch", "replace", "create")) else "reading"
                    touched[str(p_abs)] = {
                        "path": str(p_abs),
                        "rel_hint": raw_p,
                        "name": p_abs.name,
                        "status": status,
                        "profile": prof_label,
                        "session_id": req_sid,
                        "diff": str(tr.get("diff") or ""),
                        "tool": tname,
                    }

        msgs_l1 = list(ctx.orchestrator.memory.l1_messages)
        if req_msg_idx_str.isdigit():
            idx_i = int(req_msg_idx_str)
            if 0 <= idx_i < len(msgs_l1):
                m_obj = msgs_l1[idx_i]
                _ingest_traces(m_obj.get("_tool_traces") or [], req_prof or ctx.orchestrator.active_profile)
        else:
            if not req_prof or req_prof == ctrl_prof:
                _ingest_traces(ctrl_snap.get("tool_traces") or [], ctrl_prof)
            # Also pull latest assistant message with tool_traces in this session so finished explorations stay visible!
            if not touched and not explored_dirs:
                for m_obj in reversed(msgs_l1):
                    if m_obj.get("role") == "assistant" and m_obj.get("_tool_traces"):
                        _ingest_traces(m_obj.get("_tool_traces") or [], req_prof or ctx.orchestrator.active_profile)
                        break

        # Decide scan root: explicit root_dir > explored external/sub dir > workspace root
        allow_ext = bool(getattr(ctx.orchestrator.config.security, "allow_external_read", False))
        scan_root = ws
        if req_root:
            cand = Path(os.path.expanduser(req_root)).resolve()
            if cand.is_dir() and (str(cand).startswith(str(ws)) or allow_ext):
                scan_root = cand
        elif explored_dirs:
            # Prefer the most recent explored directory if it's outside ws (with permission) or a distinct subfolder
            cand = Path(explored_dirs[-1]).resolve()
            if cand.is_dir() and (str(cand).startswith(str(ws)) or allow_ext):
                # If it's a deep child inside ws, keep ws so full folder context stays visible; if external, switch scan_root!
                if not str(cand).startswith(str(ws)):
                    scan_root = cand

        skip_dirs = {
            ".git", "__pycache__", "node_modules", ".venv", "venv",
            "workspace_memory", ".pytest_cache", "dist", "build",
            "_internal", "backups", ".backup",
        }
        clusters: dict[str, list[dict[str, Any]]] = {}
        seen_paths: set[str] = set()
        file_limit = 160 if req_folder else 120
        collected = 0
        for root, dirs, files in os.walk(scan_root):
            dirs[:] = sorted(
                d for d in dirs
                if d not in skip_dirs and not d.startswith(".") and not (Path(root) == ws and d == ws.name)
            )
            rel_dir = Path(root).relative_to(scan_root).as_posix()
            # Limit depth on large external directories unless drilled down
            if scan_root != ws and not req_folder and rel_dir != "." and rel_dir.count("/") >= 2:
                dirs[:] = []
                continue
            top_folder = "root" if rel_dir == "." else rel_dir.split("/")[0]
            if req_folder:
                if req_folder == "root":
                    if rel_dir != ".":
                        continue
                elif not (rel_dir == req_folder or rel_dir.startswith(req_folder + "/")):
                    continue
                cluster_key = req_folder
            else:
                cluster_key = top_folder
            for fn in sorted(files):
                if fn.startswith(".") or fn.endswith((".pyc", ".pyo", ".bak", ".tmp")):
                    continue
                abs_f = str((Path(root) / fn).resolve())
                rel_file = fn if rel_dir == "." else f"{rel_dir}/{fn}"
                if abs_f in seen_paths:
                    continue
                seen_paths.add(abs_f)
                ext = Path(fn).suffix.lower().lstrip(".")
                clusters.setdefault(cluster_key, []).append({
                    "name": fn,
                    "path": abs_f if scan_root != ws else rel_file,
                    "abs_path": abs_f,
                    "folder": cluster_key,
                    "subpath": rel_dir,
                    "ext": ext,
                })
                collected += 1
                if collected >= file_limit:
                    break
            if collected >= file_limit:
                break

        # Ensure every touched file appears on the 3D Map even if outside scan depth!
        touched_out: list[dict[str, Any]] = []
        for abs_k, tinfo in touched.items():
            p_obj = Path(abs_k)
            try:
                rel_from_root = p_obj.relative_to(scan_root).as_posix()
                disp_path = abs_k if scan_root != ws else rel_from_root
                ck = "root" if "/" not in rel_from_root else rel_from_root.split("/")[0]
            except Exception:
                disp_path = abs_k
                ck = p_obj.parent.name or "external"
            t_copy = dict(tinfo)
            t_copy["path"] = disp_path
            t_copy["abs_path"] = abs_k
            touched_out.append(t_copy)
            if abs_k not in seen_paths and (not req_folder or req_folder == ck):
                seen_paths.add(abs_k)
                clusters.setdefault(ck, []).insert(0, {
                    "name": p_obj.name,
                    "path": disp_path,
                    "abs_path": abs_k,
                    "folder": ck,
                    "subpath": ck,
                    "ext": p_obj.suffix.lower().lstrip("."),
                })

        cluster_list = [
            {"folder": k, "total_files": len(v), "files": v if req_folder else v[:24]}
            for k, v in sorted(clusters.items(), key=lambda kv: (kv[0] == "root", kv[0]))
        ]
        self._send_json({
            "workspace": ws.name,
            "scan_root": str(scan_root),
            "scan_root_label": scan_root.name or str(scan_root),
            "is_external_root": scan_root != ws,
            "session_id": req_sid,
            "profile": req_prof or ctx.orchestrator.active_profile,
            "focused_folder": req_folder,
            "msg_index": int(req_msg_idx_str) if req_msg_idx_str.isdigit() else None,
            "clusters": cluster_list[:16],
            "touched": touched_out,
        })
        return True

    if path == "/api/workspace/file-preview":
        rel = (qs.get("path") or [""])[0].strip()
        ws = ctx.orchestrator.workspace_root.resolve()
        allow_ext = bool(getattr(ctx.orchestrator.config.security, "allow_external_read", False))
        p_raw = Path(os.path.expanduser(rel)) if rel else None
        target = (p_raw.resolve() if (p_raw and p_raw.is_absolute()) else (ws / rel).resolve()) if rel else None
        allowed = bool(target and target.is_file() and (str(target).startswith(str(ws)) or allow_ext))
        if not allowed:
            self._send_json({"ok": False, "error": "File not found or external read permission denied"}, status=404)
            return True
        try:
            content = target.read_text(encoding="utf-8", errors="replace")
            if len(content) > 24000:
                content = content[:24000] + "\n... (truncated to first 24,000 characters)"
            self._send_json({"ok": True, "path": str(target), "content": content, "lines": content.count("\n") + 1})
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, status=500)
        return True


    return False
