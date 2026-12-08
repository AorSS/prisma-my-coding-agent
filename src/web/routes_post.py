"""Thin HTTP POST dispatcher delegating to domain routers in src/web/routes/."""

from __future__ import annotations

from pathlib import Path
from src.web.schemas import PayloadValidationError
from typing import Any

from src.web.routes.post_chat_and_execution import handle_post_chat_and_execution
from src.web.routes.post_profiles_and_voice import handle_post_profiles_and_voice
from src.web.routes.post_rooms_and_updates import handle_post_rooms_and_updates
from src.web.routes.post_sessions_and_skills import handle_post_sessions_and_skills
from src.web.routes.post_channels_and_tunnel import handle_post_channels_and_tunnel
from src.web.routes.post_config_and_memory import handle_post_config_and_memory


def handle_post(
    self: Any,
    ctx: Any,
    *,
    STATIC_DIR: Path,
    SERVER_VERSION: str,
    PROJECT_ROOT: Path,
) -> None:
    if self._maybe_reverse_proxy():
        return
    path, _, auth_ok = self._prepare_api_request()
    if not auth_ok:
        return
    try:
        raw_bytes, body = self._read_raw_and_json()

        if handle_post_chat_and_execution(self, ctx, path, raw_bytes, body, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return
        if handle_post_profiles_and_voice(self, ctx, path, raw_bytes, body, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return
        if handle_post_rooms_and_updates(self, ctx, path, raw_bytes, body, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return
        if handle_post_sessions_and_skills(self, ctx, path, raw_bytes, body, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return
        if handle_post_channels_and_tunnel(self, ctx, path, raw_bytes, body, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return
        if handle_post_config_and_memory(self, ctx, path, raw_bytes, body, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT):
            return
        self._send_json({"error": "Not found"}, status=404)
    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
        return
    except PayloadValidationError:
        raise
    except Exception as exc:
        self._send_json({"error": str(exc)}, status=400)
