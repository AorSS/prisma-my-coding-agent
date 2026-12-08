"""Prisma Phase 1 Desktop Control & Computer Use Tool (`desktop_control`).

Implements See -> Batch Act -> Verify with normalized 0..1000 coordinates,
ExecutionController Kill Switch & Approval Gates, perceptual diff stall detection,
and thread-local frame handoff so Vision payloads enter via Canonical IR `images`
without bloating `role: "tool"` or `Work Scratchpad`.
"""

from __future__ import annotations

import base64
import json
import logging
import re
import threading
import time
from pathlib import Path
from typing import Any

from src.tools.desktop_os_adapter import DesktopOSAdapter, compute_frame_diff
from src.tools.registry import ToolRegistry

logger = logging.getLogger("prisma.desktop_tools")

_THREAD_STATE = threading.local()

_DESTRUCTIVE_HOTKEYS: set[tuple[str, ...]] = {
    ("ctrl", "w"),
    ("alt", "f4"),
    ("command", "q"),
    ("cmd", "q"),
    ("ctrl", "shift", "delete"),
    ("ctrl", "alt", "delete"),
    ("ctrl", "alt", "del"),
}

_SENSITIVE_WINDOW_KEYWORDS = (
    "1password",
    "bitwarden",
    "keepass",
    "keychain",
    "password",
    "bank",
    "wallet",
)


def set_pending_desktop_frame(frame: dict[str, Any] | None) -> None:
    _THREAD_STATE.pending_frame = frame


def pop_pending_desktop_frame() -> dict[str, Any] | None:
    frame = getattr(_THREAD_STATE, "pending_frame", None)
    _THREAD_STATE.pending_frame = None
    return frame


def set_desktop_ctrl(ctrl: Any) -> Any:
    prev = getattr(_THREAD_STATE, "active_ctrl", None)
    _THREAD_STATE.active_ctrl = ctrl
    return prev


def get_desktop_ctrl() -> Any:
    return getattr(_THREAD_STATE, "active_ctrl", None)


class DesktopTools:
    """Stateful session-aware controller for `desktop_control`."""

    MAX_BATCH_STEPS = 8
    STALL_DIFF_THRESHOLD = 0.008

    def __init__(self, orchestrator: Any = None, adapter: DesktopOSAdapter | None = None) -> None:
        self.orchestrator = orchestrator
        self.adapter = adapter or DesktopOSAdapter()
        self._lock = threading.Lock()
        self._last_thumb_by_sid: dict[str, bytes] = {}
        self._zero_diff_streak_by_sid: dict[str, int] = {}

    def _active_sid(self) -> str:
        try:
            from src.tools.memory_tools import get_memory_tool_context
            sid, _ = get_memory_tool_context()
            if sid:
                return str(sid)
        except Exception as exc:
            logger.debug("get_memory_tool_context unavailable: %s", exc)
        if self.orchestrator is not None:
            try:
                return str(self.orchestrator.get_active_session_id() or "default")
            except Exception as exc:
                logger.debug("get_active_session_id fallback: %s", exc)
        return "default"

    def _is_enabled(self) -> bool:
        if self.orchestrator is None:
            return True
        cfg = getattr(self.orchestrator, "config", None)
        dc_cfg = getattr(cfg, "desktop_control", None) if cfg is not None else None
        if isinstance(dc_cfg, dict) and "enabled" in dc_cfg:
            return bool(dc_cfg["enabled"])
        if dc_cfg is not None and hasattr(dc_cfg, "enabled"):
            return bool(dc_cfg.enabled)
        return True

    def _check_stop(self, ctrl: Any) -> str | None:
        if ctrl is not None:
            try:
                if ctrl.is_stopped():
                    return "BLOCKED: Desktop control aborted by ExecutionController Kill Switch."
            except Exception as exc:
                logger.debug("ctrl.is_stopped check failed: %s", exc)
        return None

    def _guard_sensitive(self, ctrl: Any, action: str, keys: list[str] | None = None, text: str = "") -> str | None:
        win = ""
        try:
            win = str(self.adapter.get_active_window_title() or "").lower()
        except Exception as exc:
            logger.debug("active_window check skipped: %s", exc)

        if any(kw in win for kw in _SENSITIVE_WINDOW_KEYWORDS) and action not in ("doctor", "screenshot"):
            if ctrl is not None and hasattr(ctrl, "request_approval"):
                ok = ctrl.request_approval(
                    "desktop_sensitive",
                    f"{action} on sensitive window '{win[:80]}'",
                    detail="AI requested desktop input on a sensitive window.",
                )
                if not ok:
                    return "PERMISSION_DENIED: User denied desktop input on sensitive window."

        if keys:
            norm_combo = tuple(str(k or "").strip().lower() for k in keys if str(k or "").strip())
            if norm_combo in _DESTRUCTIVE_HOTKEYS and ctrl is not None and hasattr(ctrl, "request_approval"):
                ok = ctrl.request_approval(
                    "desktop_hotkey",
                    "+".join(norm_combo),
                    detail="AI requested a potentially destructive desktop hotkey.",
                )
                if not ok:
                    return f"PERMISSION_DENIED: User denied hotkey {'+'.join(norm_combo)}."

        low_txt = str(text or "").lower()
        if any(pat in low_txt for pat in ("sudo ", "rm -rf", "mkfs.", "shutdown")) and ctrl is not None and hasattr(ctrl, "request_approval"):
            ok = ctrl.request_approval(
                "desktop_sensitive",
                f"type: {text[:80]}",
                detail="AI requested typing a privileged or destructive shell command into GUI.",
            )
            if not ok:
                return "PERMISSION_DENIED: User denied typing privileged command."
        return None

    def _execute_single_step(self, step: dict[str, Any], ctrl: Any) -> tuple[dict[str, Any], str | None]:
        act = str(step.get("action") or "").strip().lower()
        keys = step.get("keys")
        if isinstance(keys, str):
            keys = [k.strip() for k in keys.replace("+", ",").split(",") if k.strip()]

        err = self._guard_sensitive(ctrl, act, keys=keys if isinstance(keys, list) else None, text=str(step.get("text") or ""))
        if err:
            return {}, err

        if act == "click":
            px, py = self.adapter.click(step.get("x", 500), step.get("y", 500), button=str(step.get("button") or "left"), clicks=1)
            return {"action": "click", "px": [px, py]}, None
        if act == "double_click":
            px, py = self.adapter.click(step.get("x", 500), step.get("y", 500), button="left", clicks=2)
            return {"action": "double_click", "px": [px, py]}, None
        if act == "right_click":
            px, py = self.adapter.click(step.get("x", 500), step.get("y", 500), button="right", clicks=1)
            return {"action": "right_click", "px": [px, py]}, None
        if act == "move":
            px, py = self.adapter.move(step.get("x", 500), step.get("y", 500))
            return {"action": "move", "px": [px, py]}, None
        if act == "drag":
            x1, y1, x2, y2 = self.adapter.drag(step.get("x", 500), step.get("y", 500), step.get("x2", 500), step.get("y2", 500))
            return {"action": "drag", "px": [x1, y1, x2, y2]}, None
        if act == "type":
            mode = self.adapter.type_text(str(step.get("text") or ""), press_enter=bool(step.get("press_enter", False)))
            return {"action": "type", "length": len(str(step.get("text") or "")), "mode": mode}, None
        if act == "key":
            key_name = str(step.get("key") or "")
            self.adapter.press_key(key_name)
            return {"action": "key", "key": key_name}, None
        if act == "hotkey":
            if not isinstance(keys, list) or not keys:
                return {}, "ERROR: hotkey requires non-empty 'keys' list (e.g. ['ctrl', 'l'])."
            self.adapter.hotkey(keys)
            return {"action": "hotkey", "keys": keys}, None
        if act == "scroll":
            clicks = int(step.get("clicks", -3))
            self.adapter.scroll(clicks, x_norm=step.get("x"), y_norm=step.get("y"))
            return {"action": "scroll", "clicks": clicks}, None
        if act == "wait":
            ms = int(step.get("ms", 300))
            self.adapter.sleep_ms(ms)
            return {"action": "wait", "ms": min(5000, max(0, ms))}, None

        return {}, f"ERROR: Unsupported desktop action '{act}'."

    def _capture_and_stage_frame(
        self,
        sid: str,
        action_label: str,
        grid: bool = False,
        region: list[int] | None = None,
    ) -> dict[str, Any]:
        b64, meta, thumb = self.adapter.capture_screen(
            draw_cursor=True,
            draw_grid=bool(grid),
            region=region,
        )
        with self._lock:
            prev_thumb = self._last_thumb_by_sid.get(sid)
            diff_score = compute_frame_diff(prev_thumb, thumb)
            self._last_thumb_by_sid[sid] = thumb
            if prev_thumb is not None and action_label != "screenshot" and diff_score < self.STALL_DIFF_THRESHOLD:
                streak = self._zero_diff_streak_by_sid.get(sid, 0) + 1
            else:
                streak = 0
            self._zero_diff_streak_by_sid[sid] = streak

        caption = (
            f"[Desktop Frame action={action_label} size={meta['width']}x{meta['height']} "
            f"cursor={meta['cursor_norm']} diff={diff_score} window={meta.get('active_window') or 'unknown'}]"
        )
        set_pending_desktop_frame({"b64": b64, "caption": caption, "meta": meta})
        chat_url = ""
        chat_md = ""
        try:
            mem_dir = getattr(self.orchestrator, "memory_dir", None) if self.orchestrator is not None else None
            if mem_dir and b64:
                safe_sid = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(sid or "default")) or "default"
                up_dir = Path(mem_dir) / "uploads" / safe_sid
                up_dir.mkdir(parents=True, exist_ok=True)
                fname = f"desktop_{int(time.time() * 1000)}.png"
                (up_dir / fname).write_bytes(base64.b64decode(b64))
                chat_url = f"/api/uploads/{safe_sid}/{fname}"
                chat_md = f"![Desktop Screenshot]({chat_url})"
        except Exception as exc:
            logger.debug("desktop screenshot upload staging skipped: %s", exc)
        out = {
            "diff_score": diff_score,
            "zero_diff_streak": streak,
            "frame": meta,
        }
        if chat_url:
            out["chat_image_url"] = chat_url
            out["chat_markdown"] = chat_md
        if streak >= 2:
            out["stall_warning"] = (
                "Screen did not change across 2 consecutive actions. "
                "Stop repeating the same click; try a keyboard shortcut (Alt+Tab, Ctrl+L), run_shell, or ask the user."
            )
        return out

    def desktop_control(
        self,
        action: str = "screenshot",
        x: int | None = None,
        y: int | None = None,
        x2: int | None = None,
        y2: int | None = None,
        text: str = "",
        key: str = "",
        keys: list[str] | str | None = None,
        button: str = "left",
        clicks: int = -3,
        ms: int = 300,
        press_enter: bool = False,
        grid: bool = False,
        region: list[int] | None = None,
        steps: list[dict[str, Any]] | str | None = None,
        capture_after: bool = True,
    ) -> str:
        """Execute cross-platform desktop inspection or batched GUI input on a 0..1000 normalized grid."""
        if not self._is_enabled():
            return "ERROR: desktop_control is disabled in configuration (desktop_control.enabled=false)."

        ctrl = get_desktop_ctrl()
        stopped_msg = self._check_stop(ctrl)
        if stopped_msg:
            return stopped_msg

        act = str(action or "screenshot").strip().lower()
        sid = self._active_sid()

        if act == "doctor":
            return json.dumps(self.adapter.doctor(), ensure_ascii=False)

        if act == "screenshot":
            try:
                frame_info = self._capture_and_stage_frame(sid, "screenshot", grid=grid, region=region)
                return json.dumps({"ok": True, "action": "screenshot", **frame_info}, ensure_ascii=False)
            except Exception as exc:
                return f"ERROR: Desktop screenshot failed: {exc}"

        if act == "batch":
            parsed_steps = steps
            if isinstance(parsed_steps, str):
                try:
                    parsed_steps = json.loads(parsed_steps)
                except ValueError as exc:
                    return f"ERROR: Invalid JSON in 'steps': {exc}"
            if not isinstance(parsed_steps, list) or not parsed_steps:
                return "ERROR: batch requires a non-empty list of step dicts."
            if len(parsed_steps) > self.MAX_BATCH_STEPS:
                return f"ERROR: batch supports at most {self.MAX_BATCH_STEPS} steps per call (got {len(parsed_steps)})."

            receipts: list[dict[str, Any]] = []
            for idx, sub in enumerate(parsed_steps):
                stopped_msg = self._check_stop(ctrl)
                if stopped_msg:
                    return f"{stopped_msg} (aborted at batch step {idx + 1}/{len(parsed_steps)})"
                if not isinstance(sub, dict):
                    return f"ERROR: batch step {idx + 1} must be an object."
                rec, err = self._execute_single_step(sub, ctrl)
                if err:
                    return f"{err} (at batch step {idx + 1})"
                receipts.append(rec)

            self.adapter.sleep_ms(180)
            result_payload: dict[str, Any] = {"ok": True, "action": "batch", "executed_steps": receipts}
            if capture_after:
                try:
                    result_payload.update(self._capture_and_stage_frame(sid, "batch", grid=grid))
                except Exception as exc:
                    result_payload["capture_warning"] = str(exc)
            return json.dumps(result_payload, ensure_ascii=False)

        single_step: dict[str, Any] = {
            "action": act,
            "x": x if x is not None else 500,
            "y": y if y is not None else 500,
            "x2": x2 if x2 is not None else 500,
            "y2": y2 if y2 is not None else 500,
            "text": text,
            "key": key,
            "keys": keys,
            "button": button,
            "clicks": clicks,
            "ms": ms,
            "press_enter": press_enter,
        }
        rec, err = self._execute_single_step(single_step, ctrl)
        if err:
            return err

        if act != "wait":
            self.adapter.sleep_ms(150)

        result_payload = {"ok": True, **rec}
        if capture_after and act != "wait":
            try:
                result_payload.update(self._capture_and_stage_frame(sid, act, grid=grid))
            except Exception as exc:
                result_payload["capture_warning"] = str(exc)
        return json.dumps(result_payload, ensure_ascii=False)


def register_desktop_tools(registry: ToolRegistry, orchestrator: Any = None, adapter: DesktopOSAdapter | None = None) -> DesktopTools:
    """Register `desktop_control` on the provided ToolRegistry."""
    tools = DesktopTools(orchestrator=orchestrator, adapter=adapter)
    registry.register(
        name="desktop_control",
        description=(
            "Control the host desktop GUI via normalized 0..1000 coordinates (`See -> Batch Act -> Verify`). "
            "Supports `doctor`, `screenshot`, `click`, `double_click`, `right_click`, `move`, `drag`, `type`, `key`, `hotkey`, `scroll`, `wait`, and `batch` (up to 8 steps). "
            "Prefer `run_shell` or file tools when a task does not require GUI interaction."
        ),
        parameters={
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "description": "doctor | screenshot | click | double_click | right_click | move | drag | type | key | hotkey | scroll | wait | batch",
                },
                "x": {"type": "integer", "description": "Normalized X coordinate (0..1000)"},
                "y": {"type": "integer", "description": "Normalized Y coordinate (0..1000)"},
                "x2": {"type": "integer", "description": "Target normalized X for drag (0..1000)"},
                "y2": {"type": "integer", "description": "Target normalized Y for drag (0..1000)"},
                "text": {"type": "string", "description": "Text to type (supports Thai/Unicode via clipboard paste)"},
                "key": {"type": "string", "description": "Single key name (e.g. 'enter', 'tab', 'escape')"},
                "keys": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Key combination for hotkey (e.g. ['ctrl', 'l'])",
                },
                "button": {"type": "string", "description": "Mouse button: left | right | middle"},
                "clicks": {"type": "integer", "description": "Scroll amount (negative scrolls down, positive scrolls up)"},
                "ms": {"type": "integer", "description": "Wait duration in milliseconds (max 5000)"},
                "press_enter": {"type": "boolean", "description": "Press Enter after typing text"},
                "grid": {"type": "boolean", "description": "Overlay 100-unit 0..1000 grid on captured screenshot"},
                "region": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Optional [x1, y1, x2, y2] normalized crop region for zoomed screenshot",
                },
                "steps": {
                    "type": "array",
                    "items": {"type": "object"},
                    "description": "List of up to 8 step objects for action='batch'",
                },
                "capture_after": {"type": "boolean", "description": "Auto-capture verification screenshot after action (default true)"},
            },
            "required": ["action"],
        },
        handler=tools.desktop_control,
    )
    return tools
