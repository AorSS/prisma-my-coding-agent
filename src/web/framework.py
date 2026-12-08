"""Lightweight decorator-based HTTP micro-framework for Prisma Web Control Center."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from src.logging_config import get_logger

logger = get_logger("web.framework")

RouteHandler = Callable[["Request"], Any]


@dataclass
class Request:
    """Normalized HTTP request passed to modular route handlers."""

    method: str
    path: str
    query: dict[str, list[str]]
    handler: Any
    ctx: Any
    params: dict[str, str] = field(default_factory=dict)
    static_dir: Path = field(default_factory=lambda: Path("."))
    server_version: str = "v200"
    project_root: Path = field(default_factory=lambda: Path("."))

    def json(self) -> dict[str, Any]:
        """Parse request body as JSON dict."""
        return self.handler._read_json()

    def send_json(self, payload: Any, status: int = 200) -> None:
        """Send JSON response with standard security and CORS headers."""
        self.handler._send_json(payload, status=status)


def ok_response(data: Any = None, **extra: Any) -> dict[str, Any]:
    """Build a standardized success response envelope."""
    payload: dict[str, Any] = {"ok": True}
    if data is not None:
        payload["data"] = data
    payload.update(extra)
    return payload


def error_response(message: str, *, code: str = "bad_request", request_id: str = "") -> dict[str, Any]:
    """Build a standardized error response envelope."""
    payload: dict[str, Any] = {"ok": False, "error": message, "code": code}
    if request_id:
        payload["request_id"] = request_id
    return payload


@dataclass
class _RouteEntry:
    method: str
    pattern_str: str
    regex: re.Pattern[str] | None
    fn: RouteHandler


class PrismaRouter:
    """Decorator-based HTTP router supporting exact and parameterized routes."""

    def __init__(self, prefix: str = "") -> None:
        self.prefix = prefix.rstrip("/")
        self._exact: dict[tuple[str, str], RouteHandler] = {}
        self._dynamic: list[_RouteEntry] = []

    def add_route(self, method: str, path: str, fn: RouteHandler) -> RouteHandler:
        full_path = f"{self.prefix}{path}" if self.prefix else path
        if len(full_path) > 1:
            full_path = full_path.rstrip("/")
        m = method.upper()
        if "{" in full_path and "}" in full_path:
            regex_src = "^" + re.sub(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", r"(?P<\1>[^/]+)", full_path) + "$"
            self._dynamic.append(_RouteEntry(m, full_path, re.compile(regex_src), fn))
        else:
            self._exact[(m, full_path)] = fn
        return fn

    def get(self, path: str) -> Callable[[RouteHandler], RouteHandler]:
        return lambda fn: self.add_route("GET", path, fn)

    def post(self, path: str) -> Callable[[RouteHandler], RouteHandler]:
        return lambda fn: self.add_route("POST", path, fn)

    def put(self, path: str) -> Callable[[RouteHandler], RouteHandler]:
        return lambda fn: self.add_route("PUT", path, fn)

    def patch(self, path: str) -> Callable[[RouteHandler], RouteHandler]:
        return lambda fn: self.add_route("PATCH", path, fn)

    def delete(self, path: str) -> Callable[[RouteHandler], RouteHandler]:
        return lambda fn: self.add_route("DELETE", path, fn)

    def include_router(self, other: "PrismaRouter") -> None:
        """Mount all routes from a child domain router."""
        self._exact.update(other._exact)
        self._dynamic.extend(other._dynamic)

    def match(self, method: str, path: str) -> tuple[RouteHandler, dict[str, str]] | None:
        m = method.upper()
        norm = path.rstrip("/") or "/"
        fn = self._exact.get((m, norm))
        if fn is not None:
            return fn, {}
        for entry in self._dynamic:
            if entry.method == m and entry.regex is not None:
                hit = entry.regex.match(norm)
                if hit:
                    return entry.fn, hit.groupdict()
        return None

    def dispatch(
        self,
        method: str,
        path: str,
        query: dict[str, list[str]],
        handler: Any,
        ctx: Any,
        *,
        static_dir: Path,
        server_version: str,
        project_root: Path,
    ) -> bool:
        """Dispatch request to matching route. Returns True if handled."""
        matched = self.match(method, path)
        if matched is None:
            return False
        fn, params = matched
        req = Request(
            method=method.upper(),
            path=path,
            query=query,
            handler=handler,
            ctx=ctx,
            params=params,
            static_dir=static_dir,
            server_version=server_version,
            project_root=project_root,
        )
        try:
            res = fn(req)
            if isinstance(res, dict):
                req.send_json(res, status=200)
        except ValueError as exc:
            req_id = getattr(handler, "_req_id", "")
            req.send_json(error_response(str(exc), code="validation_error", request_id=req_id), status=400)
        except Exception as exc:
            req_id = getattr(handler, "_req_id", "")
            logger.exception("Unhandled route error [%s] %s %s: %s", req_id, method, path, exc)
            req.send_json(error_response(str(exc), code="internal_error", request_id=req_id), status=500)
        return True
