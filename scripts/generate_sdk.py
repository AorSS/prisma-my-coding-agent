"""Contract-First Multi-Platform SDK Generator (OpenAPI 3.1 -> TypeScript & Dart/Flutter)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.web.context import SERVER_VERSION
from src.web.openapi_spec import build_openapi_spec


def generate_all_sdks(root: Path = ROOT) -> dict[str, Path]:
    spec = build_openapi_spec(server_version=SERVER_VERSION)
    paths = sorted(spec.get("paths", {}).keys())

    # 1. Generate TypeScript contract
    ts_lines = [
        "/* AUTO-GENERATED FROM OpenAPI 3.1 SPEC — DO NOT EDIT MANUALLY */",
        f"export const PRISMA_CONTRACT_VERSION = '{SERVER_VERSION}';",
        "export const PRISMA_API_ENDPOINTS = [",
    ]
    for p in paths:
        ts_lines.append(f"  '{p}',")
    ts_lines.append("] as const;")
    ts_lines.append("export type PrismaApiEndpoint = (typeof PRISMA_API_ENDPOINTS)[number];")
    ts_out = root / "frontend" / "src" / "api" / "generated_contract.ts"
    ts_out.parent.mkdir(parents=True, exist_ok=True)
    ts_out.write_text("\n".join(ts_lines) + "\n", encoding="utf-8")

    # 2. Generate Dart/Flutter contract
    dart_lines = [
        "// AUTO-GENERATED FROM OpenAPI 3.1 SPEC — DO NOT EDIT MANUALLY",
        "class PrismaApiContract {",
        f"  static const String version = '{SERVER_VERSION}';",
        "  static const List<String> endpoints = [",
    ]
    for p in paths:
        dart_lines.append(f"    '{p}',")
    dart_lines.append("  ];")
    dart_lines.append("}")
    dart_out = root / "mobile_flutter" / "lib" / "services" / "generated_contract.dart"
    dart_out.parent.mkdir(parents=True, exist_ok=True)
    dart_out.write_text("\n".join(dart_lines) + "\n", encoding="utf-8")

    return {"typescript": ts_out, "dart": dart_out}


if __name__ == "__main__":
    outs = generate_all_sdks()
    for lang, fp in outs.items():
        print(f"[sdk-gen] Generated {lang} contract -> {fp.relative_to(ROOT)}")
