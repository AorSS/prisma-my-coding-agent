"""Domain router registry for Prisma Web Control Center."""

from __future__ import annotations

from src.web.framework import PrismaRouter
from src.web.routes.auth import router as auth_router
from src.web.routes.ops import router as ops_router
from src.web.routes.platform import router as platform_router
from src.web.routes.system import router as system_router


def build_app_router() -> PrismaRouter:
    """Assemble and return the root application router."""
    root = PrismaRouter()
    root.include_router(system_router)
    root.include_router(auth_router)
    root.include_router(platform_router)
    root.include_router(ops_router)
    return root
