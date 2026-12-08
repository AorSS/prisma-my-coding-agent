"""Prisma Core API Gateway (Phase 1 — v141): API Key / Bearer Auth, Full CORS, /api/v1/* Routing & Headless Health."""

from __future__ import annotations

import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PUBLIC_API_PATHS = frozenset({
    "/api/health",
    "/api/version",
    "/api/openapi.json",
    "/api/docs",
})


class CoreAPIManager:
    """Manages Core API authentication keys, CORS policy, path normalization (/api/v1/*), and health checks."""

    def __init__(self, memory_dir: str | Path) -> None:
        self._lock = threading.RLock()
        self.memory_dir = Path(memory_dir).resolve()
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.memory_dir / "core_api_config.json"
        self._config: dict[str, Any] = self._load_or_init()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat()

    @staticmethod
    def _mask_key(key: str) -> str:
        s = str(key or "")
        if len(s) <= 12:
            return "••••" if s else ""
        return f"{s[:10]}••••{s[-4:]}"

    def _default_config(self) -> dict[str, Any]:
        env_key = str(os.environ.get("PRISMA_API_KEY") or "").strip()
        master_key = env_key or f"pk_prisma_{secrets.token_hex(16)}"
        return {
            "require_auth_all": False,
            "require_auth_remote": True,
            "cors_allowed_origins": ["*"],
            "keys": [
                {
                    "id": "key_default",
                    "name": "Default App Key",
                    "key": master_key,
                    "scopes": ["read", "chat", "voice", "admin"],
                    "enabled": True,
                    "created_at": self._now_iso(),
                }
            ],
        }

    def _load_or_init(self) -> dict[str, Any]:
        if self.config_path.exists():
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg = self._default_config()
                    cfg.update(raw)
                    if not isinstance(cfg.get("keys"), list) or not cfg["keys"]:
                        cfg["keys"] = self._default_config()["keys"]
                    if not isinstance(cfg.get("cors_allowed_origins"), list):
                        cfg["cors_allowed_origins"] = ["*"]
                    return cfg
            except Exception:
                pass
        cfg = self._default_config()
        self._save_locked(cfg)
        return cfg

    def _save_locked(self, cfg: dict[str, Any]) -> None:
        try:
            self.config_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def normalize_api_path(path: str) -> tuple[str, bool]:
        """Map /api/v1/<rest> -> /api/<rest> so all Core API endpoints work identically on both paths."""
        if path == "/api/v1":
            return "/api", True
        if path.startswith("/api/v1/"):
            return "/api/" + path[len("/api/v1/"):], True
        return path, False

    def cors_headers(self, origin: str = "") -> list[tuple[str, str]]:
        with self._lock:
            allowed = list(self._config.get("cors_allowed_origins") or ["*"])
        allow_origin = "*"
        if origin:
            if "*" in allowed:
                allow_origin = origin
            elif origin in allowed:
                allow_origin = origin
            else:
                allow_origin = allowed[0] if allowed else "*"
        return [
            ("Access-Control-Allow-Origin", allow_origin),
            ("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD"),
            ("Access-Control-Allow-Headers", "Authorization, Content-Type, X-API-Key, X-Requested-With, Accept"),
            ("Access-Control-Expose-Headers", "X-Request-Id, X-Prisma-API-Version"),
            ("Access-Control-Max-Age", "86400"),
            ("Vary", "Origin"),
        ]

    @staticmethod
    def _extract_token(headers: Any, qs: dict[str, list[str]]) -> str:
        auth = ""
        api_key_hdr = ""
        if headers is not None:
            auth = str(headers.get("Authorization") or "").strip()
            api_key_hdr = str(headers.get("X-API-Key") or "").strip()
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        if api_key_hdr:
            return api_key_hdr
        if qs and qs.get("api_key"):
            return str(qs["api_key"][0] or "").strip()
        return ""

    def _is_valid_key(self, token: str) -> dict[str, Any] | None:
        if not token:
            return None
        env_key = str(os.environ.get("PRISMA_API_KEY") or "").strip()
        if env_key and secrets.compare_digest(token, env_key):
            return {"id": "env_master", "name": "PRISMA_API_KEY", "scopes": ["read", "chat", "voice", "admin"]}
        with self._lock:
            for item in self._config.get("keys") or []:
                if not item.get("enabled", True):
                    continue
                kval = str(item.get("key") or "")
                if kval and secrets.compare_digest(token, kval):
                    return {"id": item.get("id"), "name": item.get("name"), "scopes": list(item.get("scopes") or [])}
        return None

    def check_auth(
        self,
        normalized_path: str,
        headers: Any,
        qs: dict[str, list[str]],
        client_ip: str = "127.0.0.1",
    ) -> tuple[bool, dict[str, Any] | None]:
        """Return (allowed, error_payload). Public health/version & webhooks bypass auth."""
        if not normalized_path.startswith("/api/"):
            return True, None
        if normalized_path in PUBLIC_API_PATHS or normalized_path.startswith("/api/webhooks/"):
            return True, None

        token = self._extract_token(headers, qs)
        matched = self._is_valid_key(token)
        if matched is not None:
            return True, None

        is_local = str(client_ip or "").strip() in ("127.0.0.1", "::1", "localhost", "")
        with self._lock:
            req_all = bool(self._config.get("require_auth_all", False))
            req_remote = bool(self._config.get("require_auth_remote", True))

        if req_all or (req_remote and not is_local):
            return False, {
                "ok": False,
                "code": "UNAUTHORIZED",
                "error": "Missing or invalid API Key. Pass 'Authorization: Bearer <key>' or 'X-API-Key: <key>'.",
            }
        return True, None

    def get_public_config(self) -> dict[str, Any]:
        with self._lock:
            return {
                "require_auth_all": bool(self._config.get("require_auth_all", False)),
                "require_auth_remote": bool(self._config.get("require_auth_remote", True)),
                "cors_allowed_origins": list(self._config.get("cors_allowed_origins") or ["*"]),
                "keys": [
                    {
                        "id": k.get("id"),
                        "name": k.get("name"),
                        "masked_key": self._mask_key(str(k.get("key") or "")),
                        "scopes": list(k.get("scopes") or []),
                        "enabled": bool(k.get("enabled", True)),
                        "created_at": k.get("created_at", ""),
                    }
                    for k in (self._config.get("keys") or [])
                ],
            }

    def update_config(self, updates: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "require_auth_all" in updates:
                self._config["require_auth_all"] = bool(updates["require_auth_all"])
            elif "allow_localhost_bypass" in updates:
                self._config["require_auth_all"] = not bool(updates["allow_localhost_bypass"])
            if "require_auth_remote" in updates:
                self._config["require_auth_remote"] = bool(updates["require_auth_remote"])
            elif "auth_enabled" in updates:
                self._config["require_auth_remote"] = bool(updates["auth_enabled"])
            if "cors_allowed_origins" in updates:
                raw_o = updates["cors_allowed_origins"]
                if isinstance(raw_o, str):
                    origins = [x.strip() for x in raw_o.split(",") if x.strip()]
                elif isinstance(raw_o, list):
                    origins = [str(x).strip() for x in raw_o if str(x).strip()]
                else:
                    origins = ["*"]
                self._config["cors_allowed_origins"] = origins or ["*"]
            self._save_locked(self._config)
        return self.get_public_config()

    def create_key(self, name: str, scopes: list[str] | None = None) -> dict[str, Any]:
        clean_name = str(name or "").strip() or "Mobile App Key"
        valid_scopes = [s for s in (scopes or ["read", "chat", "voice", "admin"]) if s in ("read", "chat", "voice", "admin")]
        if not valid_scopes:
            valid_scopes = ["read", "chat", "voice"]
        new_item = {
            "id": f"key_{secrets.token_hex(4)}",
            "name": clean_name,
            "key": f"pk_prisma_{secrets.token_hex(16)}",
            "scopes": valid_scopes,
            "enabled": True,
            "created_at": self._now_iso(),
        }
        with self._lock:
            self._config.setdefault("keys", []).append(new_item)
            self._save_locked(self._config)
        return dict(new_item)

    def revoke_key(self, key_id: str) -> bool:
        target = str(key_id or "").strip()
        with self._lock:
            keys = list(self._config.get("keys") or [])
            new_keys = [k for k in keys if str(k.get("id") or "") != target]
            if len(new_keys) == len(keys):
                return False
            self._config["keys"] = new_keys
            self._save_locked(self._config)
            return True

    def get_health(self, ctx: Any, server_version: str) -> dict[str, Any]:
        running_sessions = len(ctx.list_running_sessions()) if hasattr(ctx, "list_running_sessions") else 0
        voice_jobs_running = 0
        if hasattr(ctx, "voice_jobs") and ctx.voice_jobs is not None:
            voice_jobs_running = sum(
                1 for j in ctx.voice_jobs.list_jobs(ctx, limit=30)
                if j.get("status") in ("running", "awaiting_approval")
            )
        return {
            "ok": True,
            "service": "prisma-core-api",
            "version": server_version,
            "api_version": "v1",
            "headless": bool(getattr(ctx, "api_only", False)),
            "port": getattr(ctx, "server_port", None),
            "hub_port": getattr(getattr(ctx, "tunnel_manager", None), "standalone_port", None),
            "project_root": str(Path(__file__).resolve().parent.parent.parent),
            "active_profile": ctx.orchestrator.active_profile,
            "active_session_id": ctx.orchestrator.get_active_session_id(),
            "running_sessions": running_sessions,
            "voice_jobs_running": voice_jobs_running,
            "openapi": "/api/v1/openapi.json",
            "docs": "/api/v1/docs",
            "timestamp": self._now_iso(),
        }
