"""Standardized HTTP Request Schema Validation & Route Registry (returns structured HTTP 422 errors)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class PayloadValidationError(ValueError):
    """Raised when an incoming JSON request body fails centralized schema validation."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        self.errors = errors
        super().__init__("; ".join(f"{e.get('field')}: {e.get('message')}" for e in errors))


@dataclass(frozen=True)
class FieldRule:
    name: str
    expected_type: type | tuple[type, ...]
    required: bool = False
    min_value: float | None = None
    max_value: float | None = None
    max_length: int | None = None


def validate_payload(body: Any, rules: list[FieldRule]) -> tuple[bool, list[dict[str, Any]]]:
    """Validate a JSON request body against FieldRule definitions."""
    if not isinstance(body, dict):
        return False, [{"field": "$body", "message": "Request body must be a JSON object."}]
    errors: list[dict[str, Any]] = []
    for r in rules:
        present = r.name in body and body[r.name] is not None
        if r.required and not present:
            errors.append({"field": r.name, "message": f"Field '{r.name}' is required."})
            continue
        if not present:
            continue
        val = body[r.name]
        # Avoid Python bool-is-int pitfall
        if r.expected_type in (int, float, (int, float)) and isinstance(val, bool):
            errors.append({"field": r.name, "message": f"Field '{r.name}' must be numeric, not bool."})
            continue
        if not isinstance(val, r.expected_type):
            exp_name = (
                "/".join(t.__name__ for t in r.expected_type)
                if isinstance(r.expected_type, tuple)
                else r.expected_type.__name__
            )
            errors.append({"field": r.name, "message": f"Field '{r.name}' must be of type {exp_name}."})
            continue
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            if r.min_value is not None and val < r.min_value:
                errors.append({"field": r.name, "message": f"Field '{r.name}' must be >= {r.min_value}."})
            if r.max_value is not None and val > r.max_value:
                errors.append({"field": r.name, "message": f"Field '{r.name}' must be <= {r.max_value}."})
        if isinstance(val, str) and r.max_length is not None and len(val) > r.max_length:
            errors.append({"field": r.name, "message": f"Field '{r.name}' exceeds max length {r.max_length}."})
    return (len(errors) == 0), errors


TOKEN_CONFIG_SCHEMA = [
    FieldRule("max_request_tokens", (int, float), min_value=1000, max_value=2_000_000),
    FieldRule("max_context_tokens", (int, float), min_value=1000, max_value=4_000_000),
    FieldRule("compact_threshold_pct", (int, float), min_value=10, max_value=99),
    FieldRule("keep_recent_turns", int, min_value=1, max_value=50),
]

FLOW_CONFIG_SCHEMA = [
    FieldRule("mode", str, max_length=32),
    FieldRule("depth", str, max_length=32),
    FieldRule("request_timeout_seconds", (int, float), min_value=10, max_value=900),
]

SECURITY_CONFIG_SCHEMA = [
    FieldRule("allow_external_read", bool),
    FieldRule("allow_external_write", bool),
    FieldRule("auto_approve_shell", bool),
]

CHAT_REQUEST_SCHEMA = [
    FieldRule("message", str, max_length=200_000),
    FieldRule("prompt", str, max_length=200_000),
    FieldRule("session_id", str, max_length=128),
    FieldRule("profile_id", str, max_length=128),
    FieldRule("mode", str, max_length=32),
]

PROFILE_CREATE_SCHEMA = [
    FieldRule("id", str, max_length=64),
    FieldRule("name", str, max_length=128),
    FieldRule("description", str, max_length=2000),
]

MODEL_CONFIG_SCHEMA = [
    FieldRule("provider", str, max_length=128),
    FieldRule("model", str, max_length=256),
    FieldRule("base_url", str, max_length=1024),
    FieldRule("api_key", str, max_length=2048),
]

SESSION_CREATE_SCHEMA = [
    FieldRule("title", str, max_length=256),
    FieldRule("profile_id", str, max_length=128),
]

CRON_JOB_SCHEMA = [
    FieldRule("name", str, max_length=128),
    FieldRule("schedule", str, max_length=128),
    FieldRule("prompt", str, max_length=50_000),
]

TUNNEL_ROUTE_SCHEMA = [
    FieldRule("prefix", str, max_length=256),
    FieldRule("target_url", str, max_length=1024),
    FieldRule("name", str, max_length=128),
]

ROUTE_SCHEMAS: dict[tuple[str, str], list[FieldRule]] = {
    ("POST", "/api/config/tokens"): TOKEN_CONFIG_SCHEMA,
    ("POST", "/api/config/flow"): FLOW_CONFIG_SCHEMA,
    ("POST", "/api/config/security"): SECURITY_CONFIG_SCHEMA,
    ("POST", "/api/config/model"): MODEL_CONFIG_SCHEMA,
    ("POST", "/api/config/quick"): MODEL_CONFIG_SCHEMA,
    ("POST", "/api/chat"): CHAT_REQUEST_SCHEMA,
    ("POST", "/api/profiles"): PROFILE_CREATE_SCHEMA,
    ("POST", "/api/sessions"): SESSION_CREATE_SCHEMA,
    ("POST", "/api/cron"): CRON_JOB_SCHEMA,
    ("POST", "/api/tunnel/routes"): TUNNEL_ROUTE_SCHEMA,
}


def validate_route_payload(method: str, path: str, body: Any) -> tuple[bool, list[dict[str, Any]]]:
    """Validate payload automatically if a schema is registered for (method, path)."""
    rules = ROUTE_SCHEMAS.get((method.upper(), path))
    if not rules:
        return True, []
    return validate_payload(body, rules)
