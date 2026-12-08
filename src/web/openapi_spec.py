"""Prisma Core API OpenAPI 3.1 Specification Generator & Interactive Docs Explorer (Phase 2 — v142)."""

from __future__ import annotations

import re
from typing import Any


def _path_params(path: str) -> list[dict[str, Any]]:
    """Extract {param} segments from an OpenAPI path and emit valid path parameter objects."""
    params: list[dict[str, Any]] = []
    for name in re.findall(r"\{([a-zA-Z0-9_]+)\}", path):
        params.append(
            {
                "name": name,
                "in": "path",
                "required": True,
                "schema": {"type": "string"},
                "description": f"Identifier for {name}",
            }
        )
    return params


def _json_body(schema_ref: str | dict[str, Any], required: bool = True) -> dict[str, Any]:
    schema = {"$ref": f"#/components/schemas/{schema_ref}"} if isinstance(schema_ref, str) else schema_ref
    return {
        "required": required,
        "content": {
            "application/json": {
                "schema": schema,
            }
        },
    }


def _json_resp(description: str, schema_ref: str | dict[str, Any] | None = None) -> dict[str, Any]:
    if schema_ref is None:
        schema: dict[str, Any] = {"type": "object", "additionalProperties": True}
    elif isinstance(schema_ref, str):
        schema = {"$ref": f"#/components/schemas/{schema_ref}"}
    else:
        schema = schema_ref
    return {
        "description": description,
        "content": {
            "application/json": {
                "schema": schema,
            }
        },
    }


def _op(
    path: str,
    summary: str,
    tag: str,
    *,
    operation_id: str | None = None,
    description: str = "",
    query_params: list[tuple[str, str, bool, str]] | None = None,
    body_schema: str | dict[str, Any] | None = None,
    body_required: bool = True,
    resp_schema: str | dict[str, Any] | None = None,
    resp_desc: str = "Successful response",
    public: bool = False,
    content_type: str = "application/json",
) -> dict[str, Any]:
    params = _path_params(path)
    for qname, qtype, qreq, qdesc in (query_params or []):
        params.append(
            {
                "name": qname,
                "in": "query",
                "required": qreq,
                "schema": {"type": qtype},
                "description": qdesc,
            }
        )
    op: dict[str, Any] = {
        "tags": [tag],
        "summary": summary,
        "responses": {
            "200": (
                _json_resp(resp_desc, resp_schema)
                if content_type == "application/json"
                else {
                    "description": resp_desc,
                    "content": {content_type: {"schema": {"type": "string"}}},
                }
            ),
            "401": _json_resp("Unauthorized — missing or invalid API key", "ErrorResponse"),
        },
    }
    if operation_id:
        op["operationId"] = operation_id
    if description:
        op["description"] = description
    if params:
        op["parameters"] = params
    if body_schema is not None:
        op["requestBody"] = _json_body(body_schema, required=body_required)
    if public:
        op["security"] = []
    return op


def _build_schemas() -> dict[str, Any]:
    return {
        "ErrorResponse": {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean", "example": False},
                "code": {"type": "string", "example": "UNAUTHORIZED"},
                "error": {"type": "string"},
                "request_id": {"type": "string"},
            },
            "required": ["error"],
        },
        "OkResponse": {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean", "example": True},
                "message": {"type": "string"},
            },
        },
        "HealthResponse": {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean"},
                "service": {"type": "string", "example": "prisma-core-api"},
                "version": {"type": "string", "example": "v168"},
                "api_version": {"type": "string", "example": "v1"},
                "headless": {"type": "boolean"},
                "active_profile": {"type": "string"},
                "active_session_id": {"type": "string"},
                "running_sessions": {"type": "integer"},
                "voice_jobs_running": {"type": "integer"},
                "openapi": {"type": "string", "example": "/api/v1/openapi.json"},
                "docs": {"type": "string", "example": "/api/v1/docs"},
                "timestamp": {"type": "string", "format": "date-time"},
            },
            "required": ["ok", "service", "version", "api_version"],
        },
        "CoreApiKeySummary": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "masked_key": {"type": "string"},
                "scopes": {"type": "array", "items": {"type": "string"}},
                "enabled": {"type": "boolean"},
                "created_at": {"type": "string"},
            },
        },
        "CoreApiConfig": {
            "type": "object",
            "properties": {
                "require_auth_all": {"type": "boolean"},
                "require_auth_remote": {"type": "boolean"},
                "cors_allowed_origins": {"type": "array", "items": {"type": "string"}},
                "keys": {"type": "array", "items": {"$ref": "#/components/schemas/CoreApiKeySummary"}},
            },
        },
        "CoreApiConfigUpdateRequest": {
            "type": "object",
            "properties": {
                "require_auth_all": {"type": "boolean"},
                "require_auth_remote": {"type": "boolean"},
                "auth_enabled": {"type": "boolean", "description": "Alias for require_auth_remote"},
                "allow_localhost_bypass": {"type": "boolean", "description": "Alias for !require_auth_all"},
                "cors_allowed_origins": {"type": "array", "items": {"type": "string"}},
            },
        },
        "CreateApiKeyRequest": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "example": "Prisma Flutter App"},
                "scopes": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["read", "chat", "voice", "admin"]},
                    "example": ["read", "chat", "voice"],
                },
            },
        },
        "CreateApiKeyResponse": {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean"},
                "key": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "name": {"type": "string"},
                        "key": {"type": "string", "description": "Full plaintext API key (returned once on creation)"},
                        "scopes": {"type": "array", "items": {"type": "string"}},
                        "enabled": {"type": "boolean"},
                        "created_at": {"type": "string"},
                    },
                },
                "core_api": {"$ref": "#/components/schemas/CoreApiConfig"},
            },
        },
        "AttachmentInput": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "mime_type": {"type": "string"},
                "content_base64": {"type": "string"},
                "text_content": {"type": "string"},
            },
            "required": ["name"],
        },
        "ChatRequest": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "example": "ช่วยเช็กสถานะโปรเจกต์ให้หน่อย"},
                "role": {"type": "string", "example": "prisma"},
                "session_id": {"type": "string"},
                "mode": {"type": "string", "enum": ["chat", "plan", "auto"]},
                "depth": {"type": "string", "enum": ["fast", "balanced", "deep"]},
                "async": {"type": "boolean", "default": True},
                "enqueue": {"type": "boolean", "default": False},
                "attachments": {"type": "array", "items": {"$ref": "#/components/schemas/AttachmentInput"}},
            },
            "required": ["message"],
        },
        "ChatResponse": {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean"},
                "async": {"type": "boolean"},
                "job_id": {"type": "string"},
                "session_id": {"type": "string"},
                "reply": {"type": "string"},
                "role": {"type": "string"},
                "tool_traces": {"type": "array", "items": {"type": "object", "additionalProperties": True}},
            },
        },
        "ExecutionSnapshot": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
                "state": {"type": "string", "enum": ["idle", "running", "paused", "awaiting_approval", "stopped", "error"]},
                "is_running": {"type": "boolean"},
                "is_paused": {"type": "boolean"},
                "current_phase": {"type": "string"},
                "detail": {"type": "string"},
                "elapsed_s": {"type": "number"},
                "version": {"type": "integer"},
                "pending_approval": {"type": ["object", "null"], "additionalProperties": True},
                "tool_traces": {"type": "array", "items": {"type": "object", "additionalProperties": True}},
            },
        },
        "ApprovalDecisionRequest": {
            "type": "object",
            "properties": {
                "approved": {"type": "boolean"},
                "allow_always": {"type": "boolean", "default": False},
            },
            "required": ["approved"],
        },
        "SteerRequest": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "only_if_running": {"type": "boolean", "default": False},
            },
            "required": ["text"],
        },
        "SessionSummary": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "title": {"type": "string"},
                "profile_id": {"type": "string"},
                "channel": {"type": "string"},
                "pinned": {"type": "boolean"},
                "updated_at": {"type": "string"},
                "message_count": {"type": "integer"},
            },
        },
        "CreateSessionRequest": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "example": "Mobile Chat"},
                "profile_id": {"type": "string", "example": "prisma"},
                "channel": {"type": "string", "example": "mobile"},
            },
        },
        "ProfileSummary": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "description": {"type": "string"},
                "avatar": {"type": "object", "additionalProperties": True},
            },
        },
        "CreateProfileRequest": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["name"],
        },
        "VoiceSessionRequest": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
            },
        },
        "VoiceSessionCredentials": {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean"},
                "provider": {"type": "string"},
                "model": {"type": "string"},
                "ws_url": {"type": "string"},
                "voice_name": {"type": "string"},
                "system_instruction": {"type": "string"},
                "tools": {"type": "array", "items": {"type": "object", "additionalProperties": True}},
            },
        },
        "VoiceToolExecRequest": {
            "type": "object",
            "properties": {
                "tool": {"type": "string", "example": "dispatch_voice_job"},
                "args": {"type": "object", "additionalProperties": True},
                "profile": {"type": "string"},
                "session_id": {"type": "string"},
            },
            "required": ["tool"],
        },
        "VoiceJob": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "title": {"type": "string"},
                "task": {"type": "string"},
                "profile_id": {"type": "string"},
                "session_id": {"type": "string"},
                "status": {"type": "string", "enum": ["running", "awaiting_approval", "done", "error"]},
                "reply": {"type": "string"},
                "error": {"type": "string"},
                "pending_approval": {"type": ["object", "null"], "additionalProperties": True},
                "created_at": {"type": "string"},
                "finished_at": {"type": "string"},
            },
        },
        "VoiceJobApproveRequest": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string"},
                "approved": {"type": "boolean"},
                "allow_always": {"type": "boolean", "default": False},
            },
            "required": ["job_id", "approved"],
        },
        "CreateRoomRequest": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "members": {"type": "array", "items": {"type": "string"}},
            },
        },
        "RoomChatRequest": {
            "type": "object",
            "properties": {
                "message": {"type": "string"},
            },
            "required": ["message"],
        },
        "CronJobCreateRequest": {
            "type": "object",
            "properties": {
                "profile_id": {"type": "string"},
                "name": {"type": "string"},
                "prompt": {"type": "string"},
                "schedule_type": {"type": "string", "enum": ["daily", "interval", "cron", "weekly"]},
                "schedule_value": {"type": "string"},
                "weekdays": {"type": "string"},
                "enabled": {"type": "boolean", "default": True},
                "notify_channel": {"type": "string"},
                "notify_chat_id": {"type": "string"},
            },
            "required": ["name", "prompt"],
        },
    }


def _build_paths() -> dict[str, dict[str, Any]]:
    paths: dict[str, dict[str, Any]] = {}

    def add(path: str, method: str, spec: dict[str, Any]) -> None:
        paths.setdefault(path, {})[method.lower()] = spec

    # --- Core & Health ---
    add("/api/v1/health", "get", _op("/api/v1/health", "Health check & server readiness", "Core & Health", operation_id="getHealth", resp_schema="HealthResponse", public=True))
    add("/api/v1/version", "get", _op("/api/v1/version", "Get Prisma server version", "Core & Health", operation_id="getVersion", public=True))
    add("/api/v1/openapi.json", "get", _op("/api/v1/openapi.json", "Download OpenAPI 3.1 JSON specification", "Core & Health", operation_id="getOpenApiSpec", public=True))
    add("/api/v1/docs", "get", _op("/api/v1/docs", "Interactive Core API Docs & Live Explorer", "Core & Health", operation_id="getApiDocs", public=True, content_type="text/html"))
    add("/api/v1/core/config", "get", _op("/api/v1/core/config", "Get Core API auth & CORS configuration", "Core & Health", operation_id="getCoreApiConfig"))
    add("/api/v1/core/config", "put", _op("/api/v1/core/config", "Update Core API auth & CORS configuration", "Core & Health", operation_id="updateCoreApiConfig", body_schema="CoreApiConfigUpdateRequest"))
    add("/api/v1/core/keys", "post", _op("/api/v1/core/keys", "Create a new API key for mobile/app clients", "Core & Health", operation_id="createApiKey", body_schema="CreateApiKeyRequest", resp_schema="CreateApiKeyResponse"))
    add("/api/v1/core/keys/{key_id}", "delete", _op("/api/v1/core/keys/{key_id}", "Revoke an API key by ID", "Core & Health", operation_id="revokeApiKey", resp_schema="OkResponse"))

    # --- Chat & Execution ---
    add("/api/v1/state", "get", _op("/api/v1/state", "Get full hydrated state snapshot (messages, execution, models, stage)", "Chat & Execution", operation_id="getState"))
    add("/api/v1/chat", "post", _op("/api/v1/chat", "Send chat message (sync, async background, or enqueue)", "Chat & Execution", operation_id="sendChat", body_schema="ChatRequest", resp_schema="ChatResponse"))
    add("/api/v1/execution/status", "get", _op("/api/v1/execution/status", "Get current execution controller snapshot", "Chat & Execution", operation_id="getExecutionStatus", resp_schema="ExecutionSnapshot"))
    add("/api/v1/execution/stream", "get", _op("/api/v1/execution/stream", "Subscribe to real-time execution SSE stream", "Chat & Execution", operation_id="streamExecution", content_type="text/event-stream"))
    add("/api/v1/events/stream", "get", _op("/api/v1/events/stream", "Unified real-time SSE stream (execution, voice jobs, approvals, rooms) for mobile clients", "Chat & Execution", operation_id="streamUnifiedEvents", query_params=[("session_id", "string", False, "Optional room/session ID filter"), ("once", "boolean", False, "Emit initial snapshot and close immediately")], content_type="text/event-stream"))
    add("/api/v1/execution/pause", "post", _op("/api/v1/execution/pause", "Pause active agent execution", "Chat & Execution", operation_id="pauseExecution", resp_schema="ExecutionSnapshot"))
    add("/api/v1/execution/resume", "post", _op("/api/v1/execution/resume", "Resume paused agent execution", "Chat & Execution", operation_id="resumeExecution", resp_schema="ExecutionSnapshot"))
    add("/api/v1/execution/stop", "post", _op("/api/v1/execution/stop", "Stop active agent execution", "Chat & Execution", operation_id="stopExecution", resp_schema="ExecutionSnapshot"))
    add("/api/v1/execution/approve", "post", _op("/api/v1/execution/approve", "Approve or deny a pending shell/external tool action", "Chat & Execution", operation_id="approveExecution", body_schema="ApprovalDecisionRequest"))
    add("/api/v1/execution/auto-approve", "post", _op("/api/v1/execution/auto-approve", "Toggle shell auto-approve for active session", "Chat & Execution", operation_id="setAutoApprove", body_schema={"type": "object", "properties": {"enabled": {"type": "boolean"}}, "required": ["enabled"]}))
    add("/api/v1/execution/steer", "post", _op("/api/v1/execution/steer", "Inject mid-run steering guidance into active agent loop", "Chat & Execution", operation_id="injectSteer", body_schema="SteerRequest"))
    add("/api/v1/execution/steer/{steer_id}", "patch", _op("/api/v1/execution/steer/{steer_id}", "Edit a queued mid-run steer item", "Chat & Execution", operation_id="editSteer", body_schema={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}))
    add("/api/v1/execution/steer/{steer_id}", "delete", _op("/api/v1/execution/steer/{steer_id}", "Delete a queued mid-run steer item", "Chat & Execution", operation_id="deleteSteer"))

    # --- Sessions ---
    add("/api/v1/sessions", "get", _op("/api/v1/sessions", "List conversation sessions", "Sessions", operation_id="listSessions", query_params=[("profile", "string", False, "Filter by profile ID"), ("channel", "string", False, "Filter by channel"), ("q", "string", False, "Search keyword")]))
    add("/api/v1/sessions", "post", _op("/api/v1/sessions", "Create a new conversation session", "Sessions", operation_id="createSession", body_schema="CreateSessionRequest"))
    add("/api/v1/sessions/search", "get", _op("/api/v1/sessions/search", "Full-text search across sessions", "Sessions", operation_id="searchSessions", query_params=[("q", "string", True, "Search query"), ("profile", "string", False, "Profile ID"), ("channel", "string", False, "Channel")]))
    add("/api/v1/sessions/{session_id}/resume", "post", _op("/api/v1/sessions/{session_id}/resume", "Activate and resume a session", "Sessions", operation_id="resumeSession"))
    add("/api/v1/sessions/{session_id}/voice-turn", "post", _op("/api/v1/sessions/{session_id}/voice-turn", "Persist a spoken Voice Mode user/assistant turn into the session history", "Sessions", operation_id="saveVoiceTurn", body_schema={"type": "object", "properties": {"user_text": {"type": "string"}, "assistant_text": {"type": "string"}, "profile_id": {"type": "string"}}}))
    add("/api/v1/sessions/{session_id}", "patch", _op("/api/v1/sessions/{session_id}", "Rename or toggle pin on a session", "Sessions", operation_id="updateSession", body_schema={"type": "object", "properties": {"title": {"type": "string"}, "toggle_pin": {"type": "boolean"}}}))
    add("/api/v1/sessions/{session_id}", "delete", _op("/api/v1/sessions/{session_id}", "Delete a session", "Sessions", operation_id="deleteSession"))
    add("/api/v1/sessions/{session_id}/export", "get", _op("/api/v1/sessions/{session_id}/export", "Export session transcript as Markdown", "Sessions", operation_id="exportSessionMarkdown", content_type="text/markdown"))

    # --- Profiles & Models ---
    add("/api/v1/profiles", "get", _op("/api/v1/profiles", "List all AI agent profiles", "Profiles & Models", operation_id="listProfiles"))
    add("/api/v1/profiles", "post", _op("/api/v1/profiles", "Create a new AI agent profile", "Profiles & Models", operation_id="createProfile", body_schema="CreateProfileRequest"))
    add("/api/v1/profiles/{profile_id}", "put", _op("/api/v1/profiles/{profile_id}", "Update profile Markdown instructions", "Profiles & Models", operation_id="updateProfileContent", body_schema={"type": "object", "properties": {"content": {"type": "string"}}, "required": ["content"]}))
    add("/api/v1/profiles/{profile_id}", "patch", _op("/api/v1/profiles/{profile_id}", "Rename an AI profile", "Profiles & Models", operation_id="renameProfile", body_schema={"type": "object", "properties": {"new_name": {"type": "string"}}, "required": ["new_name"]}))
    add("/api/v1/profiles/{profile_id}", "delete", _op("/api/v1/profiles/{profile_id}", "Delete an AI profile", "Profiles & Models", operation_id="deleteProfile"))
    add("/api/v1/profiles/{profile_id}/activate", "post", _op("/api/v1/profiles/{profile_id}/activate", "Switch active profile", "Profiles & Models", operation_id="activateProfile"))
    add("/api/v1/profiles/{profile_id}/avatar", "get", _op("/api/v1/profiles/{profile_id}/avatar", "Get profile avatar image or metadata", "Profiles & Models", operation_id="getProfileAvatar"))
    add("/api/v1/profiles/{profile_id}/avatar", "post", _op("/api/v1/profiles/{profile_id}/avatar", "Update profile avatar emoji, color, or image", "Profiles & Models", operation_id="setProfileAvatar", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/profiles/{profile_id}/config", "get", _op("/api/v1/profiles/{profile_id}/config", "Get per-profile config override & effective settings", "Profiles & Models", operation_id="getProfileConfig"))
    add("/api/v1/profiles/{profile_id}/config", "put", _op("/api/v1/profiles/{profile_id}/config", "Update per-profile config override", "Profiles & Models", operation_id="updateProfileConfig", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/profiles/{profile_id}/config", "delete", _op("/api/v1/profiles/{profile_id}/config", "Reset per-profile config back to Core defaults", "Profiles & Models", operation_id="resetProfileConfig"))
    add("/api/v1/profiles/{profile_id}/models", "get", _op("/api/v1/profiles/{profile_id}/models", "List saved model presets for a profile", "Profiles & Models", operation_id="listProfileModels"))
    add("/api/v1/profiles/{profile_id}/models", "post", _op("/api/v1/profiles/{profile_id}/models", "Save a model preset for a profile", "Profiles & Models", operation_id="saveProfileModel", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/profiles/{profile_id}/models/activate", "post", _op("/api/v1/profiles/{profile_id}/models/activate", "Activate a saved model preset", "Profiles & Models", operation_id="activateProfileModel", body_schema={"type": "object", "properties": {"id": {"type": "string"}}}))
    add("/api/v1/profiles/{profile_id}/models/{preset_id}", "delete", _op("/api/v1/profiles/{profile_id}/models/{preset_id}", "Delete a saved model preset", "Profiles & Models", operation_id="deleteProfileModel"))
    add("/api/v1/profiles/{profile_id}/clone-from", "post", _op("/api/v1/profiles/{profile_id}/clone-from", "Clone config/skills from another profile", "Profiles & Models", operation_id="cloneProfileSettings", body_schema={"type": "object", "properties": {"source_profile": {"type": "string"}}}))
    add("/api/v1/models/catalog", "get", _op("/api/v1/models/catalog", "List built-in LLM & Live Audio model catalog", "Profiles & Models", operation_id="getModelCatalog"))
    add("/api/v1/models/fetch", "post", _op("/api/v1/models/fetch", "Fetch available models from remote provider endpoint", "Profiles & Models", operation_id="fetchRemoteModels", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/translators", "get", _op("/api/v1/translators", "List supported LLM protocol translators", "Profiles & Models", operation_id="listTranslators"))

    # --- Voice & Live API ---
    add("/api/v1/profiles/{profile_id}/voice", "get", _op("/api/v1/profiles/{profile_id}/voice", "Get profile voice configuration (masked key)", "Voice & Live API", operation_id="getProfileVoiceConfig"))
    add("/api/v1/profiles/{profile_id}/voice", "put", _op("/api/v1/profiles/{profile_id}/voice", "Update profile voice configuration", "Voice & Live API", operation_id="updateProfileVoiceConfig", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/profiles/{profile_id}/voice-session", "post", _op("/api/v1/profiles/{profile_id}/voice-session", "Mint Gemini Live API WebSocket session credentials, system instruction & tool schemas", "Voice & Live API", operation_id="createVoiceSession", body_schema="VoiceSessionRequest", body_required=False, resp_schema="VoiceSessionCredentials"))
    add("/api/v1/voice/tool-exec", "post", _op("/api/v1/voice/tool-exec", "Execute a tool call triggered by Gemini Live Voice Mode", "Voice & Live API", operation_id="executeVoiceTool", body_schema="VoiceToolExecRequest"))
    add("/api/v1/voice/jobs", "get", _op("/api/v1/voice/jobs", "List parallel non-blocking background jobs dispatched from Voice Mode", "Voice & Live API", operation_id="listVoiceJobs"))
    add("/api/v1/voice/jobs/approve", "post", _op("/api/v1/voice/jobs/approve", "Approve or deny a pending action inside a parallel Voice Job", "Voice & Live API", operation_id="approveVoiceJob", body_schema="VoiceJobApproveRequest"))
    add("/api/v1/tts", "post", _op("/api/v1/tts", "Synthesize speech MP3 audio from text", "Voice & Live API", operation_id="textToSpeech", body_schema={"type": "object", "properties": {"text": {"type": "string"}, "lang": {"type": "string", "default": "th"}}, "required": ["text"]}, content_type="audio/mpeg"))

    # --- Group Rooms ---
    add("/api/v1/rooms", "get", _op("/api/v1/rooms", "List multi-agent group chat rooms", "Group Rooms", operation_id="listRooms"))
    add("/api/v1/rooms", "post", _op("/api/v1/rooms", "Create a multi-agent group room", "Group Rooms", operation_id="createRoom", body_schema="CreateRoomRequest"))
    add("/api/v1/rooms/{room_id}", "get", _op("/api/v1/rooms/{room_id}", "Get group room details and messages", "Group Rooms", operation_id="getRoom"))
    add("/api/v1/rooms/{room_id}/chat", "post", _op("/api/v1/rooms/{room_id}/chat", "Send a message to a group room (supports @mentions)", "Group Rooms", operation_id="sendRoomChat", body_schema="RoomChatRequest"))
    add("/api/v1/rooms/{room_id}/invite", "post", _op("/api/v1/rooms/{room_id}/invite", "Invite an AI profile into a group room", "Group Rooms", operation_id="inviteRoomMember", body_schema={"type": "object", "properties": {"profile_id": {"type": "string"}}, "required": ["profile_id"]}))
    add("/api/v1/rooms/{room_id}/kick", "post", _op("/api/v1/rooms/{room_id}/kick", "Remove an AI profile from a group room", "Group Rooms", operation_id="kickRoomMember", body_schema={"type": "object", "properties": {"profile_id": {"type": "string"}}, "required": ["profile_id"]}))
    add("/api/v1/rooms/{room_id}/artifacts", "post", _op("/api/v1/rooms/{room_id}/artifacts", "Attach a shared artifact to a group room", "Group Rooms", operation_id="addRoomArtifact", body_schema={"type": "object", "additionalProperties": True}))

    # --- Memory & Workspace ---
    add("/api/v1/memory/pyramid", "get", _op("/api/v1/memory/pyramid", "Inspect 5-tier Memory Pyramid (L0–L4 & Anchors)", "Memory & Workspace", operation_id="getMemoryPyramid", query_params=[("session_id", "string", False, "Session ID")]))
    add("/api/v1/memory/compact-now", "post", _op("/api/v1/memory/compact-now", "Trigger immediate Memory Pyramid compaction", "Memory & Workspace", operation_id="compactMemoryNow"))
    add("/api/v1/memory/anchors", "post", _op("/api/v1/memory/anchors", "Pin or unpin a Memory Anchor", "Memory & Workspace", operation_id="manageMemoryAnchor", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/knowledge-graph", "get", _op("/api/v1/knowledge-graph", "Query persistent Knowledge Graph nodes", "Memory & Workspace", operation_id="queryKnowledgeGraph", query_params=[("q", "string", False, "Search keyword"), ("kind", "string", False, "Node kind")]))
    add("/api/v1/knowledge-graph", "post", _op("/api/v1/knowledge-graph", "Upsert a Knowledge Graph node", "Memory & Workspace", operation_id="upsertKnowledgeGraphNode", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/workspace/file-map", "get", _op("/api/v1/workspace/file-map", "Get 3D Workspace File Map clusters & recently touched files", "Memory & Workspace", operation_id="getWorkspaceFileMap", query_params=[("session_id", "string", False, "Session ID"), ("folder", "string", False, "Drill-down folder")]))
    add("/api/v1/workspace/file-preview", "get", _op("/api/v1/workspace/file-preview", "Read a workspace file preview", "Memory & Workspace", operation_id="getWorkspaceFilePreview", query_params=[("path", "string", True, "File path")]))
    add("/api/v1/checkpoints", "get", _op("/api/v1/checkpoints", "List Copy-on-Write workspace checkpoints", "Memory & Workspace", operation_id="listCheckpoints"))
    add("/api/v1/checkpoints", "post", _op("/api/v1/checkpoints", "Create a manual workspace checkpoint", "Memory & Workspace", operation_id="createCheckpoint", body_schema={"type": "object", "properties": {"label": {"type": "string"}}}))
    add("/api/v1/checkpoints/{checkpoint_id}/rollback", "post", _op("/api/v1/checkpoints/{checkpoint_id}/rollback", "Rollback workspace to a checkpoint", "Memory & Workspace", operation_id="rollbackCheckpoint"))
    add("/api/v1/stage", "post", _op("/api/v1/stage", "Control Left Presentation Stage Board", "Memory & Workspace", operation_id="manageStageBoard", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/uploads/{file_path}", "get", _op("/api/v1/uploads/{file_path}", "Download an uploaded chat attachment or image", "Memory & Workspace", operation_id="getUploadedFile", content_type="application/octet-stream"))

    # --- Skills & MCP ---
    add("/api/v1/skills", "get", _op("/api/v1/skills", "List base and private skills for a profile", "Skills & MCP", operation_id="listSkills", query_params=[("profile", "string", False, "Profile ID")]))
    add("/api/v1/skills", "post", _op("/api/v1/skills", "Create a new skill", "Skills & MCP", operation_id="createSkill", body_schema={"type": "object", "properties": {"name": {"type": "string"}, "description": {"type": "string"}, "instructions": {"type": "string"}, "profile_id": {"type": "string"}}, "required": ["name"]}))
    add("/api/v1/skills/{skill_name}", "put", _op("/api/v1/skills/{skill_name}", "Update raw SKILL.md content", "Skills & MCP", operation_id="updateSkill", body_schema={"type": "object", "properties": {"raw_content": {"type": "string"}, "profile_id": {"type": "string"}}}))
    add("/api/v1/skills/{skill_name}/toggle", "post", _op("/api/v1/skills/{skill_name}/toggle", "Enable or disable a skill", "Skills & MCP", operation_id="toggleSkill", body_schema={"type": "object", "properties": {"enabled": {"type": "boolean"}, "profile_id": {"type": "string"}}}))
    add("/api/v1/skills/import", "post", _op("/api/v1/skills/import", "Import an external skill (auto-adapts Claude Code skills)", "Skills & MCP", operation_id="importSkill", body_schema={"type": "object", "properties": {"source": {"type": "string"}, "name": {"type": "string"}, "scope": {"type": "string"}}}))
    add("/api/v1/mcp", "get", _op("/api/v1/mcp", "List configured MCP servers and discovered tools", "Skills & MCP", operation_id="listMcp"))
    add("/api/v1/mcp", "post", _op("/api/v1/mcp", "Register an MCP server (HTTP or stdio)", "Skills & MCP", operation_id="addMcpServer", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/mcp/sync", "post", _op("/api/v1/mcp/sync", "Sync MCP tools into Prisma tool registry", "Skills & MCP", operation_id="syncMcpTools"))
    add("/api/v1/mcp/{server_name}/toggle", "post", _op("/api/v1/mcp/{server_name}/toggle", "Enable or disable an MCP server", "Skills & MCP", operation_id="toggleMcpServer", body_schema={"type": "object", "properties": {"enabled": {"type": "boolean"}}}))

    # --- Cron & Queue ---
    add("/api/v1/cron", "get", _op("/api/v1/cron", "List scheduled AI cron jobs and recent runs", "Cron & Queue", operation_id="listCronJobs", query_params=[("profile", "string", False, "Profile ID")]))
    add("/api/v1/cron", "post", _op("/api/v1/cron", "Create a scheduled AI cron job", "Cron & Queue", operation_id="createCronJob", body_schema="CronJobCreateRequest"))
    add("/api/v1/cron/{profile_id}/{job_id}/run", "post", _op("/api/v1/cron/{profile_id}/{job_id}/run", "Run a cron job immediately", "Cron & Queue", operation_id="runCronJobNow"))
    add("/api/v1/cron/{profile_id}/{job_id}", "patch", _op("/api/v1/cron/{profile_id}/{job_id}", "Update a cron job", "Cron & Queue", operation_id="updateCronJob", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/cron/{profile_id}/{job_id}", "delete", _op("/api/v1/cron/{profile_id}/{job_id}", "Delete a cron job", "Cron & Queue", operation_id="deleteCronJob"))
    add("/api/v1/queue", "get", _op("/api/v1/queue", "Get prompt queue items", "Cron & Queue", operation_id="getPromptQueue"))
    add("/api/v1/queue", "post", _op("/api/v1/queue", "Add an item to the prompt queue", "Cron & Queue", operation_id="addQueueItem", body_schema={"type": "object", "properties": {"text": {"type": "string"}, "role": {"type": "string"}}}))
    add("/api/v1/queue/run", "post", _op("/api/v1/queue/run", "Execute queued prompts", "Cron & Queue", operation_id="runPromptQueue", body_schema={"type": "object", "properties": {"background": {"type": "boolean"}}}))
    add("/api/v1/queue/{item_id}", "patch", _op("/api/v1/queue/{item_id}", "Edit a queued prompt item", "Cron & Queue", operation_id="editQueueItem", body_schema={"type": "object", "properties": {"text": {"type": "string"}}}))
    add("/api/v1/queue/{item_id}", "delete", _op("/api/v1/queue/{item_id}", "Delete a queued prompt item", "Cron & Queue", operation_id="deleteQueueItem"))

    # --- Channels & Tunnel ---
    add("/api/v1/channels", "get", _op("/api/v1/channels", "List connected bot channels (Telegram, LINE, Facebook, Custom)", "Channels & Tunnel", operation_id="listChannels"))
    add("/api/v1/channels/{channel_name}", "put", _op("/api/v1/channels/{channel_name}", "Create or update a bot channel configuration", "Channels & Tunnel", operation_id="upsertChannel", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/channels/{channel_name}", "delete", _op("/api/v1/channels/{channel_name}", "Remove a bot channel", "Channels & Tunnel", operation_id="deleteChannel"))
    add("/api/v1/channels/{channel_name}/diagnose", "post", _op("/api/v1/channels/{channel_name}/diagnose", "Run Telegram bot connection diagnostics", "Channels & Tunnel", operation_id="diagnoseChannel"))
    add("/api/v1/tunnel", "get", _op("/api/v1/tunnel", "Get Tunnel & Reverse Proxy Hub status", "Channels & Tunnel", operation_id="getTunnelStatus"))
    add("/api/v1/tunnel", "put", _op("/api/v1/tunnel", "Update Tunnel & Reverse Proxy configuration", "Channels & Tunnel", operation_id="updateTunnelConfig", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/tunnel/start", "post", _op("/api/v1/tunnel/start", "Start managed tunnel", "Channels & Tunnel", operation_id="startTunnel", body_schema={"type": "object", "additionalProperties": True}, body_required=False))
    add("/api/v1/tunnel/stop", "post", _op("/api/v1/tunnel/stop", "Stop managed tunnel", "Channels & Tunnel", operation_id="stopTunnel"))
    add("/api/v1/tunnel/routes", "post", _op("/api/v1/tunnel/routes", "Add or update a reverse proxy route", "Channels & Tunnel", operation_id="upsertTunnelRoute", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/tunnel/routes/{route_name}", "delete", _op("/api/v1/tunnel/routes/{route_name}", "Delete a reverse proxy route", "Channels & Tunnel", operation_id="deleteTunnelRoute"))

    # --- System & Config ---
    add("/api/v1/config", "get", _op("/api/v1/config", "Get global config.yaml & active providers", "System & Config", operation_id="getConfig"))
    add("/api/v1/config", "put", _op("/api/v1/config", "Save raw config.yaml and hot-reload", "System & Config", operation_id="saveConfigYaml", body_schema={"type": "object", "properties": {"config_yaml": {"type": "string"}}, "required": ["config_yaml"]}))
    add("/api/v1/config/quick", "post", _op("/api/v1/config/quick", "Quick-configure default provider, API key & model", "System & Config", operation_id="quickConfig", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/config/security", "post", _op("/api/v1/config/security", "Update external read/write & auto-approve security flags", "System & Config", operation_id="updateSecurityConfig", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/config/tokens", "post", _op("/api/v1/config/tokens", "Update token budget & auto-compaction thresholds", "System & Config", operation_id="updateTokenConfig", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/config/flow", "post", _op("/api/v1/config/flow", "Update execution flow mode, depth & timeout", "System & Config", operation_id="updateFlowConfig", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/config/test", "post", _op("/api/v1/config/test", "Test active LLM provider connectivity", "System & Config", operation_id="testLlmConfig"))
    add("/api/v1/autostart", "get", _op("/api/v1/autostart", "Get Auto-Start flags & Self-Evolution settings", "System & Config", operation_id="getAutostart"))
    add("/api/v1/autostart", "put", _op("/api/v1/autostart", "Update Auto-Start flags", "System & Config", operation_id="updateAutostart", body_schema={"type": "object", "additionalProperties": True}))
    add("/api/v1/logs", "get", _op("/api/v1/logs", "Get recent audit & verification logs", "System & Config", operation_id="getLogs"))
    add("/api/v1/logs/full", "get", _op("/api/v1/logs/full", "Get full execution, audit, events & diffs logs", "System & Config", operation_id="getFullLogs"))
    add("/api/v1/jobs", "get", _op("/api/v1/jobs", "List background server jobs", "System & Config", operation_id="listBackgroundJobs"))
    add("/api/v1/system/gc", "post", _op("/api/v1/system/gc", "Run memory cleanup & optional compaction", "System & Config", operation_id="runSystemGc", body_schema={"type": "object", "properties": {"compact": {"type": "boolean"}}}))
    add("/api/v1/server/restart", "post", _op("/api/v1/server/restart", "Gracefully restart Prisma Core API server", "System & Config", operation_id="restartServer"))

    return paths


def build_openapi_spec(server_version: str = "v168", base_url: str = "") -> dict[str, Any]:
    """Build a complete, valid OpenAPI 3.1.0 specification for Prisma Core API."""
    servers: list[dict[str, str]] = []
    clean_base = str(base_url or "").strip().rstrip("/")
    if clean_base:
        servers.append({"url": clean_base, "description": "Current Prisma Core API Server"})
    servers.append({"url": "/", "description": "Relative Server Root"})

    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Prisma Core API",
            "version": server_version,
            "description": (
                "Headless Multi-Agent AI Core API for Native Mobile Apps (Flutter/Dart, Swift, Kotlin), "
                "Web Clients, and Automation. Supports Bearer Token & X-API-Key auth, CORS, parallel Voice Jobs, "
                "Gemini Live WebSocket session minting, and real-time SSE streaming."
            ),
        },
        "servers": servers,
        "security": [
            {"BearerAuth": []},
            {"ApiKeyHeader": []},
            {"ApiKeyQuery": []},
        ],
        "tags": [
            {"name": "Core & Health", "description": "Health checks, OpenAPI schema, API keys & CORS"},
            {"name": "Chat & Execution", "description": "ReAct chat, pause/resume/stop, approvals & mid-run steering"},
            {"name": "Sessions", "description": "Conversation rooms, search & Markdown export"},
            {"name": "Profiles & Models", "description": "Isolated AI personas, avatars & model presets"},
            {"name": "Voice & Live API", "description": "Gemini Live PCM WebSocket credentials, Voice Tool Exec & Parallel Jobs"},
            {"name": "Group Rooms", "description": "Multi-agent collaborative chat rooms"},
            {"name": "Memory & Workspace", "description": "5-Tier Memory Pyramid, Knowledge Graph, 3D File Map & Checkpoints"},
            {"name": "Skills & MCP", "description": "Dynamic skills & Model Context Protocol servers"},
            {"name": "Cron & Queue", "description": "Scheduled AI tasks & prompt queue"},
            {"name": "Channels & Tunnel", "description": "Telegram/LINE/Facebook bridges & Reverse Proxy Tunnel Hub"},
            {"name": "System & Config", "description": "Global YAML config, security, logs & server lifecycle"},
        ],
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "description": "Pass `Authorization: Bearer pk_prisma_...`",
                },
                "ApiKeyHeader": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-API-Key",
                    "description": "Pass `X-API-Key: pk_prisma_...`",
                },
                "ApiKeyQuery": {
                    "type": "apiKey",
                    "in": "query",
                    "name": "api_key",
                    "description": "Query parameter fallback for SSE / EventSource clients (`?api_key=pk_prisma_...`)",
                },
            },
            "schemas": _build_schemas(),
        },
        "paths": _build_paths(),
    }


def render_docs_html(server_version: str = "v168", spec_url: str = "/api/v1/openapi.json") -> str:
    """Render a zero-dependency, offline-safe Interactive OpenAPI 3.1 Explorer with Flutter/Dart & cURL generators."""
    safe_ver = str(server_version or "v168").replace("<", "").replace(">", "")
    safe_spec = str(spec_url or "/api/v1/openapi.json").replace('"', "")
    template = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Prisma Core API Docs (__VERSION__)</title>
<style>
  :root {
    --bg: #0b0f17;
    --panel: #121826;
    --panel-2: #182133;
    --border: #253047;
    --text: #e6edf7;
    --muted: #93a4c3;
    --accent: #60a5fa;
    --get: #22c55e;
    --post: #3b82f6;
    --put: #f59e0b;
    --patch: #a855f7;
    --delete: #ef4444;
    --radius: 10px;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }
  header {
    position: sticky;
    top: 0;
    z-index: 20;
    background: rgba(11, 15, 23, 0.92);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--border);
    padding: 14px 20px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
    justify-content: space-between;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 700;
    font-size: 16px;
  }
  .badge {
    font-size: 11px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(96, 165, 250, 0.16);
    color: var(--accent);
    border: 1px solid rgba(96, 165, 250, 0.35);
  }
  .controls {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  input, textarea, select {
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 13px;
    outline: none;
  }
  input:focus, textarea:focus { border-color: var(--accent); }
  button, a.btn {
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  button:hover, a.btn:hover { border-color: var(--accent); }
  button.primary { background: #2563eb; border-color: #3b82f6; color: #fff; }
  button.primary:hover { background: #1d4ed8; }
  main {
    max-width: 1180px;
    margin: 0 auto;
    padding: 20px;
  }
  .meta-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 18px;
    padding: 14px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    font-size: 13px;
    color: var(--muted);
  }
  .meta-bar strong { color: var(--text); }
  .tag-section { margin-bottom: 22px; }
  .tag-title {
    font-size: 15px;
    font-weight: 700;
    margin: 0 0 10px;
    display: flex;
    align-items: center;
    gap: 8px;
    color: #dbeafe;
  }
  .op-card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    margin-bottom: 8px;
    overflow: hidden;
  }
  .op-head {
    padding: 10px 14px;
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
    user-select: none;
  }
  .op-head:hover { background: rgba(255, 255, 255, 0.02); }
  .method {
    font-size: 11px;
    font-weight: 800;
    text-transform: uppercase;
    min-width: 62px;
    text-align: center;
    padding: 4px 8px;
    border-radius: 6px;
    color: #0b0f17;
  }
  .m-get { background: var(--get); }
  .m-post { background: var(--post); color: #fff; }
  .m-put { background: var(--put); }
  .m-patch { background: var(--patch); color: #fff; }
  .m-delete { background: var(--delete); color: #fff; }
  .op-path { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; font-weight: 600; }
  .op-sum { color: var(--muted); font-size: 13px; margin-left: auto; }
  .op-body {
    display: none;
    border-top: 1px solid var(--border);
    padding: 14px;
    background: #0e1421;
  }
  .op-card.open .op-body { display: block; }
  .grid-2 {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 12px;
    margin-bottom: 12px;
  }
  .field-lbl { font-size: 12px; color: var(--muted); margin-bottom: 4px; display: block; }
  pre {
    margin: 8px 0 0;
    padding: 12px;
    background: #070a10;
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow-x: auto;
    font-size: 12px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #cbd5e1;
    max-height: 360px;
  }
  .toolbar { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
  .status-ok { color: #4ade80; font-weight: 700; }
  .status-err { color: #f87171; font-weight: 700; }
</style>
</head>
<body>
<header>
  <div class="brand">
    <span>◈ Prisma Core API Explorer</span>
    <span class="badge">__VERSION__</span>
    <span class="badge">OpenAPI 3.1</span>
  </div>
  <div class="controls">
    <input id="apiKeyInput" type="password" placeholder="Bearer API Key (pk_prisma_...)" style="width:230px" />
    <input id="searchInput" type="search" placeholder="Search path, tag, method..." style="width:210px" />
    <a class="btn" href="__SPEC_URL__" target="_blank" rel="noopener">openapi.json ↗</a>
  </div>
</header>
<main>
  <div class="meta-bar" id="metaBar">Loading OpenAPI specification...</div>
  <div id="endpointsRoot"></div>
</main>
<script>
const SPEC_URL = "__SPEC_URL__";
let OPENAPI_SPEC = null;

function esc(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getSavedKey() {
  try { return localStorage.getItem("prisma_docs_api_key") || ""; } catch (_) { return ""; }
}

function setSavedKey(v) {
  try { localStorage.setItem("prisma_docs_api_key", v || ""); } catch (_) {}
}

function resolveSchemaSample(schema, schemas) {
  if (!schema) return {};
  if (schema.$ref) {
    const name = schema.$ref.split("/").pop();
    return resolveSchemaSample((schemas || {})[name], schemas);
  }
  if (schema.example !== undefined) return schema.example;
  if (schema.type === "object" || schema.properties) {
    const out = {};
    const props = schema.properties || {};
    for (const k of Object.keys(props)) {
      out[k] = resolveSchemaSample(props[k], schemas);
    }
    return out;
  }
  if (schema.type === "array") {
    return [resolveSchemaSample(schema.items || { type: "string" }, schemas)];
  }
  if (schema.type === "boolean") return schema.default !== undefined ? schema.default : true;
  if (schema.type === "integer" || schema.type === "number") return 0;
  return "";
}

function buildFlutterDartSnippet(method, fullUrl, hasBody, bodyText, apiKey) {
  const m = method.toLowerCase();
  const keyDisp = apiKey ? apiKey : "<PRISMA_API_KEY>";
  const lines = [
    "import 'dart:convert';",
    "import 'package:http/http.dart' as http;",
    "",
    "Future<void> callPrismaApi() async {",
    "  final uri = Uri.parse('" + fullUrl + "');",
    "  final headers = <String, String>{",
    "    'Authorization': 'Bearer " + keyDisp + "',",
    "    'Content-Type': 'application/json',",
    "  };",
  ];
  if (hasBody) {
    lines.push("  final payload = " + JSON.stringify(bodyText || "{}") + ";");
    lines.push("  final res = await http." + m + "(uri, headers: headers, body: payload);");
  } else {
    lines.push("  final res = await http." + m + "(uri, headers: headers);");
  }
  lines.push("  print('HTTP ' + res.statusCode.toString() + ': ' + res.body);");
  lines.push("}");
  return lines.join("\n");
}

function buildCurlSnippet(method, fullUrl, hasBody, bodyText, apiKey) {
  const keyDisp = apiKey ? apiKey : "<PRISMA_API_KEY>";
  let cmd = "curl -X " + method.toUpperCase() + " '" + fullUrl + "' \\\n";
  cmd += "  -H 'Authorization: Bearer " + keyDisp + "'";
  if (hasBody) {
    cmd += " \\\n  -H 'Content-Type: application/json' \\\n  -d '" + (bodyText || "{}").replace(/'/g, "'\\''") + "'";
  }
  return cmd;
}

function renderEndpoints() {
  const root = document.getElementById("endpointsRoot");
  if (!OPENAPI_SPEC) return;
  const q = (document.getElementById("searchInput").value || "").trim().toLowerCase();
  const schemas = (OPENAPI_SPEC.components && OPENAPI_SPEC.components.schemas) || {};
  const byTag = {};
  const tagOrder = (OPENAPI_SPEC.tags || []).map(t => t.name);

  let totalCount = 0;
  for (const path of Object.keys(OPENAPI_SPEC.paths || {})) {
    const item = OPENAPI_SPEC.paths[path];
    for (const method of Object.keys(item)) {
      const op = item[method];
      const tag = (op.tags && op.tags[0]) || "General";
      const hay = (method + " " + path + " " + tag + " " + (op.summary || "")).toLowerCase();
      if (q && !hay.includes(q)) continue;
      byTag[tag] = byTag[tag] || [];
      byTag[tag].push({ path, method, op });
      totalCount++;
    }
  }

  const meta = document.getElementById("metaBar");
  meta.innerHTML =
    "<span><strong>Base URL:</strong> " + esc(window.location.origin) + "</span>" +
    "<span><strong>Endpoints:</strong> " + totalCount + "</span>" +
    "<span><strong>Auth:</strong> Bearer Token / X-API-Key / ?api_key=</span>" +
    "<span><strong>Flutter Codegen:</strong> openapi-generator-cli -i " + esc(window.location.origin + SPEC_URL) + " -g dart-dio</span>";

  const tags = Array.from(new Set(tagOrder.concat(Object.keys(byTag)))).filter(t => byTag[t] && byTag[t].length);
  root.innerHTML = tags.map(tag => {
    const opsHtml = byTag[tag].map((entry, idx) => {
      const uid = "op_" + tag.replace(/[^a-z0-9]/gi, "_") + "_" + idx;
      const params = entry.op.parameters || [];
      const hasBody = !!entry.op.requestBody;
      const bodySchema = hasBody && entry.op.requestBody.content && entry.op.requestBody.content["application/json"]
        ? entry.op.requestBody.content["application/json"].schema
        : null;
      const sampleJson = hasBody ? JSON.stringify(resolveSchemaSample(bodySchema, schemas), null, 2) : "";
      const paramsHtml = params.length ? (
        '<div class="grid-2">' +
        params.map(p => (
          '<div><label class="field-lbl">' + esc(p.name) + ' (' + esc(p.in) + (p.required ? ', required' : '') + ')</label>' +
          '<input data-param-in="' + esc(p.in) + '" data-param-name="' + esc(p.name) + '" placeholder="' + esc(p.description || p.name) + '" style="width:100%" /></div>'
        )).join("") +
        '</div>'
      ) : "";
      const bodyHtml = hasBody ? (
        '<div><label class="field-lbl">JSON Request Body</label>' +
        '<textarea data-role="body" rows="5" style="width:100%;font-family:monospace">' + esc(sampleJson) + '</textarea></div>'
      ) : "";
      return (
        '<div class="op-card" id="' + uid + '" data-method="' + esc(entry.method) + '" data-path="' + esc(entry.path) + '">' +
          '<div class="op-head" onclick="this.parentElement.classList.toggle(\'open\')">' +
            '<span class="method m-' + esc(entry.method) + '">' + esc(entry.method) + '</span>' +
            '<span class="op-path">' + esc(entry.path) + '</span>' +
            '<span class="op-sum">' + esc(entry.op.summary || "") + '</span>' +
          '</div>' +
          '<div class="op-body">' +
            paramsHtml +
            bodyHtml +
            '<div class="toolbar">' +
              '<button class="primary" onclick="runEndpoint(\'' + uid + '\')">▶ Try It Out</button>' +
              '<button onclick="showSnippet(\'' + uid + '\', \'dart\')">Copy Flutter/Dart</button>' +
              '<button onclick="showSnippet(\'' + uid + '\', \'curl\')">Copy cURL</button>' +
            '</div>' +
            '<div data-role="status" style="margin-top:10px;font-size:12px"></div>' +
            '<pre data-role="output" style="display:none"></pre>' +
          '</div>' +
        '</div>'
      );
    }).join("");
    return '<section class="tag-section"><h2 class="tag-title">' + esc(tag) + ' <span class="badge">' + byTag[tag].length + '</span></h2>' + opsHtml + '</section>';
  }).join("");
}

function resolveEndpointCall(uid) {
  const card = document.getElementById(uid);
  const method = card.getAttribute("data-method").toUpperCase();
  let path = card.getAttribute("data-path");
  const qs = [];
  card.querySelectorAll("input[data-param-name]").forEach(inp => {
    const pin = inp.getAttribute("data-param-in");
    const pname = inp.getAttribute("data-param-name");
    const val = (inp.value || "").trim();
    if (pin === "path") {
      path = path.replace("{" + pname + "}", encodeURIComponent(val || pname));
    } else if (pin === "query" && val) {
      qs.push(encodeURIComponent(pname) + "=" + encodeURIComponent(val));
    }
  });
  const url = window.location.origin + path + (qs.length ? ("?" + qs.join("&")) : "");
  const bodyEl = card.querySelector("textarea[data-role='body']");
  const hasBody = !!bodyEl;
  const bodyText = bodyEl ? bodyEl.value : "";
  const apiKey = (document.getElementById("apiKeyInput").value || "").trim();
  return { card, method, url, hasBody, bodyText, apiKey };
}

function showSnippet(uid, kind) {
  const req = resolveEndpointCall(uid);
  const code = kind === "dart"
    ? buildFlutterDartSnippet(req.method, req.url, req.hasBody, req.bodyText, req.apiKey)
    : buildCurlSnippet(req.method, req.url, req.hasBody, req.bodyText, req.apiKey);
  const out = req.card.querySelector("pre[data-role='output']");
  const st = req.card.querySelector("div[data-role='status']");
  out.style.display = "block";
  out.textContent = code;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(code).then(() => {
      st.innerHTML = '<span class="status-ok">Copied ' + kind.toUpperCase() + ' snippet to clipboard</span>';
    }).catch(() => {
      st.textContent = kind.toUpperCase() + " snippet generated below";
    });
  } else {
    st.textContent = kind.toUpperCase() + " snippet generated below";
  }
}

async function runEndpoint(uid) {
  const req = resolveEndpointCall(uid);
  const out = req.card.querySelector("pre[data-role='output']");
  const st = req.card.querySelector("div[data-role='status']");
  st.textContent = "Sending " + req.method + " " + req.url + " ...";
  out.style.display = "block";
  const headers = { "Accept": "application/json" };
  if (req.apiKey) headers["Authorization"] = "Bearer " + req.apiKey;
  const opts = { method: req.method, headers };
  if (req.hasBody && req.method !== "GET" && req.method !== "HEAD") {
    headers["Content-Type"] = "application/json";
    opts.body = req.bodyText || "{}";
  }
  const t0 = performance.now();
  try {
    const res = await fetch(req.url, opts);
    const ms = Math.round(performance.now() - t0);
    const ct = res.headers.get("content-type") || "";
    const txt = await res.text();
    st.innerHTML = '<span class="' + (res.ok ? 'status-ok' : 'status-err') + '">HTTP ' + res.status + '</span> · ' + ms + ' ms · ' + esc(ct);
    if (ct.includes("application/json")) {
      try { out.textContent = JSON.stringify(JSON.parse(txt), null, 2); } catch (_) { out.textContent = txt; }
    } else {
      out.textContent = txt.slice(0, 6000);
    }
  } catch (err) {
    st.innerHTML = '<span class="status-err">Network Error: ' + esc(err && err.message || err) + '</span>';
    out.textContent = String(err);
  }
}

async function initDocs() {
  const keyInp = document.getElementById("apiKeyInput");
  keyInp.value = getSavedKey();
  keyInp.addEventListener("input", () => setSavedKey(keyInp.value.trim()));
  document.getElementById("searchInput").addEventListener("input", renderEndpoints);
  try {
    const res = await fetch(SPEC_URL);
    OPENAPI_SPEC = await res.json();
    renderEndpoints();
  } catch (err) {
    document.getElementById("metaBar").textContent = "Failed to load OpenAPI spec: " + err;
  }
}
initDocs();
</script>
</body>
</html>
"""
    return template.replace("__VERSION__", safe_ver).replace("__SPEC_URL__", safe_spec)
