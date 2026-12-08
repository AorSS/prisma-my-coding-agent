"""Repository Mind-Map generator (Level 0 Directory Tree + Level 1 Code Skeleton).

Uses Python `ast` for `.py` files and a lightweight structural parser
(with optional `tree_sitter` hook) for JS/TS/Go/Rust/Java/C/C++ files.
"""

from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path
from typing import Iterable

DEFAULT_IGNORE_DIRS = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    "workspace_memory",
}

DEFAULT_EXTENSIONS = {
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".go",
    ".rs",
    ".java",
    ".cpp",
    ".h",
}


def _iter_project_files(
    root_dir: Path,
    ignore_dirs: set[str],
    supported_extensions: set[str],
) -> list[Path]:
    """Walk root_dir and return sorted relative paths matching extensions."""
    matched: list[Path] = []
    for current_root, dirs, files in os.walk(root_dir):
        dirs[:] = sorted(d for d in dirs if d not in ignore_dirs and not d.startswith("."))
        for fname in sorted(files):
            fpath = Path(current_root) / fname
            if fpath.suffix.lower() in supported_extensions:
                matched.append(fpath)
    return matched


def build_directory_tree(root_dir: Path, ignore_dirs: set[str]) -> str:
    """Level 0: Render a clean directory tree excluding ignore_dirs."""
    lines: list[str] = [f"{root_dir.name}/"]

    def _walk(directory: Path, prefix: str = "") -> None:
        try:
            entries = sorted(
                directory.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower()),
            )
        except PermissionError:
            return

        filtered = [
            e
            for e in entries
            if not (e.is_dir() and e.name in ignore_dirs) and e.name != ".DS_Store"
        ]
        for idx, entry in enumerate(filtered):
            is_last = idx == len(filtered) - 1
            connector = "└── " if is_last else "├── "
            suffix = "/" if entry.is_dir() else ""
            lines.append(f"{prefix}{connector}{entry.name}{suffix}")
            if entry.is_dir():
                extension = "    " if is_last else "│   "
                _walk(entry, prefix + extension)

    _walk(root_dir)
    return "\n".join(lines)


def _format_py_args(args: ast.arguments) -> str:
    parts: list[str] = []
    all_args = list(args.posonlyargs) + list(args.args)
    defaults = [None] * (len(all_args) - len(args.defaults)) + list(args.defaults)
    for arg, default in zip(all_args, defaults):
        text = arg.arg
        if arg.annotation is not None:
            text += f": {ast.unparse(arg.annotation)}"
        if default is not None:
            text += f" = {ast.unparse(default)}"
        parts.append(text)
    if args.vararg:
        var_text = f"*{args.vararg.arg}"
        if args.vararg.annotation:
            var_text += f": {ast.unparse(args.vararg.annotation)}"
        parts.append(var_text)
    for kwarg, kwdefault in zip(args.kwonlyargs, args.kw_defaults):
        text = kwarg.arg
        if kwarg.annotation is not None:
            text += f": {ast.unparse(kwarg.annotation)}"
        if kwdefault is not None:
            text += f" = {ast.unparse(kwdefault)}"
        parts.append(text)
    if args.kwarg:
        kw_text = f"**{args.kwarg.arg}"
        if args.kwarg.annotation:
            kw_text += f": {ast.unparse(args.kwarg.annotation)}"
        parts.append(kw_text)
    return ", ".join(parts)


def _format_py_func(node: ast.FunctionDef | ast.AsyncFunctionDef, is_method: bool = False) -> str:
    prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
    def_kw = "" if is_method else "def "
    sig = f"{prefix}{def_kw}{node.name}({_format_py_args(node.args)})"
    if node.returns is not None:
        sig += f" -> {ast.unparse(node.returns)}"
    start = node.lineno
    end = getattr(node, "end_lineno", start) or start
    doc = ast.get_docstring(node)
    doc_first = f" — {doc.splitlines()[0].strip()}" if doc and doc.splitlines() else ""
    return f"`{sig}` [L{start}-L{end}]{doc_first}"


def _extract_python_skeleton(source: str) -> list[str]:
    """Extract imports, classes, methods, and top-level functions using Python AST."""
    lines: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"- *(SyntaxError at line {exc.lineno}: {exc.msg})*"]

    imports: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            prefix = "." * node.level
            imports.append(f"{prefix}{mod}" if mod else prefix)

    if imports:
        unique_imports = list(dict.fromkeys(imports))
        formatted_imports = ", ".join(f"`{imp}`" for imp in unique_imports)
        lines.append(f"- Imports: {formatted_imports}")

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            start = node.lineno
            end = getattr(node, "end_lineno", start) or start
            bases = ", ".join(ast.unparse(b) for b in node.bases)
            base_str = f"({bases})" if bases else ""
            doc = ast.get_docstring(node)
            doc_first = f" — {doc.splitlines()[0].strip()}" if doc and doc.splitlines() else ""
            lines.append(f"- `class {node.name}{base_str}` [L{start}-L{end}]{doc_first}")
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    lines.append(f"  - {_format_py_func(item, is_method=True)}")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            lines.append(f"- {_format_py_func(node, is_method=False)}")

    return lines


def _extract_generic_skeleton(source: str, ext: str) -> list[str]:
    """Structural skeleton extractor for JS/TS/Go/Rust/Java/C/C++ without bodies."""
    raw_lines = source.splitlines()
    imports: list[str] = []
    symbols: list[str] = []

    import_patterns = [
        re.compile(r'^\s*import\s+.*?from\s+["\']([^"\']+)["\']'),
        re.compile(r'^\s*import\s+["\']([^"\']+)["\']'),
        re.compile(r'^\s*use\s+([a-zA-Z0-9_:]+)'),
        re.compile(r'^\s*#include\s+[<"]([^>"]+)[>"]'),
        re.compile(r'^\s*import\s+([a-zA-Z0-9_.*]+);'),
    ]

    symbol_patterns = [
        re.compile(r'^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?(class|interface|struct|enum|trait|type)\s+([A-Za-z0-9_]+)'),
        re.compile(r'^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z0-9_]+\s*\([^)]*\))'),
        re.compile(r'^\s*(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z0-9_]+\s*\([^)]*\)(?:\s*->\s*[^{]+)?)'),
        re.compile(r'^\s*func\s+(\([^)]+\)\s+)?([A-Za-z0-9_]+\s*\([^)]*\)(?:\s*[^{]+)?)'),
        re.compile(r'^\s*(?:public|private|protected)?\s*(?:static\s+)?[A-Za-z0-9_<>\[\]]+\s+([A-Za-z0-9_]+\s*\([^)]*\))\s*(?:\{|const)'),
    ]

    for idx, line in enumerate(raw_lines, start=1):
        for pat in import_patterns:
            m = pat.match(line)
            if m:
                imports.append(m.group(1).strip())
                break
        for pat in symbol_patterns:
            m = pat.match(line)
            if m:
                sig = " ".join(g.strip() for g in m.groups() if g).strip()
                symbols.append(f"- `{sig}` [L{idx}]")
                break

    out: list[str] = []
    if imports:
        unique_imports = list(dict.fromkeys(imports))
        out.append("- Imports: " + ", ".join(f"`{imp}`" for imp in unique_imports))
    out.extend(symbols)
    return out


def generate_repo_map(
    root_dir: str | Path,
    output_path: str | Path | None = None,
    ignore_dirs: Iterable[str] | None = None,
    supported_extensions: Iterable[str] | None = None,
) -> str:
    """Generate Level 0 directory tree + Level 1 Codebase Mind-Map Markdown."""
    root = Path(root_dir).resolve()
    ignore_set = set(ignore_dirs) if ignore_dirs is not None else set(DEFAULT_IGNORE_DIRS)
    ext_set = (
        {e.lower() for e in supported_extensions}
        if supported_extensions is not None
        else set(DEFAULT_EXTENSIONS)
    )

    tree_str = build_directory_tree(root, ignore_set)
    files = _iter_project_files(root, ignore_set, ext_set)

    sections: list[str] = [
        "# Repository Mind-Map (Auto-Generated)",
        "",
        "## Directory Tree (Level 0)",
        "```text",
        tree_str,
        "```",
        "",
        "## Codebase Skeleton (Level 1)",
    ]

    if not files:
        sections.append("\n*(No supported source files found)*")
    else:
        for fpath in files:
            rel_path = fpath.relative_to(root).as_posix()
            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                sections.append(f"\n### {rel_path}\n- *(Unable to read: {exc})*")
                continue

            total_lines = len(content.splitlines())
            sections.append(f"\n### {rel_path} ({total_lines} lines)")
            if fpath.suffix.lower() == ".py":
                skeleton_lines = _extract_python_skeleton(content)
            else:
                skeleton_lines = _extract_generic_skeleton(content, fpath.suffix.lower())

            if skeleton_lines:
                sections.extend(skeleton_lines)
            else:
                sections.append("- *(No top-level classes or functions detected)*")

    rendered = "\n".join(sections).strip() + "\n"

    if output_path is not None:
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(rendered, encoding="utf-8")

    return rendered


if __name__ == "__main__":
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    out = target / "workspace_memory" / "repo_map.md"
    result = generate_repo_map(target, output_path=out)
    print(f"Generated repo map at {out} ({len(result.splitlines())} lines)")
