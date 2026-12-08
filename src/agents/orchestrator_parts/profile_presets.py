"""Modular mixin part 02 for Orchestrator."""

from __future__ import annotations

import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from src.agents.agent_bus import AgentBus
from src.scheduler.cron_manager import CronManager
from src.agents.base_agent import BaseAgent
from src.agents.execution_controller import ExecutionController
from src.channels.bot_bridge import BotBridgeManager
from src.channels.tunnel_manager import TunnelProxyManager
from src.autostart_manager import AutostartManager
from src.config_loader import AppConfig, RoleModelConfig, deep_merge_dicts, load_config, load_config_from_dict, load_yaml_dict
from src.llm_client import LLMClient
from src.mcp.mcp_client import MCPManager
from src.memory.memory_manager import MemoryManager
from src.memory.resource_guard import ResourceGuard
from src.memory.session_manager import SessionManager
from src.memory.room_manager import RoomManager
from src.memory.knowledge_graph import KnowledgeGraphManager
from src.memory.structured_logs import StructuredLogManager, digest_error_output
from src.memory.virtual_ram import VirtualRAMManager
from src.skills.skill_manager import SkillManager
from src.tools.delegate_tool import DelegateTool
from src.tools.fs_tools import FileSystemTools
from src.tools.memory_tools import MemoryTools
from src.tools.registry import ToolRegistry, build_default_registry
from src.tools.stage_tools import default_stage_state, register_stage_tools
from src.tools.search_tools import SearchTools
from src.tools.self_manage_tools import SelfManageTools
from src.tools.shell_tools import ShellTools
from src.tools.skill_tools import SkillTools
from src.tools.checkpoint_tools import CheckpointManager
from src.tools.todo_tools import TodoEngine
from src.tools.web_tools import WebTools
ROLE_DISPLAY_NAME = {
    "architect": "Architect",
    "coder": "Coder",
    "qa_reviewer": "QA",
    "orchestrator": "Orchestrator",
}

from src.agents.orchestrator_parts.models import parse_qa_verdict


class OrchestratorMixin02:
    def save_profile_model_preset(self, profile_id: str, preset: dict[str, Any], activate: bool = True, require_label: bool = False) -> dict[str, Any]:
        """Remember per-model config (provider, protocol, base_url, api_key, model, token limits) inside agents/<pid>/config.yaml."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        eff = self.get_profile_config(pid)
        cur_rm = eff.models.for_role(pid)
        prov = str(preset.get("provider") or cur_rm.provider).strip()
        model = str(preset.get("model") or cur_rm.model).strip()
        if not prov or not model:
            raise ValueError("กรุณาระบุ provider และ model")
        pcfg = eff.get_provider(prov)
        import secrets
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved: list[dict[str, Any]] = list(prof_raw.get("saved_models") or [])

        req_id = str(preset.get("id") or "").strip()
        existing = next((x for x in saved if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") == req_id), None) if req_id else None
        if req_id and existing is not None:
            mid = req_id
        else:
            base_mid = f"{prov}:{model}"
            existing_ids = {str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") for x in saved}
            mid = base_mid if base_mid not in existing_ids else f"{base_mid}#{secrets.token_hex(3)}"

        # Enforce unique display label across saved_models (except self when editing)
        other_labels = {
            str(x.get("label") or x.get("model") or x.get("id") or "").strip().lower()
            for x in saved
            if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") != mid
        }
        req_label = str(preset.get("label") or "").strip()
        if require_label and not req_label:
            raise ValueError("กรุณาตั้งชื่อโมเดลในคลังก่อนบันทึก")
        if req_label:
            if req_label.lower() in other_labels:
                raise ValueError(f"ชื่อโมเดล '{req_label}' ซ้ำกับรายการที่มีอยู่แล้วในคลัง กรุณาตั้งชื่อใหม่")
            eff_label = req_label
        else:
            eff_label = model
            if eff_label.lower() in other_labels:
                seq = 1
                while f"{model} (Copy {seq:02d})".lower() in other_labels:
                    seq += 1
                eff_label = f"{model} (Copy {seq:02d})"

        _valid_caps = {"chat", "voice_live", "asr", "summary", "image", "video"}
        raw_caps = preset.get("capabilities") if preset.get("capabilities") is not None else (existing or {}).get("capabilities")
        if isinstance(raw_caps, list):
            caps = [str(c).strip().lower() for c in raw_caps if str(c).strip().lower() in _valid_caps]
        else:
            caps = ["chat"]
        raw_kids = preset.get("key_ids") if preset.get("key_ids") is not None else (existing or {}).get("key_ids")
        kids = [str(k).strip() for k in raw_kids if str(k).strip()] if isinstance(raw_kids, list) else []

        new_entry = {
            "id": mid,
            "label": eff_label,
            "provider": prov,
            "protocol_type": str(preset.get("protocol_type") or (existing or {}).get("protocol_type") or pcfg.type).strip(),
            "base_url": str(preset.get("base_url") if preset.get("base_url") is not None else ((existing or {}).get("base_url") or pcfg.base_url)).strip(),
            "api_key": str(preset.get("api_key") or (existing or {}).get("api_key") or "").strip(),
            "model": model,
            "capabilities": list(dict.fromkeys(caps)),
            "key_ids": list(dict.fromkeys(kids)),
            "max_request_tokens": int(preset.get("max_request_tokens") or (existing or {}).get("max_request_tokens") or eff.limits.max_request_tokens),
            "max_context_tokens": int(preset.get("max_context_tokens") or (existing or {}).get("max_context_tokens") or eff.limits.max_context_tokens),
            "compact_threshold_pct": int(preset.get("compact_threshold_pct") or (existing or {}).get("compact_threshold_pct") or int(round(eff.limits.compact_threshold_ratio * 100))),
            "keep_recent_turns": int(preset.get("keep_recent_turns") or (existing or {}).get("keep_recent_turns") or eff.limits.keep_recent_turns),
        }
        saved = [x for x in saved if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") != mid]
        saved.append(new_entry)

        override_patch: dict[str, Any] = {"saved_models": saved}
        if activate:
            override_patch["default_provider"] = prov
            p_ent: dict[str, Any] = {"type": new_entry["protocol_type"], "base_url": new_entry["base_url"]}
            if new_entry["api_key"]:
                p_ent["api_key"] = new_entry["api_key"]
            override_patch["providers"] = {prov: p_ent}
            override_patch["models"] = {"orchestrator": {"provider": prov, "model": model}}
            override_patch["limits"] = {
                "max_request_tokens": new_entry["max_request_tokens"],
                "max_context_tokens": new_entry["max_context_tokens"],
                "compact_threshold_ratio": round(max(30, min(95, new_entry["compact_threshold_pct"])) / 100.0, 2),
                "keep_recent_turns": new_entry["keep_recent_turns"],
            }
        self.save_profile_config_override(pid, override_patch, merge=True)
        return new_entry

    def activate_profile_model_preset(self, profile_id: str, preset_id: str) -> dict[str, Any]:
        """Switch profile_id immediately to a saved per-model config (provider + URL + key + model + token limits)."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved = list(prof_raw.get("saved_models") or [])
        found = next((x for x in saved if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") == preset_id), None)
        if found is None:
            # Allow activating provider:model directly even if not previously saved
            if ":" in preset_id:
                pv, md = preset_id.split(":", 1)
                return self.save_profile_model_preset(pid, {"provider": pv, "model": md}, activate=True)
            raise KeyError(f"ไม่พบโมเดลที่บันทึกไว้ '{preset_id}' ในโปรไฟล์ @{pid}")
        return self.save_profile_model_preset(pid, found, activate=True)


    def update_profile_model_capabilities(
        self,
        profile_id: str,
        preset_id: str,
        capabilities: list[str],
        key_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Update capability tags (chat, voice_live, asr, image, video, summary) for a saved model without changing active chat model."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        _valid_caps = {"chat", "voice_live", "asr", "summary", "image", "video"}
        clean_caps = [str(c).strip().lower() for c in (capabilities or []) if str(c).strip().lower() in _valid_caps]
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved: list[dict[str, Any]] = list(prof_raw.get("saved_models") or [])
        found = next((x for x in saved if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") == preset_id), None)
        if found is None:
            # Materialize from active/listed saved models if not yet written to profile yaml
            listed = self.list_profile_saved_models(pid) if hasattr(self, "list_profile_saved_models") else []
            cand = next((x for x in listed if str(x.get("id") or "") == preset_id), None)
            if cand is None and ":" in preset_id:
                pv, md = preset_id.split(":", 1)
                cand = {"provider": pv, "model": md, "id": preset_id}
            if cand is None:
                raise KeyError(f"Saved model '{preset_id}' not found in @{pid}")
            payload = {**cand, "capabilities": list(dict.fromkeys(clean_caps))}
            if key_ids is not None:
                payload["key_ids"] = [str(k).strip() for k in key_ids if str(k).strip()]
            return self.save_profile_model_preset(pid, payload, activate=False)
        old_caps = [str(c).strip().lower() for c in (found.get("capabilities") if found.get("capabilities") is not None else ["chat"])]
        for req_cap, req_lbl in (("chat", "ข้อความ (chat)"), ("summary", "ระบบ (summary)")):
            if req_cap in old_caps and req_cap not in clean_caps:
                others_with_cap = [
                    x for x in saved
                    if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") != preset_id
                    and req_cap in [str(c).strip().lower() for c in (x.get("capabilities") if x.get("capabilities") is not None else ["chat"])]
                ]
                if not others_with_cap:
                    raise ValueError(f"ลูป '{req_lbl}' ต้องมีโมเดลอย่างน้อย 1 ตัวในคลังของ @{pid}")
        found["capabilities"] = list(dict.fromkeys(clean_caps))
        if key_ids is not None:
            found["key_ids"] = [str(k).strip() for k in key_ids if str(k).strip()]
        self.save_profile_config_override(pid, {"saved_models": saved}, merge=True)
        return dict(found)

    def list_profile_models_for_capability(self, profile_id: str | None, capability: str) -> list[dict[str, Any]]:
        """Return saved models in profile_id tagged for `capability`, ordered by capability_loops model_order."""
        cap = str(capability or "chat").strip().lower() or "chat"
        listed = self.list_profile_saved_models(profile_id) if hasattr(self, "list_profile_saved_models") else []
        matched = [
            m for m in listed
            if cap in [str(c).strip().lower() for c in (m.get("capabilities") if m.get("capabilities") is not None else ["chat"])]
        ]
        order_ids: list[str] = []
        try:
            from src.core.key_router import GLOBAL_KEY_ROUTER
            order_ids = list(GLOBAL_KEY_ROUTER.get_capability_routing(profile_id, cap).get("model_order") or [])
        except (ImportError, OSError, KeyError, ValueError, RuntimeError):
            order_ids = []
        order_idx = {mid: i for i, mid in enumerate(order_ids)}
        matched.sort(key=lambda m: (
            0 if str(m.get("id") or "") in order_idx else 1,
            order_idx.get(str(m.get("id") or ""), 9999),
            0 if m.get("active") else 1,
        ))
        return matched

    def reveal_profile_saved_model_key(self, profile_id: str, preset_id: str) -> str:
        """Return the unmasked API key for a saved model preset (checking inline key, key_ids vault, or provider config)."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved: list[dict[str, Any]] = list(prof_raw.get("saved_models") or [])
        target = next((x for x in saved if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") == preset_id), None)
        if target:
            inline_k = str(target.get("api_key") or "").strip()
            if inline_k:
                return inline_k
            kids = list(target.get("key_ids") or [])
            if kids:
                try:
                    from src.core.key_router import GLOBAL_KEY_ROUTER
                    for kid in kids:
                        kentry = GLOBAL_KEY_ROUTER.get_key_entry(str(kid))
                        if kentry and str(kentry.get("api_key") or "").strip():
                            return str(kentry["api_key"]).strip()
                except (ImportError, OSError, KeyError, ValueError, RuntimeError) as _kerr:
                    _ = _kerr
            prov = str(target.get("provider") or "").strip()
        elif ":" in preset_id:
            prov = preset_id.split(":", 1)[0].strip()
        else:
            prov = ""
        if prov:
            try:
                eff = self.get_profile_config(pid)
                pcfg = eff.get_provider(prov)
                if pcfg:
                    return str((pcfg.resolved_api_key() if hasattr(pcfg, "resolved_api_key") else pcfg.api_key) or "").strip()
            except (AttributeError, KeyError, ValueError, RuntimeError):
                return ""
        return ""

    def reorder_profile_saved_models(self, profile_id: str, ordered_ids: list[str]) -> list[dict[str, Any]]:
        """Reorder saved_models purely for visual display order (does not affect capability loops or active model)."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved: list[dict[str, Any]] = list(prof_raw.get("saved_models") or [])
        if hasattr(self, "list_profile_saved_models"):
            listed = self.list_profile_saved_models(pid)
            existing_ids = {str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") for x in saved}
            for lm in listed:
                lmid = str(lm.get("id") or f"{lm.get('provider')}:{lm.get('model')}")
                if lmid not in existing_ids:
                    saved.insert(0, {k: v for k, v in lm.items() if k not in ("api_key_masked", "active")})
                    existing_ids.add(lmid)
        if not saved:
            return []
        by_id: dict[str, dict[str, Any]] = {}
        for item in saved:
            mid = str(item.get("id") or f"{item.get('provider')}:{item.get('model')}")
            by_id[mid] = item
        reordered: list[dict[str, Any]] = []
        seen: set[str] = set()
        for oid in (ordered_ids or []):
            key = str(oid or "").strip()
            if key in by_id and key not in seen:
                reordered.append(by_id[key])
                seen.add(key)
        for item in saved:
            mid = str(item.get("id") or f"{item.get('provider')}:{item.get('model')}")
            if mid not in seen:
                reordered.append(item)
                seen.add(mid)
        prof_raw["saved_models"] = reordered
        self.save_profile_config_override(pid, prof_raw, merge=False)
        return self.list_profile_saved_models(pid) if hasattr(self, "list_profile_saved_models") else reordered

    def delete_profile_model_preset(self, profile_id: str, preset_id: str) -> bool:
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved = list(prof_raw.get("saved_models") or [])
        eff = self.get_profile_config(pid)
        cur_rm = eff.models.for_role(pid)
        cur_id = f"{cur_rm.provider}:{cur_rm.model}"

        target = next((x for x in saved if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") == preset_id), None)
        is_virtual_active = False
        if target is None:
            if preset_id == cur_id and saved:
                target = {
                    "id": cur_id,
                    "provider": cur_rm.provider,
                    "model": cur_rm.model,
                    "capabilities": ["chat"],
                }
                is_virtual_active = True
            else:
                return False

        filtered = [x for x in saved if str(x.get("id") or f"{x.get('provider')}:{x.get('model')}") != preset_id]
        t_caps = [str(c).strip().lower() for c in (target.get("capabilities") if target.get("capabilities") is not None else ["chat"])]
        for req_cap, req_lbl in (("chat", "ข้อความ (chat)"), ("summary", "ระบบ (summary)")):
            if req_cap in t_caps:
                rem = [
                    x for x in filtered
                    if req_cap in [str(c).strip().lower() for c in (x.get("capabilities") if x.get("capabilities") is not None else ["chat"])]
                ]
                if not rem:
                    raise ValueError(f"ไม่สามารถลบโมเดลตัวสุดท้ายของลูป '{req_lbl}' ได้ กรุณาเพิ่มโมเดลอื่นรับหน้าที่แทนก่อน")

        was_active = (
            is_virtual_active
            or preset_id == cur_id
            or (
                str(target.get("provider") or "").strip() == str(cur_rm.provider or "").strip()
                and str(target.get("model") or "").strip() == str(cur_rm.model or "").strip()
            )
        )
        prof_raw["saved_models"] = filtered
        self.save_profile_config_override(pid, prof_raw, merge=False)

        if was_active and filtered:
            next_model = next(
                (
                    x for x in filtered
                    if "chat" in [str(c).strip().lower() for c in (x.get("capabilities") if x.get("capabilities") is not None else ["chat"])]
                ),
                filtered[0],
            )
            self.save_profile_model_preset(pid, next_model, activate=True)
        elif pid == self.active_profile and hasattr(self, "_sync_active_profile_runtime"):
            self._sync_active_profile_runtime(pid)
        return True

    def clone_profile_settings(
        self,
        source_profile: str,
        target_profile: str,
        include_config: bool = True,
        include_base_skill_states: bool = True,
        include_private_skills: bool = False,
        append_saved_models: bool = False,
    ) -> dict[str, Any]:
        """Selectively clone settings / base skill states / private skills from source_profile -> target_profile (NEVER copies private memory or chats!)."""
        import shutil
        src_p = re.sub(r"[^a-zA-Z0-9_-]+", "", (source_profile or "").strip().lower())
        tgt_p = re.sub(r"[^a-zA-Z0-9_-]+", "", (target_profile or "").strip().lower())
        if not src_p or not tgt_p:
            raise ValueError("กรุณาระบุโปรไฟล์ต้นทางและปลายทาง")
        if src_p == tgt_p:
            raise ValueError("โปรไฟล์ต้นทางและปลายทางต้องไม่ซ้ำกัน")
        if not (self.profiles_dir / f"{src_p}.md").exists():
            raise FileNotFoundError(f"ไม่พบโปรไฟล์ต้นทาง '@{src_p}'")
        if not (self.profiles_dir / f"{tgt_p}.md").exists():
            raise FileNotFoundError(f"ไม่พบโปรไฟล์ปลายทาง '@{tgt_p}'")

        copied: list[str] = []
        if include_config:
            import secrets as _sec
            src_dict = self._effective_config_dict(src_p)
            for strip_k in ("channels", "mcp_servers"):
                src_dict.pop(strip_k, None)
            src_saved = list(src_dict.get("saved_models") or [])
            if append_saved_models:
                tgt_raw = load_yaml_dict(self.get_profile_config_path(tgt_p))
                existing_saved = list(tgt_raw.get("saved_models") or [])
                used_labels = {
                    str(x.get("label") or x.get("model") or x.get("id") or "").strip().lower()
                    for x in existing_saved
                }
                used_ids = {
                    str(x.get("id") or f"{x.get('provider')}:{x.get('model')}")
                    for x in existing_saved
                }
            else:
                existing_saved = []
                used_labels = set()
                used_ids = set()

            tagged_models: list[dict[str, Any]] = []
            for m in src_saved:
                if not isinstance(m, dict):
                    continue
                cloned_m = dict(m)
                pv = str(cloned_m.get("provider") or "gemini_native").strip()
                md = str(cloned_m.get("model") or "").strip()
                base_lbl = str(cloned_m.get("label") or md or "model").strip()
                if not base_lbl.endswith(f"#{src_p}"):
                    base_lbl = f"{base_lbl} #{src_p}"
                cand_lbl = base_lbl
                if cand_lbl.lower() in used_labels:
                    seq = 1
                    while f"{base_lbl} (Copy {seq:02d})".lower() in used_labels:
                        seq += 1
                    cand_lbl = f"{base_lbl} (Copy {seq:02d})"
                used_labels.add(cand_lbl.lower())
                cloned_m["label"] = cand_lbl
                orig_id = str(cloned_m.get("id") or f"{pv}:{md}").strip()
                new_id = orig_id if orig_id not in used_ids else f"{pv}:{md}#{_sec.token_hex(3)}"
                while new_id in used_ids:
                    new_id = f"{pv}:{md}#{_sec.token_hex(3)}"
                used_ids.add(new_id)
                cloned_m["id"] = new_id
                tagged_models.append(cloned_m)

            if append_saved_models:
                self.save_profile_config_override(tgt_p, {"saved_models": existing_saved + tagged_models}, merge=True)
                copied.append(f"saved_models (+{len(tagged_models)} from @{src_p})")
            else:
                src_dict["saved_models"] = tagged_models
                self.save_profile_config_override(tgt_p, src_dict, merge=False)
                copied.append("config.yaml + saved_models")

        if include_base_skill_states:
            src_sm = self.get_profile_skill_manager(src_p)
            tgt_sm = self.get_profile_skill_manager(tgt_p)
            disabled = src_sm.get_disabled_base_skills()
            tgt_sm.set_disabled_base_skills(disabled)
            copied.append(f"base_skill_states (disabled={len(disabled)})")

        if include_private_skills:
            src_priv = self.memory.get_agent_dir(src_p) / "skills"
            tgt_priv = self.memory.get_agent_dir(tgt_p) / "skills"
            tgt_priv.mkdir(parents=True, exist_ok=True)
            cnt = 0
            if src_priv.exists():
                for d in sorted(src_priv.iterdir()):
                    if d.is_dir() and (d / "SKILL.md").exists():
                        dst_d = tgt_priv / d.name
                        if dst_d.exists():
                            shutil.rmtree(dst_d)
                        shutil.copytree(d, dst_d)
                        cnt += 1
            self._profile_skill_managers.pop(tgt_p, None)
            copied.append(f"private_skills ({cnt})")

        if tgt_p == self.active_profile:
            self._sync_active_profile_runtime(tgt_p)
        return {
            "ok": True,
            "source_profile": src_p,
            "target_profile": tgt_p,
            "copied": copied,
            "message": f"ดูดการตั้งค่าจาก @{src_p} มาที่ @{tgt_p} เรียบร้อย ({', '.join(copied)}) — ไม่ดึงความจำหรือแชทส่วนตัว",
        }

    def copy_skill_from_profile(self, source_profile: str, skill_name: str, target_profile: str | None = None) -> str:
        """Copy a specific skill from source_profile into target_profile's isolated private skills/ folder."""
        import shutil
        src_p = re.sub(r"[^a-zA-Z0-9_-]+", "", (source_profile or "").strip().lower())
        tgt_p = re.sub(r"[^a-zA-Z0-9_-]+", "", (target_profile or self.active_profile or "orchestrator").strip().lower())
        if not src_p or not skill_name.strip():
            return "ERROR: กรุณาระบุ source_profile และชื่อสกิล"
        src_sm = self.get_profile_skill_manager(src_p)
        all_sk = src_sm.discover(role=None, include_disabled=True)
        matched = next((s for s in all_sk if s.name.lower() == skill_name.strip().lower() or s.path.parent.name.lower() == skill_name.strip().lower()), None)
        if matched is None:
            return f"ERROR: ไม่พบสกิล '{skill_name}' ในโปรไฟล์ @{src_p}"
        tgt_sm = self.get_profile_skill_manager(tgt_p)
        dst_dir = tgt_sm.skills_dir / matched.path.parent.name
        if matched.path.parent.resolve() == dst_dir.resolve():
            return f"ERROR: สกิล '{matched.name}' อยู่ในโปรไฟล์ @{tgt_p} อยู่แล้ว"
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        shutil.copytree(matched.path.parent, dst_dir)
        return f"OK: คัดลอกสกิล '{matched.name}' จาก @{src_p} มาเป็นสกิลส่วนตัวของ @{tgt_p} เรียบร้อยแล้ว"

    def get_profile_avatar(self, profile_id: str) -> dict[str, Any]:
        import json as _json
        pid = re.sub(r"[^a-zA-Z0-9_-]+", "", (profile_id or self.active_profile or "prisma").strip().lower()) or "prisma"
        agent_dir = self.memory.get_agent_dir(pid)
        meta_file = agent_dir / "avatar_meta.json"
        meta: dict[str, Any] = {"emoji": "", "color": "#6366f1", "image_file": ""}
        if meta_file.exists():
            try:
                loaded = _json.loads(meta_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    meta.update(loaded)
            except Exception:
                pass
        img_file = str(meta.get("image_file") or "")
        has_img = bool(img_file and (agent_dir / img_file).is_file())
        return {
            "profile_id": pid,
            "emoji": str(meta.get("emoji") or ""),
            "color": str(meta.get("color") or "#6366f1"),
            "has_image": has_img,
            "image_file": img_file if has_img else "",
            "avatar_url": f"/api/profiles/{pid}/avatar?v={int((agent_dir / img_file).stat().st_mtime)}" if has_img else "",
        }



    def add_key_to_profile_model_preset(self, profile_id: str, preset_id: str, key_id: str) -> dict[str, Any] | None:
        """Bind a Key Vault key_id directly to a saved model preset."""
        pid = (profile_id or self.active_profile or "orchestrator").strip().lower()
        target_id = str(preset_id or "").strip()
        kid = str(key_id or "").strip()
        if not target_id or not kid:
            return None
        prof_raw = load_yaml_dict(self.get_profile_config_path(pid))
        saved: list[dict[str, Any]] = list(prof_raw.get("saved_models") or [])
        updated_item = None
        for idx, item in enumerate(saved):
            mid = str(item.get("id") or f"{item.get('provider')}:{item.get('model')}")
            if mid == target_id:
                kids = [str(k).strip() for k in (item.get("key_ids") or []) if str(k).strip()]
                if kid not in kids:
                    kids.append(kid)
                item["key_ids"] = kids
                saved[idx] = item
                updated_item = item
                break
        if updated_item is None:
            return None
        prof_raw["saved_models"] = saved
        save_yaml_dict(self.get_profile_config_path(pid), prof_raw)
        return updated_item
