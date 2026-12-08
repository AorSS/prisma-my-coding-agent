"""100% Pure Headless FastAPI / ASGI Production API (`uvicorn src.web.asgi_app:create_fastapi_app --factory`).

Serves exclusively JSON/REST/SSE/OpenAPI/Prometheus API endpoints with zero HTML template or UI asset coupling.
For the bundled Web Studio UI, run `python3 run.py --web`.
"""

import io
import json
import os
from email.message import Message
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple, Union
from urllib.parse import parse_qs, urlparse

from src.ops.metrics import GLOBAL_METRICS
from src.ops.trace_context import generate_request_id, request_trace_scope
from src.web.context import WebAppContext
from src.web.middleware import SECURITY_HEADERS
from src.web.openapi_spec import build_openapi_spec
from src.web.routes import build_app_router
from src.web.routes_get import handle_get
from src.web.routes_mutations import handle_delete, handle_patch, handle_put
from src.web.routes_post import handle_post
from src.web.schemas import PayloadValidationError, validate_route_payload
from src.web.security import validate_json_size
from src.web.server import PROJECT_ROOT, SERVER_VERSION, STATIC_DIR


class _ASGIHandlerBridge:
    """Adapts a FastAPI/Starlette Request into the stdlib handler interface for 100% API route parity."""

    def __init__(self, method: str, full_url_path: str, headers_dict: Dict[str, str], body_bytes: bytes, client_ip: str, ctx: WebAppContext) -> None:
        self.command = method.upper()
        self.path = full_url_path
        self.client_address = (client_ip or "127.0.0.1", 0)
        msg = Message()
        for k, v in headers_dict.items():
            msg[k] = v
        if "Content-Length" not in msg and body_bytes:
            msg["Content-Length"] = str(len(body_bytes))
        self.headers = msg
        self.rfile = io.BytesIO(body_bytes)
        self.wfile = io.BytesIO()
        self._ctx = ctx
        self._req_id = (headers_dict.get("x-request-id") or "").strip() or generate_request_id()
        self._norm_path = urlparse(full_url_path).path.rstrip("/") or "/"
        self.status_code: int = 200
        self.resp_headers: Dict[str, str] = {}

    def send_response(self, code: int, message: Optional[str] = None) -> None:
        self.status_code = int(code)

    def send_header(self, keyword: str, value: str) -> None:
        self.resp_headers[keyword] = value

    def end_headers(self) -> None:
        return

    def _maybe_reverse_proxy(self) -> bool:
        return False

    def _prepare_api_request(self) -> Tuple[str, Dict[str, List[str]], bool]:
        parsed = urlparse(self.path)
        raw_path = parsed.path.rstrip("/") or "/"
        norm_path, _ = self._ctx.core_api.normalize_api_path(raw_path)
        self._norm_path = norm_path
        qs = parse_qs(parsed.query)
        allowed, err_payload = self._ctx.core_api.check_auth(norm_path, self.headers, qs, client_ip=self.client_address[0])
        if not allowed and err_payload is not None:
            err_out = dict(err_payload)
            err_out["request_id"] = self._req_id
            self._send_json(err_out, status=401)
            return norm_path, qs, False
        return norm_path, qs, True

    def _send_json(self, payload: Any, status: int = 200) -> None:
        if status >= 400 and isinstance(payload, dict):
            payload = dict(payload)
            payload.setdefault("ok", False)
            payload.setdefault("request_id", self._req_id)
        self.status_code = int(status)
        self.resp_headers["Content-Type"] = "application/json; charset=utf-8"
        self.resp_headers["X-Request-Id"] = self._req_id
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.wfile.write(body)

    def _read_raw_and_json(self) -> Tuple[bytes, Dict[str, Any]]:
        raw = self.rfile.getvalue()
        validate_json_size(len(raw))
        data: Dict[str, Any] = json.loads(raw.decode("utf-8")) if raw else {}
        if self._norm_path:
            ok_v, errs_v = validate_route_payload(self.command, self._norm_path, data)
            if not ok_v:
                raise PayloadValidationError(errs_v)
        return raw, data

    def _read_json(self) -> Dict[str, Any]:
        _, data = self._read_raw_and_json()
        return data


def create_asgi_app(
    workspace_root: Union[str, Path] = ".",
    config_path: Optional[Union[str, Path]] = None,
) -> Any:
    """Create a 100% pure headless FastAPI ASGI application backed by WebAppContext & PrismaFramework."""
    try:
        from fastapi import FastAPI, Request, Response
        from fastapi.middleware.cors import CORSMiddleware
        from pydantic import BaseModel
    except ImportError as exc:
        raise RuntimeError(
            "FastAPI is not installed. Install with `pip install fastapi uvicorn` or use `python3 run.py --web`."
        ) from exc

    class AutoUpdateConfigModel(BaseModel):
        source: Literal["gdrive", "github", "both"] = "gdrive"
        enabled: Optional[bool] = None
        auto_apply: Optional[bool] = None
        interval_minutes: Optional[int] = None

    cfg = Path(config_path) if config_path else (PROJECT_ROOT / "config.yaml")
    ctx = WebAppContext(workspace_root=workspace_root, config_path=cfg, api_only=True)
    app_router = build_app_router()
    app = FastAPI(title="Prisma Core API (Pure ASGI)", version=SERVER_VERSION)
    app.state.ctx = ctx

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Any, call_next: Any) -> Any:
        incoming_rid = (request.headers.get("x-request-id") or "").strip()
        with request_trace_scope(incoming_rid or None) as rid:
            resp = await call_next(request)
            for hk, hv in SECURITY_HEADERS.items():
                resp.headers[hk] = hv
            resp.headers.setdefault("X-Request-Id", rid)
            return resp

    @app.get("/")
    async def api_root() -> Dict[str, Any]:
        return {
            "ok": True,
            "service": "prisma-core-api",
            "version": SERVER_VERSION,
            "api_version": "v1",
            "runtime": "asgi",
            "headless": True,
            "health": "/api/v1/health",
            "openapi": "/api/openapi.json",
            "docs": "/docs",
            "metrics": "/metrics",
        }

    @app.get("/healthz")
    async def healthz() -> Dict[str, Any]:
        return {"ok": True, "status": "alive", "version": SERVER_VERSION, "runtime": "asgi", "headless": True}

    @app.get("/readyz")
    async def readyz() -> Dict[str, Any]:
        return {"ok": ctx.orchestrator is not None, "status": "ready", "version": SERVER_VERSION, "headless": True}

    @app.get("/api/health")
    @app.get("/api/v1/health")
    async def api_health() -> Dict[str, Any]:
        return ctx.core_api.get_health(ctx, SERVER_VERSION)

    @app.get("/api/system/features")
    @app.get("/api/v1/system/features")
    async def api_features() -> Dict[str, Any]:
        return {"ok": True, "version": SERVER_VERSION, "modules": ctx.framework.modules.list_modules()}

    @app.get("/api/auth/status")
    @app.get("/api/v1/auth/status")
    async def api_auth_status() -> Dict[str, Any]:
        return {"ok": True, "auth_enabled": bool(os.environ.get("PRISMA_WEB_PASSWORD", "").strip())}

    @app.post("/api/system/auto-update/config")
    @app.post("/api/v1/system/auto-update/config")
    async def api_auto_update_config(payload: AutoUpdateConfigModel) -> Dict[str, Any]:
        return ctx.cloud_updater.update_config(payload.dict(exclude_none=True))

    @app.get("/metrics")
    async def metrics() -> Any:
        return Response(content=GLOBAL_METRICS.render_prometheus(SERVER_VERSION), media_type="text/plain; version=0.0.4")

    @app.get("/api/framework/status")
    @app.get("/api/v1/framework/status")
    async def framework_status() -> Dict[str, Any]:
        return ctx.framework.snapshot()

    @app.get("/api/openapi.json")
    @app.get("/api/v1/openapi.json")
    async def openapi_spec() -> Dict[str, Any]:
        return build_openapi_spec(server_version=SERVER_VERSION)

    @app.api_route("/api/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def api_full_parity_bridge(full_path: str, request: Request) -> Any:
        raw_body = await request.body()
        query_str = f"?{request.url.query}" if request.url.query else ""
        full_url = f"/api/{full_path}{query_str}"
        raw_host = request.client.host if request.client else "127.0.0.1"
        client_host = "127.0.0.1" if raw_host == "testclient" else raw_host
        bridge = _ASGIHandlerBridge(
            method=request.method,
            full_url_path=full_url,
            headers_dict=dict(request.headers),
            body_bytes=raw_body,
            client_ip=client_host,
            ctx=ctx,
        )
        try:
            norm_path, qs, auth_ok = bridge._prepare_api_request()
            if auth_ok:
                dispatched = False
                if app_router.match(bridge.command, norm_path) is not None:
                    dispatched = app_router.dispatch(
                        bridge.command,
                        norm_path,
                        qs,
                        bridge,
                        ctx,
                        static_dir=STATIC_DIR,
                        server_version=SERVER_VERSION,
                        project_root=PROJECT_ROOT,
                    )
                if not dispatched:
                    fn_map = {
                        "GET": handle_get,
                        "POST": handle_post,
                        "PUT": handle_put,
                        "PATCH": handle_patch,
                        "DELETE": handle_delete,
                    }
                    handler_fn = fn_map.get(bridge.command)
                    if handler_fn is not None:
                        handler_fn(
                            bridge,
                            ctx,
                            STATIC_DIR=STATIC_DIR,
                            SERVER_VERSION=SERVER_VERSION,
                            PROJECT_ROOT=PROJECT_ROOT,
                        )
        except PayloadValidationError as pve:
            bridge._send_json({"ok": False, "code": "validation_error", "error": pve.errors}, status=422)

        media = bridge.resp_headers.pop("Content-Type", "application/json; charset=utf-8")
        return Response(content=bridge.wfile.getvalue(), status_code=bridge.status_code, headers=bridge.resp_headers, media_type=media)

    return app


def create_fastapi_app(workspace: Union[str, Path] = ".", config_path: Optional[Union[str, Path]] = None) -> Any:
    """Alias for `create_asgi_app`."""
    return create_asgi_app(workspace_root=workspace, config_path=config_path)
