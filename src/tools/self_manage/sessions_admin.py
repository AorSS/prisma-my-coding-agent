"""Self-Management, Cross-Session/Channel Recall & Auto Self-Improvement Toolset."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from src.mcp.mcp_client import MCPServerConfig
from src.translators import list_translators




class SessionsAdminMixin:
    def manage_session(self, action: str, value: str = "") -> str:
        """List, create (new), resume, or save persistent sessions."""
        act = action.strip().lower()
        if act == "list":
            return json.dumps(self.orch.list_sessions(), ensure_ascii=False, indent=2)
        if act == "new":
            sess = self.orch.new_session(title=value or "New Session")
            return f"OK: Started new session {sess['id']} ({sess['title']}, profile={sess.get('profile_id')})."
        if act == "resume":
            try:
                sess = self.orch.resume_session(value)
                return f"OK: Resumed session {sess['id']} ({sess['title']}, {sess.get('message_count', 0)} messages)."
            except FileNotFoundError as exc:
                return f"ERROR: {exc}"
        if act == "save":
            sess = self.orch.save_session()
            return f"OK: Saved session {sess['id']}."
        return f"ERROR: Unknown session action '{action}'. Use: list, new, resume, save."

    def list_sessions_history(
        self,
        profile_id: str = "",
        channel: str = "",
        limit: int = 15,
    ) -> str:
        """List past sessions across Web, TUI, and Bot Channels (Telegram/LINE/Facebook/Custom)."""
        items = self.orch.session_manager.list_sessions(
            profile_id=profile_id or None,
            channel=channel or None,
        )[: max(1, min(int(limit or 15), 50))]
        return json.dumps(
            {"active_session_id": self.orch.get_active_session_id(), "sessions": items},
            ensure_ascii=False,
            indent=2,
        )

    def search_sessions_history(
        self,
        query: str,
        profile_id: str = "",
        channel: str = "",
    ) -> str:
        """Search text across ALL past sessions and bot channels so the user never has to repeat context."""
        matches = self.orch.session_manager.search_sessions(
            query=query,
            profile_id=profile_id or None,
            channel=channel or None,
        )
        if not matches:
            return f"ไม่พบข้อความที่ตรงกับ '{query}' ใน session หรือ channel ใดๆ"
        return json.dumps(matches, ensure_ascii=False, indent=2)

    def read_session_history(self, session_id: str, last_n: int = 20) -> str:
        """Read recent messages from any past session or bot channel without switching the active session."""
        try:
            return self.orch.session_manager.read_session_transcript(
                session_id=session_id,
                last_n=int(last_n or 20),
            )
        except FileNotFoundError as exc:
            return f"ERROR: {exc}"

