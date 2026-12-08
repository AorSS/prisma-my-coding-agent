"""Multi-Platform, i18n, Device JWT Auth, Delta Sync & Metrics domain routes."""

from __future__ import annotations

from src.i18n import get_i18n
from src.observability import get_metrics
from src.web.device_auth import DeviceAuthManager
from src.web.framework import PrismaRouter, Request
from src.web.platform_sync import IdempotencyStore, PushNotificationDispatcher, RealtimeEventBus

router = PrismaRouter()


def _ensure_platform_services(ctx) -> tuple[DeviceAuthManager, RealtimeEventBus, IdempotencyStore, PushNotificationDispatcher]:
    if not hasattr(ctx, "device_auth"):
        ctx.device_auth = DeviceAuthManager()
    if not hasattr(ctx, "event_bus"):
        ctx.event_bus = RealtimeEventBus()
    if not hasattr(ctx, "idempotency_store"):
        ctx.idempotency_store = IdempotencyStore()
    if not hasattr(ctx, "push_dispatcher"):
        ctx.push_dispatcher = PushNotificationDispatcher()
    return ctx.device_auth, ctx.event_bus, ctx.idempotency_store, ctx.push_dispatcher


@router.get("/api/i18n/locales")
def list_i18n_locales(req: Request) -> dict:
    i18n = get_i18n()
    accept_lang = req.handler.headers.get("Accept-Language", "") if req.handler.headers else ""
    return {
        "ok": True,
        "detected_locale": i18n.negotiate_accept_language(accept_lang),
        "locales": i18n.list_locales(),
    }


@router.get("/api/i18n/{locale}")
def get_i18n_bundle(req: Request) -> dict:
    i18n = get_i18n()
    code = i18n.normalize_locale(req.params.get("locale"))
    return {"ok": True, "locale": code, "messages": i18n.get_bundle(code)}


@router.post("/api/auth/device/token")
def issue_device_token(req: Request) -> dict:
    dev_auth, _, _, _ = _ensure_platform_services(req.ctx)
    body = req.json()
    return dev_auth.issue_device_tokens(
        device_name=str(body.get("device_name", "Prisma Client")),
        platform=str(body.get("platform", "web")),
        user=str(body.get("user", "admin")),
        push_token=str(body.get("push_token", "")),
        client_version=str(body.get("client_version", "")),
        device_id=body.get("device_id"),
    )


@router.post("/api/auth/device/refresh")
def refresh_device_token(req: Request) -> None:
    dev_auth, _, _, _ = _ensure_platform_services(req.ctx)
    body = req.json()
    res = dev_auth.rotate_refresh_token(str(body.get("refresh_token", "")))
    if res is None:
        req.send_json({"ok": False, "error": "Invalid or expired refresh token"}, status=401)
        return
    req.send_json(res, status=200)


@router.get("/api/auth/devices")
def list_registered_devices(req: Request) -> dict:
    dev_auth, _, _, _ = _ensure_platform_services(req.ctx)
    return {"ok": True, "devices": dev_auth.list_devices()}


@router.delete("/api/auth/devices/{device_id}")
def revoke_registered_device(req: Request) -> dict:
    dev_auth, _, _, _ = _ensure_platform_services(req.ctx)
    ok = dev_auth.revoke_device(req.params["device_id"])
    return {"ok": ok, "device_id": req.params["device_id"]}


@router.get("/api/sync")
def delta_sync(req: Request) -> dict:
    _, bus, _, _ = _ensure_platform_services(req.ctx)
    since_raw = (req.query.get("since_seq") or ["0"])[0]
    try:
        since_seq = int(since_raw)
    except ValueError:
        since_seq = 0
    return {
        "ok": True,
        "current_seq": bus.current_seq,
        "events": bus.replay_since(since_seq),
    }


@router.get("/api/metrics")
def get_prometheus_metrics(req: Request) -> None:
    text = get_metrics().render_prometheus().encode("utf-8")
    req.handler.send_response(200)
    req.handler.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
    req.handler.send_header("Content-Length", str(len(text)))
    req.handler.end_headers()
    req.handler.wfile.write(text)
