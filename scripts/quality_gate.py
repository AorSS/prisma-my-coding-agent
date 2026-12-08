#!/usr/bin/env python3
"""Prisma Unified 7-Stage CI Quality Gate (v227).

Runs:
  1. AST undefined-name scan across all modular Python route/engine packages
  2. 10-locale i18n key parity verification
  3. Python bytecode compilation check (`compileall`)
  4. Frontend runtime JS syntax verification (`build_frontend.py --skip-spa`)
  5. Static analysis (`ruff` / `mypy` when installed in environment)
  6. Silent-except (`except ...: pass`) regression ceiling check
  7. Full unit + live HTTP contract + concurrency + ASGI parity test suite (`run.py --test`)
"""

from __future__ import annotations

import ast
import builtins
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILTIN_NAMES = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__package__", "__spec__"}
MAX_SILENT_PASS_EXCEPTS = 135


def _collect_defined(node: ast.AST) -> set[str]:
    defined: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(n.name)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for a in n.args.posonlyargs + n.args.args + n.args.kwonlyargs:
                    defined.add(a.arg)
                if n.args.vararg:
                    defined.add(n.args.vararg.arg)
                if n.args.kwarg:
                    defined.add(n.args.kwarg.arg)
        elif isinstance(n, ast.Import):
            for alias in n.names:
                defined.add((alias.asname or alias.name.split(".")[0]))
        elif isinstance(n, ast.ImportFrom):
            for alias in n.names:
                if alias.name != "*":
                    defined.add(alias.asname or alias.name)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            defined.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            defined.add(n.name)
        elif isinstance(n, ast.arg):
            defined.add(n.arg)
    return defined


def check_ast_undefined_names() -> None:
    targets = list((ROOT / "src/web/routes").glob("*.py"))
    targets += list((ROOT / "src/framework").glob("*.py"))
    targets += list((ROOT / "src/ops").glob("*.py"))
    targets += list((ROOT / "src/security").glob("*.py"))
    targets += list((ROOT / "src/tools/self_manage").glob("*.py"))
    for path in sorted(targets):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        defined = _collect_defined(tree) | BUILTIN_NAMES
        if any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree)):
            continue
        missing = sorted(
            {
                n.id
                for n in ast.walk(tree)
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in defined
            }
        )
        if missing:
            raise AssertionError(f"Undefined names in {path.relative_to(ROOT)}: {missing}")
    print(f"[gate] 1/7 AST undefined-name scan OK ({len(targets)} modular files)")


def check_i18n_parity() -> None:
    locales_dir = ROOT / "src/web/static/i18n"
    locale_files = sorted(p for p in locales_dir.glob("*.json") if not p.name.startswith("phrases-"))
    assert len(locale_files) >= 10, f"Expected >= 10 locales, got {len(locale_files)}"
    base = json.loads((locales_dir / "th.json").read_text(encoding="utf-8"))
    base_keys = set(base.keys())
    for lf in locale_files:
        data = json.loads(lf.read_text(encoding="utf-8"))
        diff = base_keys ^ set(data.keys())
        if diff:
            raise AssertionError(f"i18n key mismatch in {lf.name}: {sorted(diff)[:10]}")
    print(f"[gate] 2/7 i18n parity OK ({len(locale_files)} locales x {len(base_keys)} keys)")


def check_compileall() -> None:
    subprocess.run([sys.executable, "-m", "compileall", "-q", "src", "tests", "run.py"], cwd=str(ROOT), check=True)
    print("[gate] 3/7 Python compileall OK")


def check_frontend_js() -> None:
    subprocess.run([sys.executable, "scripts/build_frontend.py", "--skip-spa"], cwd=str(ROOT), check=True)
    print("[gate] 4/7 Frontend JS syntax verification OK")


def check_optional_static_analyzers() -> None:
    ran: list[str] = []
    if shutil.which("ruff"):
        subprocess.run(["ruff", "check", "src/ops", "src/security", "src/framework", "src/web/schemas.py"], cwd=str(ROOT), check=True)
        ran.append("ruff")
    if shutil.which("mypy"):
        subprocess.run(["mypy", "src/ops/trace_context.py", "src/security/secret_vault.py", "src/web/schemas.py"], cwd=str(ROOT), check=True)
        ran.append("mypy")
    label = ", ".join(ran) if ran else "skipped (ruff/mypy not installed in offline sandbox)"
    print(f"[gate] 5/7 Static analyzers: {label}")


def check_silent_except_ceiling() -> None:
    pat = re.compile(r"except [^:]+:\s*\n\s*pass\b")
    total = 0
    for p in (ROOT / "src").rglob("*.py"):
        total += len(pat.findall(p.read_text(encoding="utf-8", errors="ignore")))
    if total > MAX_SILENT_PASS_EXCEPTS:
        raise AssertionError(f"Silent except:pass count regressed to {total} (ceiling={MAX_SILENT_PASS_EXCEPTS})")
    print(f"[gate] 6/7 Silent-except hygiene OK ({total} <= ceiling {MAX_SILENT_PASS_EXCEPTS})")


def run_test_suite() -> None:
    subprocess.run([sys.executable, "run.py", "--test"], cwd=str(ROOT), check=True)
    print("[gate] 7/7 Full unit, HTTP contract, concurrency & ASGI parity test suite OK")


def main() -> int:
    check_ast_undefined_names()
    check_i18n_parity()
    check_compileall()
    check_frontend_js()
    check_optional_static_analyzers()
    check_silent_except_ceiling()
    run_test_suite()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
