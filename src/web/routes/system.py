"""System, health, OpenAPI, and Cloud Auto-Update domain routes."""

from __future__ import annotations

from src.web.framework import PrismaRouter, Request
from src.web.middleware import apply_standard_security_headers
from src.web.openapi_spec import build_openapi_spec, render_docs_html

router = PrismaRouter()


@router.get("/api/health")
def get_health(req: Request) -> dict:
    return req.ctx.core_api.get_health(req.ctx, req.server_version)


@router.get("/api/openapi.json")
def get_openapi_spec(req: Request) -> dict:
    proto = (req.handler.headers.get("X-Forwarded-Proto") or "http").split(",")[0].strip() or "http"
    host_hdr = (
        req.handler.headers.get("X-Forwarded-Host") or req.handler.headers.get("Host") or ""
    ).split(",")[0].strip()
    base_u = f"{proto}://{host_hdr}" if host_hdr else ""
    return build_openapi_spec(server_version=req.server_version, base_url=base_u)


@router.get("/api/docs")
def get_docs_html(req: Request) -> None:
    docs_html = render_docs_html(server_version=req.server_version, spec_url="/api/v1/openapi.json").encode("utf-8")
    req.handler.send_response(200)
    req.handler.send_header("Content-Type", "text/html; charset=utf-8")
    apply_standard_security_headers(req.handler.send_header)
    req.handler.send_header("Content-Length", str(len(docs_html)))
    req.handler.end_headers()
    req.handler.wfile.write(docs_html)


@router.get("/api/system/auto-update")
def get_auto_update_status(req: Request) -> dict:
    return req.ctx.cloud_updater.get_status()


@router.post("/api/system/auto-update/check")
def post_auto_update_check(req: Request) -> dict:
    return req.ctx.cloud_updater.check_now()


@router.post("/api/system/auto-update/config")
def post_auto_update_config(req: Request) -> dict:
    body = req.json()
    return req.ctx.cloud_updater.update_config(body)


@router.post("/api/system/auto-update/apply")
def post_auto_update_apply(req: Request) -> dict:
    body = req.json()
    auto_rst = bool(body.get("auto_restart", True)) if isinstance(body, dict) else True
    res_cu = req.ctx.cloud_updater.apply_cloud_update(auto_restart=auto_rst)
    if isinstance(res_cu, dict) and res_cu.get("updated_count", 0) > 0:
        req.ctx._notify_live_reload("ui_reloaded", bump_ui=True)
    return res_cu


@router.get("/api/system/features")
def get_feature_flags(req: Request) -> dict:
    ff = getattr(req.ctx, "feature_flags", None)
    hooks = getattr(req.ctx, "hooks", None)
    pm = getattr(req.ctx, "plugin_manager", None)
    return {
        "ok": True,
        "features": ff.to_dict() if ff else {},
        "hooks": hooks.list_events() if hooks else {},
        "plugins": pm.loaded_plugins if pm else [],
    }
