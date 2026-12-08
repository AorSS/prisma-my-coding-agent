"""Authentication & CSRF session routes for Prisma Web UI."""

from __future__ import annotations

from src.web.auth import WebSessionAuth
from src.web.framework import PrismaRouter, Request

router = PrismaRouter()


def _get_auth(req: Request) -> WebSessionAuth:
    auth = getattr(req.ctx, "web_auth", None)
    if auth is None:
        auth = WebSessionAuth()
        req.ctx.web_auth = auth
    return auth


@router.get("/api/auth/status")
def get_auth_status(req: Request) -> dict:
    auth = _get_auth(req)
    cookie_hdr = req.handler.headers.get("Cookie", "") if req.handler.headers else ""
    tok = auth.extract_cookie_token(cookie_hdr)
    sess = auth.verify_session_token(tok)
    return {
        "ok": True,
        "auth_enabled": auth.enabled,
        "authenticated": (not auth.enabled) or (sess is not None),
        "user": sess["user"] if sess else ("local" if not auth.enabled else None),
        "csrf_token": sess["csrf"] if sess else "",
    }


@router.post("/api/auth/login")
def post_auth_login(req: Request) -> None:
    auth = _get_auth(req)
    body = req.json()
    password = str(body.get("password", ""))
    if not auth.verify_password(password):
        req.send_json({"ok": False, "error": "Invalid password", "code": "invalid_credentials"}, status=401)
        return
    token, csrf = auth.create_session(user="admin")
    payload = {"ok": True, "authenticated": True, "user": "admin", "csrf_token": csrf}
    import json

    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req.handler.send_response(200)
    req.handler.send_header("Content-Type", "application/json; charset=utf-8")
    req.handler.send_header("Set-Cookie", auth.build_set_cookie_header(token))
    req.handler.send_header("Content-Length", str(len(raw)))
    req.handler.end_headers()
    req.handler.wfile.write(raw)


@router.post("/api/auth/logout")
def post_auth_logout(req: Request) -> None:
    auth = _get_auth(req)
    import json

    raw = json.dumps({"ok": True, "authenticated": False}).encode("utf-8")
    req.handler.send_response(200)
    req.handler.send_header("Content-Type", "application/json; charset=utf-8")
    req.handler.send_header("Set-Cookie", auth.build_clear_cookie_header())
    req.handler.send_header("Content-Length", str(len(raw)))
    req.handler.end_headers()
    req.handler.wfile.write(raw)
