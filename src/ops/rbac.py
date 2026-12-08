"""Role-Based Access Control (RBAC) for Multi-User / Enterprise Prisma Deployments."""

from __future__ import annotations

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "owner": {
        "chat:read",
        "chat:send",
        "shell:execute",
        "config:read",
        "config:write",
        "backup:manage",
        "users:manage",
        "privacy:purge",
    },
    "admin": {
        "chat:read",
        "chat:send",
        "shell:execute",
        "config:read",
        "config:write",
        "backup:manage",
    },
    "member": {
        "chat:read",
        "chat:send",
        "config:read",
    },
    "viewer": {
        "chat:read",
    },
}


class RBACManager:
    """Evaluates fine-grained permissions per role."""

    def __init__(self, matrix: dict[str, set[str]] | None = None) -> None:
        self._matrix = {k: set(v) for k, v in (matrix or ROLE_PERMISSIONS).items()}

    def check_permission(self, role: str, permission: str) -> bool:
        perms = self._matrix.get((role or "").lower(), set())
        return permission in perms

    def list_roles(self) -> dict[str, list[str]]:
        return {role: sorted(perms) for role, perms in sorted(self._matrix.items())}
