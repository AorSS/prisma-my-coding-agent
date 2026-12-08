"""End-to-End Request Trace / Correlation ID propagation using Python contextvars."""

from __future__ import annotations

import secrets
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

REQUEST_ID_VAR: ContextVar[str] = ContextVar("prisma_request_id", default="")


def generate_request_id() -> str:
    return secrets.token_hex(6)


def get_request_id() -> str:
    return REQUEST_ID_VAR.get()


def set_request_id(request_id: str) -> None:
    REQUEST_ID_VAR.set((request_id or "").strip())


@contextmanager
def request_trace_scope(request_id: str | None = None) -> Iterator[str]:
    rid = (request_id or "").strip() or generate_request_id()
    token = REQUEST_ID_VAR.set(rid)
    try:
        yield rid
    finally:
        REQUEST_ID_VAR.reset(token)
