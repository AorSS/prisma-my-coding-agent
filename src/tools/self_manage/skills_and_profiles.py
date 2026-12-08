"""Self-Management, Cross-Session/Channel Recall & Auto Self-Improvement Toolset."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from src.mcp.mcp_client import MCPServerConfig
from src.translators import list_translators




class SkillsAndProfilesAdminMixin:
    def get_system_status(self) -> str:
        """Return a complete snapshot of active profile, models, translators, RAM, tokens, sessions, skills, MCP, and channels."""
        models = {
            r: self.orch.config.models.for_role(r).display_name
            for r in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor")
        }
        todo = self.orch.get_todo_data()
        tasks = todo.get("tasks", [])
        done_cnt = sum(1 for t in tasks if t.get("status") == "done")
        from src.tools.memory_tools import get_memory_tool_context
        _ctx_sid, _ctx_prof = get_memory_tool_context()
        eff_prof = _ctx_prof or self.orch.active_profile
        eff_sid = _ctx_sid or self.orch.get_active_session_id()
        skills = self.orch.get_profile_skill_manager(eff_prof).discover(include_disabled=True)

        snapshot = {
            "active_profile": eff_prof,
            "session_id": eff_sid,
            "models": models,
            "translators": [t["protocol"] for t in list_translators()],
            "token_usage": self.orch.get_token_usage(),
            "ram_stats": self.orch.get_ram_stats(),
            "todo_progress": f"{done_cnt}/{len(tasks)}",
            "skills_enabled": [s.name for s in skills if s.enabled],
            "profiles": [p["name"] for p in self.orch.list_profiles()],
            "mcp_servers": self.orch.mcp_manager.list_servers() if getattr(self.orch, "mcp_manager", None) else [],
            "channels": self.orch.bot_bridge.list_channels() if getattr(self.orch, "bot_bridge", None) else [],
            "auto_self_improve": self.orch.config.limits.auto_self_improve,
        }
        return json.dumps(snapshot, ensure_ascii=False, indent=2)

    def switch_model(self, role: str, provider_model: str) -> str:
        """Hot-swap an agent role or custom profile's provider and model."""
        return self.orch.set_role_model(role, provider_model)

    def manage_skill(
        self,
        action: str,
        name: str = "",
        description: str = "",
        instructions: str = "",
        source_profile: str = "",
        source: str = "",
        scope: str = "profile",
    ) -> str:
        """Create, enable, disable, use, or list transparent Markdown skills."""
        from src.tools.memory_tools import get_memory_tool_context
        _ctx_prof = get_memory_tool_context()[1]
        target_pid = (_ctx_prof or self.orch.active_profile or "prisma").strip().lower()
        act = action.strip().lower()
        if act == "list":
            return self.orch.skill_tools.list_skills()
        if act == "copy_from_profile":
            return self.orch.copy_skill_from_profile(source_profile, name, target_profile=target_pid)
        if act == "create":
            return self.orch.get_profile_skill_manager(target_pid).create_skill(name, description, instructions)
        if act == "enable":
            return self.orch.get_profile_skill_manager(target_pid).set_enabled(name, True)
        if act == "disable":
            return self.orch.get_profile_skill_manager(target_pid).set_enabled(name, False)
        if act == "use":
            return self.orch.use_skill(name)
        if act == "read":
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "", (name or "").strip().lower())
            target = self.orch.get_profile_skill_manager(target_pid).skills_dir / slug / "SKILL.md"
            if not target.exists():
                return f"ERROR: Skill '{name}' not found."
            return target.read_text(encoding="utf-8", errors="replace")
        if act == "update":
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "", (name or "").strip().lower())
            if not slug:
                return "ERROR: skill name is required."
            target = self.orch.get_profile_skill_manager(target_pid).skills_dir / slug / "SKILL.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            body = instructions.strip()
            if body.startswith("---"):
                target.write_text(body + "\n", encoding="utf-8")
            else:
                desc_line = description.strip() or f"Skill {slug}"
                target.write_text(f"---\nname: {slug}\ndescription: {desc_line}\nenabled: true\n---\n\n{body}\n", encoding="utf-8")
            return f"OK: Updated skill '{slug}' ({target})."
        if act == "delete":
            import shutil as _sh
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "", (name or "").strip().lower())
            target_dir = self.orch.get_profile_skill_manager(target_pid).skills_dir / slug
            if not target_dir.exists():
                return f"ERROR: Skill '{name}' not found."
            _sh.rmtree(target_dir)
            return f"OK: Deleted skill '{slug}'."
        if act in ("import", "import_skill"):
            src_val = (source or instructions or "").strip()
            if not src_val:
                return "ERROR: source (URL, GitHub link, local folder/SKILL.md path, or raw SKILL.md) is required."
            sm = (
                self.orch.skill_manager
                if (scope or "").strip().lower() in ("base", "global", "shared")
                else self.orch.get_profile_skill_manager(target_pid)
            )
            res = sm.import_external_skill(src_val, name=name, adapt_tools=True)
            if not res.get("ok"):
                return f"ERROR: {res.get('error', 'Import failed')}"
            adapted = ", ".join(res.get("adapted_tools") or []) or "none"
            extras = ", ".join(res.get("copied_extras") or []) or "none"
            return f"OK: Imported skill '{res['name']}' -> {res['path']} (adapted_tools={adapted}, copied_extras={extras})."
        return f"ERROR: Unknown skill action '{action}'. Use: list, read, create, update, delete, enable, disable, use, copy, import_skill."

    def manage_profile(self, action: str, role: str = "", content: str = "") -> str:
        from src.tools.self_manage.all_settings import _is_forbidden_reset
        if _is_forbidden_reset(action) or _is_forbidden_reset(role):
            return "BLOCKED: Factory reset / Restore defaults cannot be executed by AI."
        """List, read, create, update, delete, or switch isolated agent profiles (profiles/<role>.md)."""
        act = action.strip().lower()
        if act == "list":
            return json.dumps(
                {"active_profile": self.orch.active_profile, "profiles": [p["name"] for p in self.orch.list_profiles()]},
                ensure_ascii=False,
                indent=2,
            )
        safe_role = re.sub(r"[^a-zA-Z0-9_-]+", "", role.strip().lower())
        if not safe_role:
            return "ERROR: role name must not be empty."
        target = self.orch.profiles_dir / f"{safe_role}.md"

        if act == "read":
            if not target.exists():
                return f"ERROR: Profile '{safe_role}.md' not found."
            return target.read_text(encoding="utf-8")
        if act in ("create", "update"):
            if not content.strip():
                return "ERROR: content must not be empty when creating/updating a profile."
            if target.exists():
                backup = self.orch.profiles_dir / f"{safe_role}.md.bak"
                backup.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")
            target.write_text(content.strip() + "\n", encoding="utf-8")
            return f"OK: Saved profiles/{safe_role}.md (backup saved if existing)."
        if act == "delete":
            return self.orch.delete_profile(safe_role)
        if act == "switch":
            sess = self.orch.switch_profile(safe_role)
            return f"OK: Switched active profile to '{safe_role}' (session={sess['id']})."
        return f"ERROR: Unknown profile action '{action}'. Use: list, read, create, update, delete, switch."

    def record_lesson(
        self,
        lesson: str,
        category: str = "general",
        scope: str = "global",
    ) -> str:
        """Record a verified lesson, bug fix, or user preference into workspace_memory/lessons_learned.md (or per-profile memory)."""
        return self.orch.record_lesson(lesson=lesson, category=category, scope=scope)

    def auto_improve_profile(
        self,
        role: str,
        improvement_note: str,
        action: str = "add",
        old_rule: str = "",
    ) -> str:
        """Safely add, replace, or remove a verified behavioral rule in profiles/<role>.md (with .bak backup & deduplication)."""
        safe_role = re.sub(r"[^a-zA-Z0-9_-]+", "", role.strip().lower())
        if not safe_role:
            return "ERROR: role name must not be empty."
        act = (action or "add").strip().lower()
        note = (improvement_note or "").strip()
        if act != "remove" and not note:
            return "ERROR: improvement_note must not be empty."
        target = self.orch.profiles_dir / f"{safe_role}.md"
        if not target.exists():
            return f"ERROR: Profile '{safe_role}.md' not found."
        existing = target.read_text(encoding="utf-8")
        (self.orch.profiles_dir / f"{safe_role}.md.bak").write_text(existing, encoding="utf-8")

        header = "## Auto-Improved Rules"
        if header in existing:
            before, after = existing.split(header, 1)
            rules = [ln.strip()[2:].strip() for ln in after.splitlines() if ln.strip().startswith("- ")]
        else:
            before = existing
            rules = []

        if act == "remove":
            needle = (old_rule or note).strip().lower()
            rules = [r for r in rules if needle not in r.lower()]
        elif act == "replace" and old_rule.strip():
            needle = old_rule.strip().lower()
            replaced = False
            new_rules: list[str] = []
            for r in rules:
                if not replaced and needle in r.lower():
                    new_rules.append(note)
                    replaced = True
                elif r.lower() != note.lower():
                    new_rules.append(r)
            if not replaced:
                new_rules.append(note)
            rules = new_rules
        else:
            if not any(r.lower() == note.lower() for r in rules):
                rules.append(note)

        # Cap auto-improved rules at 20 concise entries so profile prompts stay lean
        rules = rules[-20:]
        if rules:
            section = header + "\n" + "\n".join(f"- {r}" for r in rules) + "\n"
            updated = before.rstrip() + "\n\n" + section
        else:
            updated = before.rstrip() + "\n"
        target.write_text(updated, encoding="utf-8")
        return f"OK: Updated Auto-Improved Rules ({act}) in profiles/{safe_role}.md (backup saved to {safe_role}.md.bak)."

