"""Enterprise SRE & Operations HTTP routes: Liveness, Readiness, Backups, DLQ, Budget, PII Scrub & RBAC."""

from __future__ import annotations

from src.ops import (
    BackupManager,
    BudgetGuardrail,
    CircuitBreaker,
    DeadLetterQueue,
    RBACManager,
    scrub_pii_and_secrets,
)
from src.web.framework import PrismaRouter, Request

router = PrismaRouter()


def _ensure_ops(
    req: Request,
) -> tuple[BackupManager, DeadLetterQueue, BudgetGuardrail, RBACManager, CircuitBreaker]:
    ctx = req.ctx
    if not hasattr(ctx, "backup_manager"):
        ctx.backup_manager = BackupManager(req.project_root)
    if not hasattr(ctx, "dlq"):
        ctx.dlq = DeadLetterQueue()
    if not hasattr(ctx, "budget_guardrail"):
        ctx.budget_guardrail = BudgetGuardrail()
    if not hasattr(ctx, "rbac"):
        ctx.rbac = RBACManager()
    if not hasattr(ctx, "circuit_breaker"):
        ctx.circuit_breaker = CircuitBreaker(name="llm_primary")
    return ctx.backup_manager, ctx.dlq, ctx.budget_guardrail, ctx.rbac, ctx.circuit_breaker


@router.get("/healthz")
def liveness_probe(req: Request) -> dict:
    return {"ok": True, "status": "alive", "version": req.server_version}


@router.get("/readyz")
def readiness_probe(req: Request) -> dict:
    db_ok = getattr(req.ctx, "orchestrator", None) is not None
    return {"ok": db_ok, "status": "ready" if db_ok else "not_ready", "version": req.server_version}


@router.get("/api/ops/sre-status")
def get_sre_status(req: Request) -> dict:
    bm, dlq, budget, rbac, cb = _ensure_ops(req)
    scope = (req.query.get("scope") or [getattr(req.ctx.orchestrator, "active_profile", "prisma")])[0]
    return {
        "ok": True,
        "version": req.server_version,
        "circuit_breaker": {
            "name": cb.name,
            "state": cb.state,
            "allow_request": cb.allow_request(),
        },
        "budget": budget.check_budget(scope),
        "dlq_count": len(dlq.list_items()),
        "backup_count": len(bm.list_backups()),
        "rbac_roles": rbac.list_roles(),
    }


@router.post("/api/ops/pii-scrub")
def scrub_text_endpoint(req: Request) -> dict:
    body = req.json()
    raw_text = str(body.get("text", ""))
    cleaned, findings = scrub_pii_and_secrets(raw_text)
    return {"ok": True, "scrubbed_text": cleaned, "redacted_count": len(findings), "findings": findings}


@router.get("/api/ops/backups")
def list_backups(req: Request) -> dict:
    bm, _, _, _, _ = _ensure_ops(req)
    return {"ok": True, "backups": bm.list_backups()}


@router.post("/api/ops/backups")
def create_backup(req: Request) -> dict:
    bm, _, _, _, _ = _ensure_ops(req)
    body = req.json()
    return bm.create_backup(label=str(body.get("label", "manual")))


@router.post("/api/ops/backups/restore")
def restore_backup(req: Request) -> dict:
    bm, _, _, _, _ = _ensure_ops(req)
    body = req.json()
    return bm.restore_backup(str(body.get("filename", "")))


@router.get("/api/ops/dlq")
def list_dlq(req: Request) -> dict:
    _, dlq, _, _, _ = _ensure_ops(req)
    return {"ok": True, "items": dlq.list_items()}


@router.get("/api/ops/budget")
def get_budget_status(req: Request) -> dict:
    _, _, budget, _, _ = _ensure_ops(req)
    scope = (req.query.get("scope") or [getattr(req.ctx.orchestrator, "active_profile", "prisma")])[0]
    return {"ok": True, "budget": budget.check_budget(scope)}


@router.get("/api/ops/rbac/roles")
def get_rbac_roles(req: Request) -> dict:
    _, _, _, rbac, _ = _ensure_ops(req)
    return {"ok": True, "roles": rbac.list_roles()}


@router.get("/api/framework/status")
def get_framework_status(req: Request) -> dict:
    """Return live PrismaFramework Control Plane snapshot (services, lifecycle health, modules, events)."""
    fw = getattr(req.ctx, "framework", None)
    if fw is None:
        return {"ok": False, "error": "Framework not initialized"}
    return fw.snapshot()


@router.get("/api/ops/metrics")
def get_metrics_json(req: Request) -> dict:
    """Return JSON observability metrics snapshot."""
    from src.ops.metrics import GLOBAL_METRICS
    return {"ok": True, "version": req.server_version, "metrics": GLOBAL_METRICS.snapshot()}


@router.post("/api/security/vault/encrypt-config")
def vault_encrypt_config(req: Request) -> None:
    """Encrypt all plaintext provider API keys in config.yaml using SecretVault."""
    import yaml
    from src.config_loader import encrypt_config_secrets_dict
    if not req.ctx.config_path.exists():
        req.send_json({"ok": False, "code": "not_found", "error": "config.yaml not found"}, status=404)
        return
    data = yaml.safe_load(req.ctx.config_path.read_text(encoding="utf-8")) or {}
    if isinstance(data, dict):
        encrypt_config_secrets_dict(data, force=True)
        req.ctx.config_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    req.send_json({"ok": True, "encrypted": True, "message": "Encrypted plaintext provider API keys in config.yaml"})
