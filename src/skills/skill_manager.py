"""Transparent Skill Manager with Progressive Disclosure (skills/<name>/SKILL.md)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ALL_ROLES = ["orchestrator", "architect", "coder", "qa_reviewer"]


@dataclass
class SkillMeta:
    name: str
    description: str
    path: Path
    enabled: bool = True
    allowed_roles: list[str] = field(default_factory=lambda: list(ALL_ROLES))
    tags: list[str] = field(default_factory=list)
    owner: str = "base"


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter delimited by --- at the top of SKILL.md."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", raw_text, flags=re.DOTALL)
    if not match:
        return {}, raw_text
    meta_raw, body = match.group(1), match.group(2)
    try:
        parsed = yaml.safe_load(meta_raw)
        return (parsed if isinstance(parsed, dict) else {}), body
    except yaml.YAMLError:
        return {}, raw_text


def _render_skill_file(meta: dict[str, Any], body: str) -> str:
    yaml_str = yaml.safe_dump(meta, sort_keys=False, allow_unicode=True).strip()
    return f"---\n{yaml_str}\n---\n\n{body.strip()}\n"


_CLAUDE_TOOL_MAP: list[tuple[str, str]] = [
    (r"`Read`|\bRead\b(?=\s*tool|\s*\()", "`read_file_range`"),
    (r"`Edit`|`MultiEdit`|\bEdit\b(?=\s*tool|\s*\()", "`patch_file`"),
    (r"`Write`|\bWrite\b(?=\s*tool|\s*\()", "`create_file`"),
    (r"`Bash`|\bBash\b(?=\s*tool|\s*\()", "`run_shell`"),
    (r"`Grep`|\bGrep\b(?=\s*tool|\s*\()", "`search_code`"),
    (r"`Glob`|\bGlob\b(?=\s*tool|\s*\()", "`find_files`"),
    (r"`WebFetch`|\bWebFetch\b(?=\s*tool|\s*\()", "`web_fetch`"),
    (r"`WebSearch`|\bWebSearch\b(?=\s*tool|\s*\()", "`web_search`"),
    (r"\bexecute_bash\b", "run_shell"),
    (r"\bview_file\b", "read_file_range"),
    (r"\bwrite_to_file\b", "create_file"),
    (r"\blookup_skills\b", "load_skill"),
]


def adapt_external_skill_markdown(raw_text: str, fallback_name: str = "imported_skill") -> tuple[str, dict[str, Any], str, list[str]]:
    """Parse external SKILL.md (Claude Code / OpenCode / Hermes) and adapt tool references for Prisma."""
    meta, body = _parse_frontmatter(raw_text or "")
    raw_name = str(meta.get("name") or fallback_name or "imported_skill").strip()
    slug = re.sub(r"[^a-z0-9_-]+", "_", raw_name.lower()).strip("_") or "imported_skill"
    desc = str(meta.get("description") or f"Imported external skill: {slug}").strip()[:240]

    adapted_body = (body or raw_text or "").strip()
    replacements: list[str] = []
    for pat, repl in _CLAUDE_TOOL_MAP:
        new_body, n = re.subn(pat, repl, adapted_body)
        if n > 0:
            adapted_body = new_body
            replacements.append(repl.strip("`"))

    if replacements:
        uniq = ", ".join(dict.fromkeys(replacements))
        note = f"> [Prisma Auto-Adapted] แปลงชื่อเครื่องมือจาก Claude Code/OpenCode ให้ตรงกับ Prisma แล้ว ({uniq})\n\n"
        if not adapted_body.startswith("> [Prisma Auto-Adapted]"):
            adapted_body = note + adapted_body

    new_meta: dict[str, Any] = {
        "name": slug,
        "description": desc,
        "enabled": True,
    }
    tags = meta.get("tags")
    tag_list = [str(t).strip() for t in tags] if isinstance(tags, list) else []
    for t in ("imported", "claude_code_adapted"):
        if t not in tag_list:
            tag_list.append(t)
    new_meta["tags"] = tag_list
    if isinstance(meta.get("allowed_roles"), list) and meta["allowed_roles"]:
        new_meta["allowed_roles"] = meta["allowed_roles"]
    return slug, new_meta, adapted_body, list(dict.fromkeys(replacements))

class SkillManager:
    """Discovers, filters, loads, toggles, and creates transparent Markdown skills."""

    def __init__(
        self,
        skills_dir: str | Path,
        owner_role: str | None = None,
        fallback_dirs: list[str | Path] | None = None,
        prefs_path: str | Path | None = None,
    ) -> None:
        self.skills_dir = Path(skills_dir).resolve()
        self.skills_dir.mkdir(parents=True, exist_ok=True)
        self.owner_role = owner_role.strip().lower() if owner_role else None
        self.fallback_dirs = [Path(d).resolve() for d in (fallback_dirs or []) if Path(d).resolve() != self.skills_dir]
        self.prefs_path = Path(prefs_path).resolve() if prefs_path else None

    def get_disabled_base_skills(self) -> list[str]:
        if not self.prefs_path or not self.prefs_path.exists():
            return []
        try:
            data = json.loads(self.prefs_path.read_text(encoding="utf-8"))
            return [str(x).strip().lower() for x in (data.get("disabled_base_skills") or []) if str(x).strip()]
        except Exception:
            return []

    def set_disabled_base_skills(self, disabled_list: list[str]) -> None:
        if not self.prefs_path:
            return
        self.prefs_path.parent.mkdir(parents=True, exist_ok=True)
        clean = sorted({str(x).strip().lower() for x in (disabled_list or []) if str(x).strip()})
        self.prefs_path.write_text(json.dumps({"disabled_base_skills": clean}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _role_allowed(self, role: str | None, allowed_roles: list[str]) -> bool:
        if role is None:
            return True
        rl = role.strip().lower()
        if "*" in allowed_roles or rl in allowed_roles:
            return True
        # If this SkillManager belongs exclusively to owner_role, its own skills are always allowed for owner_role
        if self.owner_role and rl == self.owner_role:
            return True
        return False

    def discover(self, role: str | None = None, include_disabled: bool = False) -> list[SkillMeta]:
        """Scan primary skills_dir (plus optional fallback_dirs) and return deduplicated metadata list."""
        results: list[SkillMeta] = []
        seen: set[str] = set()
        disabled_base = set(self.get_disabled_base_skills())
        scan_entries: list[tuple[Path, str]] = [(self.skills_dir, self.owner_role or "base")]
        for fb in self.fallback_dirs:
            scan_entries.append((fb, "base"))

        for sdir, dir_owner in scan_entries:
            if not sdir.exists():
                continue
            for entry in sorted(sdir.iterdir()):
                if not entry.is_dir():
                    continue
                skill_file = entry / "SKILL.md"
                if not skill_file.exists():
                    continue
                raw = skill_file.read_text(encoding="utf-8", errors="replace")
                meta_dict, _ = _parse_frontmatter(raw)
                name = str(meta_dict.get("name") or entry.name).strip()
                key = name.lower()
                if key in seen:
                    continue
                seen.add(key)
                description = str(meta_dict.get("description") or "(No description)").strip()
                enabled = bool(meta_dict.get("enabled", True))
                if dir_owner == "base" and self.prefs_path is not None and key in disabled_base:
                    enabled = False
                default_roles = [self.owner_role] if self.owner_role else list(ALL_ROLES)
                allowed_roles = [
                    str(r).strip().lower()
                    for r in (meta_dict.get("allowed_roles") or default_roles)
                ]
                tags = [str(t).strip() for t in (meta_dict.get("tags") or [])]

                if not include_disabled and not enabled:
                    continue
                if not self._role_allowed(role, allowed_roles):
                    continue

                results.append(
                    SkillMeta(
                        name=name,
                        description=description,
                        path=skill_file,
                        enabled=enabled,
                        allowed_roles=allowed_roles,
                        tags=tags,
                        owner=dir_owner,
                    )
                )
        return results

    def build_index_prompt(self, role: str) -> str:
        """Progressive Disclosure: return compact skill index (names + descriptions only)."""
        skills = self.discover(role=role, include_disabled=False)
        if not skills:
            return ""
        lines = [
            "# Available Skills (Use `load_skill(name)` to read full instructions when needed)",
        ]
        for sk in skills:
            tags_str = f" [{', '.join(sk.tags)}]" if sk.tags else ""
            lines.append(f"- **{sk.name}**{tags_str}: {sk.description}")
        return "\n".join(lines)

    def load_skill(self, skill_name: str, role: str | None = None) -> str:
        """Load the full SKILL.md body for a specific enabled skill."""
        target_name = skill_name.strip().lower()
        all_skills = self.discover(role=None, include_disabled=True)
        matched = next(
            (s for s in all_skills if s.name.lower() == target_name or s.path.parent.name.lower() == target_name),
            None,
        )
        if matched is None:
            available = [s.name for s in all_skills]
            return f"ERROR: Skill '{skill_name}' not found. Available skills: {available}"
        if not matched.enabled:
            return f"ERROR: Skill '{matched.name}' is currently disabled. Enable it with `/skill enable {matched.name}`."
        if not self._role_allowed(role, matched.allowed_roles):
            return (
                f"PERMISSION_DENIED: Role '{role}' is not allowed to load skill '{matched.name}' "
                f"(allowed: {matched.allowed_roles})."
            )
        raw = matched.path.read_text(encoding="utf-8", errors="replace")
        _, body = _parse_frontmatter(raw)
        return f"# Skill: {matched.name}\n\n{body.strip()}"

    def set_enabled(self, skill_name: str, enabled: bool) -> str:
        """Toggle a skill's enabled flag directly in its SKILL.md frontmatter."""
        target_name = skill_name.strip().lower()
        all_skills = self.discover(role=None, include_disabled=True)
        matched = next(
            (s for s in all_skills if s.name.lower() == target_name or s.path.parent.name.lower() == target_name),
            None,
        )
        if matched is None:
            return f"ERROR: Skill '{skill_name}' not found."

        if matched.owner == "base" and self.prefs_path is not None and matched.path.parent.parent.resolve() != self.skills_dir:
            cur_dis = set(self.get_disabled_base_skills())
            if enabled:
                cur_dis.discard(matched.name.lower())
            else:
                cur_dis.add(matched.name.lower())
            self.set_disabled_base_skills(list(cur_dis))
            state = "enabled" if enabled else "disabled"
            return f"OK: Base skill '{matched.name}' is now {state} for @{self.owner_role or 'profile'}."
        raw = matched.path.read_text(encoding="utf-8", errors="replace")
        meta_dict, body = _parse_frontmatter(raw)
        meta_dict["name"] = meta_dict.get("name", matched.name)
        meta_dict["description"] = meta_dict.get("description", matched.description)
        meta_dict["enabled"] = bool(enabled)
        matched.path.write_text(_render_skill_file(meta_dict, body), encoding="utf-8")
        state = "enabled" if enabled else "disabled"
        return f"OK: Skill '{matched.name}' is now {state}."

    def create_skill(
        self,
        name: str,
        description: str,
        instructions: str = "",
        allowed_roles: list[str] | None = None,
        tags: list[str] | None = None,
    ) -> str:
        """Create a new transparent skills/<slug>/SKILL.md file."""
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name.strip().lower()).strip("_")
        if not slug:
            return "ERROR: Skill name must contain alphanumeric characters."
        skill_dir = self.skills_dir / slug
        skill_file = skill_dir / "SKILL.md"
        if skill_file.exists():
            return f"ERROR: Skill '{slug}' already exists at {skill_file.name}."

        skill_dir.mkdir(parents=True, exist_ok=True)
        meta = {
            "name": slug,
            "description": description.strip() or "Custom workflow skill.",
            "enabled": True,
            "allowed_roles": list(allowed_roles or ([self.owner_role] if self.owner_role else ALL_ROLES)),
            "tags": list(tags or ["custom"]),
        }
        body = instructions.strip() or (
            f"# {slug}\n\n"
            "## ขั้นตอนการทำงาน\n"
            "1. ระบุขั้นตอนหรือกฎเกณฑ์ที่ต้องการให้ Agent ปฏิบัติตามที่นี่\n"
            "2. ระบุเกณฑ์ตรวจสอบผลลัพธ์ก่อนจบงาน\n"
        )
        skill_file.write_text(_render_skill_file(meta, body), encoding="utf-8")
        return f"OK: Created skill '{slug}' at skills/{slug}/SKILL.md."

    def import_external_skill(
        self,
        source: str,
        name: str = "",
        adapt_tools: bool = True,
    ) -> dict[str, Any]:
        """Import a SKILL.md (and optional scripts/ folder) from a URL/GitHub link, local path, or raw Markdown."""
        import shutil
        import urllib.request

        src = (source or "").strip()
        if not src:
            return {"ok": False, "error": "กรุณาระบุ URL, Path ในเครื่อง หรือเนื้อหา SKILL.md"}

        raw_text = ""
        inferred_name = (name or "").strip()
        copied_extras: list[str] = []

        # Case 1: HTTP/HTTPS URL (including GitHub blob/tree URLs)
        if src.startswith(("http://", "https://")):
            fetch_url = src
            m_gh_blob = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$", src)
            m_gh_tree = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/tree/([^/]+)/(.+?)/?$", src)
            if m_gh_blob:
                u, r, br, fpath = m_gh_blob.groups()
                fetch_url = f"https://raw.githubusercontent.com/{u}/{r}/{br}/{fpath}"
                if not inferred_name:
                    parts = [p for p in fpath.split("/") if p and p.upper() != "SKILL.MD"]
                    inferred_name = parts[-1] if parts else r
            elif m_gh_tree:
                u, r, br, fpath = m_gh_tree.groups()
                fetch_url = f"https://raw.githubusercontent.com/{u}/{r}/{br}/{fpath}/SKILL.md"
                if not inferred_name:
                    inferred_name = fpath.rstrip("/").split("/")[-1]
            elif not inferred_name:
                parts = [p for p in src.split("?")[0].rstrip("/").split("/") if p and p.upper() != "SKILL.MD"]
                inferred_name = parts[-1] if parts else "imported_skill"
            try:
                req = urllib.request.Request(fetch_url, headers={"User-Agent": "Prisma-Skill-Importer/1.0"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw_text = resp.read().decode("utf-8", errors="replace")
            except Exception as exc:
                return {"ok": False, "error": f"ดาวน์โหลดสกิลจาก URL ไม่สำเร็จ: {exc}"}
        else:
            # Case 2: Local file or directory path
            cand = Path(src).expanduser()
            if "\n" not in src and len(src) < 300 and cand.exists():
                if cand.is_dir():
                    sk_file = cand / "SKILL.md"
                    if not sk_file.exists():
                        return {"ok": False, "error": f"ไม่พบไฟล์ SKILL.md ในโฟลเดอร์ {cand}"}
                    raw_text = sk_file.read_text(encoding="utf-8", errors="replace")
                    if not inferred_name:
                        inferred_name = cand.name
                    slug, new_meta, adapted_body, adapted_tools = adapt_external_skill_markdown(raw_text, inferred_name)
                    if not adapt_tools:
                        _, body_orig = _parse_frontmatter(raw_text)
                        adapted_body = body_orig.strip()
                    dest_dir = self.skills_dir / slug
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    (dest_dir / "SKILL.md").write_text(_render_skill_file(new_meta, adapted_body), encoding="utf-8")
                    for sub_name in ("scripts", "references", "assets"):
                        sub_src = cand / sub_name
                        if sub_src.is_dir():
                            sub_dst = dest_dir / sub_name
                            if sub_dst.exists():
                                shutil.rmtree(sub_dst)
                            shutil.copytree(sub_src, sub_dst)
                            copied_extras.append(sub_name)
                    return {
                        "ok": True,
                        "name": slug,
                        "path": str(dest_dir / "SKILL.md"),
                        "adapted_tools": adapted_tools if adapt_tools else [],
                        "copied_extras": copied_extras,
                    }
                else:
                    raw_text = cand.read_text(encoding="utf-8", errors="replace")
                    if not inferred_name:
                        inferred_name = cand.parent.name if cand.name.upper() == "SKILL.MD" else cand.stem
            else:
                # Case 3: Raw SKILL.md markdown text pasted directly
                raw_text = src
                if not inferred_name:
                    inferred_name = "imported_skill"

        slug, new_meta, adapted_body, adapted_tools = adapt_external_skill_markdown(raw_text, inferred_name)
        if not adapt_tools:
            _, body_orig = _parse_frontmatter(raw_text)
            adapted_body = body_orig.strip()
        dest_dir = self.skills_dir / slug
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_file = dest_dir / "SKILL.md"
        dest_file.write_text(_render_skill_file(new_meta, adapted_body), encoding="utf-8")
        return {
            "ok": True,
            "name": slug,
            "path": str(dest_file),
            "adapted_tools": adapted_tools if adapt_tools else [],
            "copied_extras": copied_extras,
        }
