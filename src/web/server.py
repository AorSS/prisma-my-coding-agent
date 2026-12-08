"""Local Browser Control Center Server with Live Execution Progress, Pause/Resume/Break, Mid-Run Steering, Isolated Profiles & Cross-Channel Sessions."""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import os
import mimetypes
import re
import secrets
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
import time
import urllib.parse
from urllib.parse import parse_qs, unquote, urlparse

import yaml

from src.agents.base_agent import BaseAgent
from src.agents.execution_controller import ExecutionController
from src.agents.orchestrator import Orchestrator
from src.tools.stage_tools import apply_incremental_3d_edit, get_session_model3d, get_stage_snapshot_for_session, save_session_model3d
from src.config_loader import load_config, resolve_flow_profile
from src.hot_reload import HotReloadWatcher
from src.llm_client import LLMClient
from src.mcp.mcp_client import MCPServerConfig
from src.memory.memory_manager import MemoryManager
from src.translators import list_translators
from src.translators.model_catalog import MODEL_CATALOG, fetch_remote_models
from src.web.voice_jobs import VoiceJobManager
from src.web.core_api import CoreAPIManager
from src.extensibility import FeatureFlags, HookRegistry, PluginManager
from src.web.middleware import apply_standard_security_headers
from src.ops.metrics import GLOBAL_METRICS
from src.ops.rbac import RBACManager
from src.ops.trace_context import generate_request_id, request_trace_scope
from src.web.auth import CSRF_HEADER
from src.web.schemas import PayloadValidationError, validate_route_payload
from src.web.security import RateLimiter, validate_json_size
from src.web.openapi_spec import build_openapi_spec, render_docs_html
from src.web.queue_manager import PromptQueueManager

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
SERVER_VERSION = "v1.0.0-alpha"


from src.web.context import WebAppContext  # re-exported for modular architecture
from src.web.routes_get import handle_get
from src.web.routes_mutations import handle_delete, handle_patch, handle_put
from src.logging_config import setup_logging
from src.secrets_manager import load_dotenv
from src.web.routes import build_app_router
from src.web.routes_post import handle_post


def make_handler(ctx: WebAppContext):
    load_dotenv(PROJECT_ROOT / ".env")
    setup_logging(log_dir=PROJECT_ROOT / "workspace_memory" / "logs")
    app_router = build_app_router()
    rate_limiter = RateLimiter(max_requests=600, window_seconds=60.0)
    rbac_manager = RBACManager()
    idem_lock = threading.Lock()
    idem_cache: dict[tuple[str, str, str], tuple[float, int, Any]] = {}
    _STATUS_ERROR_CODES = {
        400: 'bad_request',
        401: 'unauthorized',
        403: 'forbidden',
        404: 'not_found',
        409: 'conflict',
        413: 'payload_too_large',
        422: 'validation_error',
        429: 'rate_limited',
        500: 'internal_error',
        503: 'service_unavailable',
    }
    def _required_rbac_perm(method: str, norm_path: str) -> str | None:
        m = method.upper()
        if m in ('GET', 'HEAD', 'OPTIONS'):
            return None
        if norm_path.startswith(('/api/config', '/api/system', '/api/security')):
            return 'config:write'
        if norm_path.startswith('/api/chat'):
            return 'chat:send'
        return None
    if not hasattr(ctx, "feature_flags"):
        ctx.feature_flags = FeatureFlags()
    if not hasattr(ctx, "hooks"):
        ctx.hooks = HookRegistry()
    if not hasattr(ctx, "plugin_manager"):
        ctx.plugin_manager = PluginManager(PROJECT_ROOT / "plugins")
        if ctx.feature_flags.is_enabled("plugin_autoload"):
            ctx.plugin_manager.discover_and_load(ctx.hooks, router=app_router)
    class AgentWebHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def handle(self) -> None:
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return

        def _send_cors_headers(self) -> None:
            origin = self.headers.get("Origin", "") if self.headers else ""
            for hk, hv in ctx.core_api.cors_headers(origin):
                self.send_header(hk, hv)
            self.send_header("X-Prisma-API-Version", "v1")
            self.send_header("X-Request-Id", getattr(self, "_req_id", secrets.token_hex(4)))

        def _prepare_api_request(self) -> tuple[str, dict[str, list[str]], bool]:
            incoming_rid = (self.headers.get("X-Request-Id") or self.headers.get("X-Request-ID") or "").strip() if self.headers else ""
            self._req_id = incoming_rid[:64] if incoming_rid else generate_request_id()
            self._req_started = time.perf_counter()
            parsed = urlparse(self.path)
            raw_path = parsed.path.rstrip("/") or "/"
            norm_path, _ = ctx.core_api.normalize_api_path(raw_path)
            self._norm_path = norm_path
            qs = parse_qs(parsed.query)
            client_ip = self.client_address[0] if self.client_address else "127.0.0.1"
            if norm_path.startswith("/api/") and ctx.feature_flags.is_enabled("rate_limiting"):
                rl_ok, retry_after = rate_limiter.allow(client_ip)
                if not rl_ok:
                    self._send_json(
                        {"ok": False, "code": "rate_limited", "error": "Rate limit exceeded", "retry_after": retry_after, "request_id": self._req_id},
                        status=429,
                    )
                    return norm_path, qs, False
            allowed, err_payload = ctx.core_api.check_auth(norm_path, self.headers, qs, client_ip=client_ip)
            if not allowed and err_payload is not None:
                err_out = dict(err_payload)
                err_out["request_id"] = self._req_id
                self._send_json(err_out, status=401)
                return norm_path, qs, False
            # CSRF guard when WebSessionAuth is enabled and request uses cookie session
            web_auth = getattr(ctx, "web_auth", None)
            if (
                web_auth is not None
                and getattr(web_auth, "enabled", False)
                and self.command in ("POST", "PUT", "PATCH", "DELETE")
                and norm_path not in ("/api/auth/login", "/api/auth/logout")
                and not (self.headers.get("Authorization") or self.headers.get("X-API-Key"))
            ):
                cookie_tok = web_auth.extract_cookie_token(self.headers.get("Cookie", ""))
                csrf_hdr = self.headers.get(CSRF_HEADER, "")
                if not web_auth.verify_csrf(cookie_tok, csrf_hdr):
                    self._send_json({"ok": False, "code": "csrf_invalid", "error": "Invalid or missing CSRF token"}, status=403)
                    return norm_path, qs, False
            # RBAC guard when X-Prisma-Role header is provided (or PRISMA_ENFORCE_RBAC=1)
            req_perm = _required_rbac_perm(self.command, norm_path)
            if req_perm is not None:
                role_hdr = (self.headers.get("X-Prisma-Role") or "").strip() if self.headers else ""
                if role_hdr or os.environ.get("PRISMA_ENFORCE_RBAC", "").strip() == "1":
                    eff_role = role_hdr or "viewer"
                    if not rbac_manager.check_permission(eff_role, req_perm):
                        self._send_json(
                            {"ok": False, "code": "forbidden", "error": f"Role '{eff_role}' lacks permission '{req_perm}'"},
                            status=403,
                        )
                        return norm_path, qs, False
            # Idempotency-Key replay on POST mutations
            idem_key = (self.headers.get("Idempotency-Key") or "").strip() if self.headers else ""
            if self.command == "POST" and idem_key:
                ck = (self.command, norm_path, idem_key)
                now_ts = time.monotonic()
                with idem_lock:
                    hit = idem_cache.get(ck)
                    if hit is not None and (now_ts - hit[0]) < 300.0:
                        self._idem_replayed = True
                        self._send_json(hit[2], status=hit[1])
                        return norm_path, qs, False
                self._idem_key = ck
            return norm_path, qs, True

        def _send_json(self, payload: Any, status: int = 200) -> None:
            _dur = max(0.0, time.perf_counter() - getattr(self, '_req_started', time.perf_counter()))
            _pg = (getattr(self, 'path', '/').split('?', 1)[0] or '/')
            GLOBAL_METRICS.record_http(getattr(self, 'command', 'GET'), _pg, status, _dur)
            if status >= 400 and isinstance(payload, dict):
                payload = dict(payload)
                payload.setdefault("ok", False)
                payload.setdefault("code", _STATUS_ERROR_CODES.get(status, "error"))
                payload.setdefault("request_id", getattr(self, "_req_id", ""))
            idem_ck = getattr(self, "_idem_key", None)
            if idem_ck is not None and not getattr(self, "_idem_replayed", False) and status < 500:
                with idem_lock:
                    if len(idem_cache) > 512:
                        idem_cache.clear()
                    idem_cache[idem_ck] = (time.monotonic(), status, payload)
                self._idem_key = None
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            ae_hdr = str(self.headers.get("Accept-Encoding") or "") if self.headers else ""
            use_gz = ("gzip" in ae_hdr.lower()) and len(body) >= 1024
            if use_gz:
                body = gzip.compress(body, compresslevel=6)
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                apply_standard_security_headers(self.send_header)
                self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
                if use_gz:
                    self.send_header("Content-Encoding", "gzip")
                    self.send_header("Vary", "Accept-Encoding")
                if getattr(self, "_idem_replayed", False):
                    self.send_header("X-Idempotent-Replayed", "true")
                self._send_cors_headers()
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return

        def _read_raw_and_json(self) -> tuple[bytes, dict[str, Any]]:
            length = int(self.headers.get("Content-Length", "0"))
            validate_json_size(length)
            if length <= 0:
                data: dict[str, Any] = {}
                raw = b""
            else:
                raw = self.rfile.read(length)
                data = json.loads(raw.decode("utf-8"))
            norm_p = getattr(self, "_norm_path", "")
            if norm_p:
                ok_v, errs_v = validate_route_payload(getattr(self, "command", "POST"), norm_p, data)
                if not ok_v:
                    raise PayloadValidationError(errs_v)
            return raw, data

        def _maybe_reverse_proxy(self) -> bool:
            tm = getattr(ctx, "tunnel_manager", None)
            if tm is None:
                return False
            matched = tm.match_route(self.path)
            if matched is None:
                return False
            _, target_url = matched
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            req_headers = {k: v for k, v in self.headers.items()}
            client_ip = self.client_address[0] if self.client_address else "127.0.0.1"
            orig_host = self.headers.get("Host", "")
            status, resp_headers, resp_body = tm.forward_http(
                method=self.command,
                target_url=target_url,
                headers=req_headers,
                body=body,
                client_ip=client_ip,
                orig_host=orig_host,
            )
            try:
                self.send_response(status)
                for k, v in resp_headers:
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(resp_body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(resp_body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            return True

        def do_OPTIONS(self) -> None:
            if self._maybe_reverse_proxy():
                return
            self._req_id = secrets.token_hex(4)
            self.send_response(204)
            self._send_cors_headers()
            self.end_headers()

        def do_HEAD(self) -> None:
            if self._maybe_reverse_proxy():
                return
            self._req_id = secrets.token_hex(4)
            self.send_response(200)
            self._send_cors_headers()
            self.end_headers()

        def _read_json(self) -> dict[str, Any]:
            _, data = self._read_raw_and_json()
            return data

        def _try_router(self) -> bool:
            parsed = urlparse(self.path)
            raw_path = parsed.path.rstrip("/") or "/"
            norm_path, _ = ctx.core_api.normalize_api_path(raw_path)
            if app_router.match(self.command, norm_path) is None:
                return False
            if self._maybe_reverse_proxy():
                return True
            path, qs, auth_ok = self._prepare_api_request()
            if not auth_ok:
                return True
            return app_router.dispatch(
                self.command,
                path,
                qs,
                self,
                ctx,
                static_dir=STATIC_DIR,
                server_version=SERVER_VERSION,
                project_root=PROJECT_ROOT,
            )

        def _run_with_trace(self, fn: Any) -> None:
            incoming_rid = (self.headers.get("X-Request-Id") or self.headers.get("X-Request-ID") or "").strip() if self.headers else ""
            with request_trace_scope(incoming_rid or None) as rid:
                self._req_id = rid
                try:
                    fn()
                except PayloadValidationError as pve:
                    self._send_json({"ok": False, "code": "validation_error", "error": pve.errors}, status=422)

        def _sync_ui_locale(self) -> None:
            loc = (self.headers.get("X-Prisma-Locale") or "").strip().lower().split("-")[0]
            if loc in ("th", "en", "ja", "zh", "ko", "es", "fr", "de", "vi", "ar"):
                ctx.ui_locale = loc

        def do_GET(self) -> None:
            self._sync_ui_locale()
            def _exec() -> None:
                if self._try_router():
                    return
                handle_get(self, ctx, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT)
            self._run_with_trace(_exec)

        def do_POST(self) -> None:
            self._sync_ui_locale()
            def _exec() -> None:
                if self._try_router():
                    return
                handle_post(self, ctx, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT)
            self._run_with_trace(_exec)

        def do_PUT(self) -> None:
            def _exec() -> None:
                if self._try_router():
                    return
                handle_put(self, ctx, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT)
            self._run_with_trace(_exec)

        def do_PATCH(self) -> None:
            def _exec() -> None:
                if self._try_router():
                    return
                handle_patch(self, ctx, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT)
            self._run_with_trace(_exec)

        def do_DELETE(self) -> None:
            def _exec() -> None:
                if self._try_router():
                    return
                handle_delete(self, ctx, STATIC_DIR=STATIC_DIR, SERVER_VERSION=SERVER_VERSION, PROJECT_ROOT=PROJECT_ROOT)
            self._run_with_trace(_exec)

    return AgentWebHandler


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


def create_server(
    workspace_root: str | Path,
    config_path: str | Path,
    host: str = "127.0.0.1",
    port: int | None = None,
    llm_client: LLMClient | None = None,
    api_only: bool = False,
    persist_port: bool = False,
) -> tuple[ThreadingHTTPServer, WebAppContext]:
    from src.port_manager import bind_http_server_with_fallback, get_preferred_port, save_runtime_ports

    ctx = WebAppContext(workspace_root=workspace_root, config_path=config_path, llm_client=llm_client, api_only=api_only)
    requested_port = (
        0
        if port == 0
        else get_preferred_port(
            "web",
            explicit_port=port,
            project_root=PROJECT_ROOT,
            env_var="PRISMA_PORT",
            state_path=ctx.orchestrator.memory_dir / "runtime_ports.json",
        )
    )
    server, actual_port = bind_http_server_with_fallback(
        ReusableThreadingHTTPServer,
        host,
        requested_port,
        make_handler(ctx),
    )
    ctx.server_host = host
    ctx.server_port = actual_port
    if hasattr(ctx, "tunnel_manager") and ctx.tunnel_manager is not None:
        ctx.tunnel_manager.prisma_port = actual_port
    if hasattr(ctx, "autostart") and ctx.autostart is not None:
        ctx.autostart.web_port = actual_port
    if persist_port and actual_port > 0:
        save_runtime_ports(
            PROJECT_ROOT,
            web_port=actual_port,
            host=host,
            state_path=ctx.orchestrator.memory_dir / "runtime_ports.json",
        )
        if hasattr(ctx, "tunnel_manager") and ctx.tunnel_manager is not None:
            ctx.tunnel_manager.save()
    return server, ctx


def main(argv: list[str] | None = None) -> int:
    from src.port_manager import get_preferred_port

    parser = argparse.ArgumentParser(description=f"Prisma — Multi-Agent AI Core Control Center ({SERVER_VERSION})")
    parser.add_argument("--workspace", type=str, default=".", help="Target repository path")
    parser.add_argument("--config", type=str, default=str(PROJECT_ROOT / "config.yaml"))
    parser.add_argument("--host", type=str, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=None, help="Preferred port (remembers last bound port; auto-switches on conflict)")
    parser.add_argument("--api-only", action="store_true", help="Run as pure Headless Core API (no built-in HTML UI)")
    parser.add_argument("--open", action="store_true", help="Open browser automatically on the actual bound port")
    args = parser.parse_args(argv)

    preferred_port = get_preferred_port("web", explicit_port=args.port, project_root=PROJECT_ROOT, env_var="PRISMA_PORT")
    server, ctx = create_server(
        args.workspace,
        args.config,
        host=args.host,
        port=preferred_port,
        api_only=bool(args.api_only),
        persist_port=True,
    )
    actual_port = server.server_address[1]
    if preferred_port > 0 and actual_port != preferred_port:
        print(f"[Port] Port {preferred_port} is busy -> switched to {actual_port} (remembered for next launch)")
    if args.open:
        import webbrowser
        browser_host = "127.0.0.1" if args.host in ("0.0.0.0", "::", "") else args.host
        webbrowser.open(f"http://{browser_host}:{actual_port}")
    if args.api_only:
        print(f"◈ Prisma Core API ({SERVER_VERSION}) running at http://{args.host}:{actual_port}")
    else:
        print(f"◈ Prisma Web UI ({SERVER_VERSION}) running at http://{args.host}:{actual_port}")
    print(f"Workspace: {Path(args.workspace).resolve()}")
    from ..ops.resilience import GracefulShutdownManager
    shutdown_mgr = GracefulShutdownManager()
    shutdown_mgr.register_cleanup(ctx.shutdown)
    shutdown_mgr.register_cleanup(server.server_close)
    shutdown_mgr.install_signal_handlers()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Web UI...")
    finally:
        shutdown_mgr.trigger_shutdown("server_exit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
