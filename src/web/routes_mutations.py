"""Thin dispatcher re-exporting modular PUT/PATCH/DELETE handlers."""

from src.web.routes.mutations_delete import handle_delete
from src.web.routes.mutations_patch import handle_patch
from src.web.routes.mutations_put import handle_put

__all__ = ["handle_put", "handle_patch", "handle_delete"]
