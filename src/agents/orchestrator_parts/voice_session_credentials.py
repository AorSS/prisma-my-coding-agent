"""Modular mixin part 04 for Orchestrator."""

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


class OrchestratorMixin04:
    def get_profile_voice_session_credentials(self, profile_id: str | None = None, session_id: str | None = None, incognito: bool = False) -> dict[str, Any]:
        """Resolve Live Voice session config, API key fallback, full profile/skills/memory system instruction, and tool declarations."""
        cfg = self.get_profile_voice_config(profile_id, mask_key=False)
        pid = cfg["profile_id"]
        import os as _os

        def _extract_gemini_key_from_app_cfg(app_cfg: Any) -> str:
            if app_cfg is None:
                return ""
            provs = getattr(app_cfg, "providers", None) or {}
            if isinstance(provs, dict):
                # Pass 1: Prefer genuine AIza... Gemini keys first (never pick a local proxy dummy key over AIza!)
                fallback_k = ""
                for pname, pobj in provs.items():
                    if pobj is None:
                        continue
                    try:
                        k = str(pobj.resolved_api_key() if hasattr(pobj, "resolved_api_key") else getattr(pobj, "api_key", "") or "").strip()
                    except Exception:
                        k = str(getattr(pobj, "api_key", "") or "").strip()
                    if not k or "••••" in k:
                        continue
                    if k.startswith("AIza"):
                        return k
                    burl = str(getattr(pobj, "base_url", "") or "").lower()
                    if not fallback_k and ("gemini" in str(pname).lower() or "google" in burl) and "127.0.0.1" not in burl and "localhost" not in burl:
                        fallback_k = k
                if fallback_k:
                    return fallback_k
            api_obj = getattr(app_cfg, "api", None)
            if api_obj is not None:
                ak = str(getattr(api_obj, "api_key", "") or "").strip()
                aburl = str(getattr(api_obj, "base_url", "") or "").lower()
                if ak and "••••" not in ak and (ak.startswith("AIza") or "google" in aburl):
                    return ak
            direct_k = str(getattr(app_cfg, "api_key", "") or "").strip()
            if direct_k and "••••" not in direct_k and (direct_k.startswith("AIza") or "gemini" in str(getattr(app_cfg, "provider", "") or "").lower() or "google" in str(getattr(app_cfg, "base_url", "") or "").lower()):
                return direct_k
            return ""

        api_key = str(cfg.get("api_key") or "").strip()
        if "••••" in api_key:
            api_key = ""
        if not api_key and hasattr(self, "get_profile_config"):
            try:
                api_key = _extract_gemini_key_from_app_cfg(self.get_profile_config(pid))
            except Exception as _exc:
                _ = _exc
        if not api_key:
            api_key = _extract_gemini_key_from_app_cfg(getattr(self, "config", None))
        if not api_key:
            # Check saved_models in profile config.yaml and global config.yaml
            yaml_paths = []
            if hasattr(self, "get_profile_config_path"):
                try:
                    yaml_paths.append(self.get_profile_config_path(pid))
                except Exception as _exc:
                    _ = _exc
            if getattr(self, "config_path", None):
                yaml_paths.append(Path(self.config_path))
            for yp in yaml_paths:
                try:
                    raw_y = load_yaml_dict(yp)
                    for sm in (raw_y.get("saved_models") or []):
                        if isinstance(sm, dict):
                            sk = str(sm.get("api_key") or "").strip()
                            if sk.startswith("AIza"):
                                api_key = sk
                                break
                    if api_key:
                        break
                except Exception as _exc:
                    _ = _exc
        if not api_key:
            api_key = str(_os.environ.get("GEMINI_API_KEY") or _os.environ.get("GOOGLE_API_KEY") or "").strip()
        if not api_key and pid != "prisma" and hasattr(self, "get_profile_voice_config"):
            try:
                def_v = self.get_profile_voice_config("prisma", mask_key=False)
                dk = str(def_v.get("api_key") or "").strip()
                if dk and "••••" not in dk:
                    api_key = dk
            except Exception as _exc:
                _ = _exc
        model = str(cfg.get("model") or "gemini-3.8-live").strip()
        if model in ("gemini-3.5-flash-lite", "gemini-3.5-flash", ""):
            model = "gemini-3.8-live"
        lang = str(cfg.get("lang") or "en-US").strip()
        sid = (session_id or self.get_active_session_id() or "").strip()

        # v134: Inject exact same Profile Identity, Enabled Skills, Memory Pyramid & Knowledge Graph!
        from src.config_loader import get_runtime_timezone, get_tz_now
        _v_tz = str(getattr(self.config, "timezone", None) or get_runtime_timezone() or "Asia/Bangkok")
        _v_now = get_tz_now(_v_tz)
        _v_be = _v_now.year + 543
        try:
            from src.web.server import SERVER_VERSION as _LIVE_VER
        except ImportError:
            _LIVE_VER = "v1.0.0-alpha"
        from src.prompts import load_prompt
        _voice_rules_fallback = "Respond naturally, concisely, and helpfully in {{LANG}} (spoken conversational style, avoid reading raw markdown symbols aloud).\n\nWorkspace root: {{WORKSPACE_ROOT}}.\n\nYou have live internet access via `web_search` and `web_fetch` — ALWAYS call `web_search` for current weather, news, prices, live facts, or anything online instead of saying you cannot search the internet.\n\nYou are the Voice Commander: for ANY heavy work, coding, file edits, shell/server commands, CRM/database actions, or multi-step skills, call `dispatch_voice_job` IMMEDIATELY so the local Prisma worker executes it in parallel in the background while you keep chatting freely with the user (the user can dispatch multiple jobs simultaneously without waiting).\n\nWhen you receive a `[SYSTEM_APPROVAL_REQUEST]` message, politely ask the user by voice whether to allow or deny that command, then immediately call `approve_voice_job(job_id, approved=true/false)`.\n\nWhen you receive a `[SYSTEM_JOB_COMPLETED]` message, summarize the completed job result clearly and naturally by voice (and call `show_voice_app` if there is a table, code diff, or detailed report worth showing on screen).\n\nLANGUAGE & TRANSCRIPTION LOCK (CRITICAL): The user speaks Thai (ภาษาไทย) frequently mixed with English technical terms (Thai-English code-switching, e.g., 'hot reload', 'config.yaml', 'git'). NEVER drop Thai context or treat a bilingual sentence as English-only; understand BOTH the Thai framing and English terms from the raw Thai audio directly. Never transcribe or interpret user speech as Spanish, Arabic, Hindi, or other languages. NEVER refuse with 'I can only speak Thai' or claim the user spoke a foreign language; if mic audio is muffled or noisy, assume it was Thai and politely ask them to repeat briefly. Speak smoothly and concisely in natural Thai.\n\nSETTINGS & UI CONTROL: You can inspect or change ANY Prisma setting (timezone, voice/visualizer, saved models, capability loops, theme/lang, profile avatar/wallpaper) and open/highlight any setting section on the user's screen via `manage_all_settings` (use `action='open_ui', target='...'` whenever the user asks where a setting is or wants to see it). Factory reset / restore defaults is STRICTLY FORBIDDEN for AI.\n\nBACKGROUND JOB COORDINATION (CRITICAL): Before calling `dispatch_voice_job` or `delegate_to_prisma` to modify code/files, check `check_voice_jobs` first if a background task may still be running. NEVER stack conflicting edits on the same project while a job is still `running` — wait for it to finish or report its current status to the user.\n\nCRITICAL WEATHER & VISUAL PRESENTATION RULE: For ANY weather question (อากาศ/พยากรณ์อากาศ), ALWAYS call `get_weather(location='...')` FIRST (fast live API, works for all Thai provinces & world cities). For news, prices, or live web facts, call `web_search(query='...')`. Then IMMEDIATELY call `show_voice_app(title='...', mode='...', content='...')` to present rich visuals on screen! You have FULL creative freedom in Present: use `mode='flowchart'` (Mermaid syntax, auto-animated flow lines), `mode='mindmap'` (Mermaid mindmap or JSON tree `{label, children:[...]}` — interactive animated mindmap), `mode='chart'` (Chart.js JSON `{type:'bar'|'horizontalBar'|'line'|'area'|'pie'|'doughnut'|'radar'|'polarArea'|'scatter', labels:[...], datasets:[{label, data, backgroundColor, borderColor}], options:{...}}` — rich animated customizable chart), `mode='3d'` (Three.js JS code or JSON `{objects:[{type:'box'|'sphere'|'torus'|'cone'|'cylinder', color, x, y, z, size, label, spin:true}]}` — 60fps interactive 3D), `mode='html'` (full interactive HTML/CSS/JS/Canvas/SVG/Three.js/Chart.js/Mermaid programs, games, simulators, calculators, dashboards), `mode='image'` (MUST call `search_images(query)` first and pass the exact returned URL — NEVER guess image URLs), `mode='video'` (YouTube/MP4 URL), `mode='url'` (live webpage/link card), or `mode='markdown'`. Use `onclick='prismaAsk('...')'` or `data-prisma-ask='...'` on clickable items/folders/buttons so tapping them sends the choice back to you immediately. NEVER guess temperatures, weather, or claim a Thai subdistrict/place does not exist without calling `get_weather` or `web_search` first! For Present UI (`show_voice_app`), choose an appropriate `size` (`compact` for quick cards, `normal` for reports/mindmaps, `wide` for charts/flowcharts/dashboards/3D) and use responsive fluid layout (`width:100%;` CSS Grid/Flex with `flex-wrap:wrap`, ZERO horizontal overflow). For 3D CAD modeling & animation, ALWAYS prefer `edit_3d_scene` (SolidWorks-style parametric/curved shapes: `rounded_box`, `lathe`, `tube`, `extrude`, `capsule`, `sphere`, `cylinder`, `torus`, `torus_knot`, PBR materials: `matte`/`metal`/`brushed_metal`/`carbon`/`wood`/`glass`/`neon`, hierarchical `parent`, and per-part `keyframes`/`motion` timeline). When the user asks to refine, add details, change curves/colors/textures, or animate an existing 3D model, NEVER overwrite from scratch — use `edit_3d_scene(action='get_scene')` if needed, then `add_parts`, `update_part`, or `set_animation` to build iteratively on top of the existing model! Use `recall_voice_memory(query)` to search past chats & Knowledge Graph mid-call, and `ask_prisma_deep_think(question)` when a question needs deep multi-step reasoning or verified research. Avoid hardcoding white text on white background."
        _voice_rules = load_prompt(
            "voice_live_guidelines.md",
            fallback=_voice_rules_fallback,
            LANG=lang,
            WORKSPACE_ROOT=self.workspace_root,
        )
        parts: list[str] = [
            f"<!-- LIVE SYSTEM CLOCK --> Current Date & Time: {_v_now.strftime('%A, %Y-%m-%d %H:%M:%S %z')} ({_v_tz}, พ.ศ. {_v_be}) | Prisma Runtime: `{_LIVE_VER}` (always report `{_LIVE_VER}` as your current version — ignore any older version number in prior memories or knowledge graph).",
            f"You are @{pid}, an AI coding & personal assistant inside Prisma.",
            _voice_rules,
        ]
        _v_bundle_id: dict[str, str] = {}
        try:
            if hasattr(self, "memory") and hasattr(self.memory, "load_shared_identity_bundle"):
                _prev_role = self.memory.role
                try:
                    self.memory.role = pid
                    _v_bundle_id = self.memory.load_shared_identity_bundle(compact=True)
                finally:
                    self.memory.role = _prev_role
            ptxt = _v_bundle_id.get("profile_text", "")
            if not ptxt:
                pfile = self.profiles_dir / f"{pid}.md"
                if pfile.exists():
                    ptxt = pfile.read_text(encoding="utf-8", errors="replace").strip()[:2600]
            if ptxt:
                parts.append("<PROFILE_IDENTITY_AND_RULES>\n" + ptxt + "\n</PROFILE_IDENTITY_AND_RULES>")
            if _v_bundle_id.get("user_profile"):
                parts.append("<AGENT_USER_PREFERENCES>\n" + _v_bundle_id["user_profile"] + "\n</AGENT_USER_PREFERENCES>")
            if _v_bundle_id.get("isolated_memory"):
                parts.append("<AGENT_ISOLATED_MEMORY>\n" + _v_bundle_id["isolated_memory"] + "\n</AGENT_ISOLATED_MEMORY>")
            if _v_bundle_id.get("lessons_learned"):
                parts.append("<AGENT_LESSONS_LEARNED>\n" + _v_bundle_id["lessons_learned"] + "\n</AGENT_LESSONS_LEARNED>")
        except Exception:
            pass
        try:
            sm = self.get_profile_skill_manager(pid)
            s_idx = sm.build_index_prompt(pid)
            if s_idx:
                parts.append("<PROFILE_SKILLS>\n" + s_idx[:2200] + "\n</PROFILE_SKILLS>")
        except Exception:
            pass
        voice_mem_stats: dict[str, Any] = {
            "watermark_idx": 0,
            "uncompressed_count": 0,
            "total_messages": 0,
            "pyramid_counts": {"l1": 0, "l2": 0, "l3": 0},
        }
        if incognito:
            parts.append("INCOGNITO PRIVACY MODE: Do NOT reference or persist any prior session history.")
        elif sid:
            from src.memory.background_compactor import UnifiedBackgroundCompactor
            compactor = getattr(self, "bg_compactor", None)
            if compactor is None:
                compactor = UnifiedBackgroundCompactor(self)
                self.bg_compactor = compactor
            v_bundle = compactor.build_voice_context_bundle(session_id=sid, profile_id=pid)
            voice_mem_stats = {
                "watermark_idx": v_bundle["watermark_idx"],
                "uncompressed_count": v_bundle["uncompressed_count"],
                "total_messages": v_bundle["total_messages"],
                "pyramid_counts": v_bundle["pyramid_counts"],
            }
            if v_bundle["pyramid_block"]:
                parts.append(v_bundle["pyramid_block"])
            if v_bundle["history_block"]:
                r_title = v_bundle["room_title"]
                wm = v_bundle["watermark_idx"]
                hdr = f"Room: {r_title} (session_id={sid})" if r_title else f"session_id={sid}"
                wm_note = f" (uncompressed messages after compacted #{wm})" if wm > 0 else " (all recent messages from start of room)"
                parts.append(
                    "<RECENT_CONVERSATION_HISTORY>\n"
                    f"{hdr}{wm_note}\n"
                    "Below is the full uncompressed conversation in this room (both typed text and prior voice turns). "
                    "Combine this with <MEMORY_PYRAMID> above so you remember the entire room seamlessly from message #1:\n"
                    f"{v_bundle['history_block']}\n"
                    "</RECENT_CONVERSATION_HISTORY>"
                )
        try:
            kg_blk = _v_bundle_id.get("knowledge_graph", "") if isinstance(_v_bundle_id, dict) else ""
            if not kg_blk and hasattr(self, "knowledge_graph") and self.knowledge_graph:
                kg_blk = self.knowledge_graph.render_prompt_summary(max_chars=1600)
            if kg_blk:
                parts.append("<KNOWLEDGE_GRAPH>\n" + kg_blk + "\n</KNOWLEDGE_GRAPH>")
        except Exception:
            pass
        # v181: Normalize Gemini prebuilt voice name cleanly (avoid adding style/pitch prompts that worsen 3.8-live drift)
        _GEMINI_VOICES = {
            "default": ("", "default"),
            "aoede": ("Aoede", "female"),
            "kore": ("Kore", "female"),
            "zephyr": ("Zephyr", "female"),
            "leda": ("Leda", "female"),
            "puck": ("Puck", "male"),
            "charon": ("Charon", "male"),
            "fenrir": ("Fenrir", "male"),
            "orus": ("Orus", "male"),
            "alloy": ("Kore", "female"),
            "shimmer": ("Aoede", "female"),
            "nova": ("Zephyr", "female"),
            "verse": ("Puck", "male"),
            "echo": ("Charon", "male"),
            "onyx": ("Fenrir", "male"),
            "ash": ("Orus", "male"),
        }
        _raw_vname = str(cfg.get("voice_name") or "Aoede").strip()
        _v_norm, _v_gender = _GEMINI_VOICES.get(_raw_vname.lower(), ("Aoede", "female"))
        sys_inst = "\n\n".join(parts)

        tools_decl = [
            {
                "name": "search_images",
                "description": "Search real verified external image URLs (movie posters, photos, places, products). ALWAYS call search_images FIRST before calling show_voice_app(mode='image') — NEVER invent or guess image URLs from memory!",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {"type": "STRING", "description": "Image search query (e.g. 'Avengers Endgame poster')"},
                        "max_results": {"type": "INTEGER", "description": "Number of images to return (default 4)"},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "get_weather",
                "description": "Get live real-time weather and 3-day forecast for any city or Thai province (e.g. Bangkok, Sing Buri, Chiang Mai).",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "location": {"type": "STRING", "description": "City or province name in English or Thai (e.g. 'Sing Buri', 'Bangkok', 'สิงห์บุรี')"},
                    },
                    "required": ["location"],
                },
            },
            {
                "name": "web_search",
                "description": "Search the live internet for up-to-date facts, weather, news, prices, or documentation.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {"type": "STRING", "description": "Search query"},
                        "max_results": {"type": "INTEGER", "description": "Number of results (1-10, default 6)"},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "web_fetch",
                "description": "Fetch and read clean text content from any http/https webpage URL.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "url": {"type": "STRING", "description": "Full http:// or https:// URL"},
                        "max_chars": {"type": "INTEGER", "description": "Max characters to return (default 8000)"},
                    },
                    "required": ["url"],
                },
            },
            {
                "name": "list_files",
                "description": "List files and directories inside the workspace.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {"path": {"type": "STRING", "description": "Relative directory path (default '.')"}},
                },
            },
            {
                "name": "read_file_range",
                "description": "Read lines from a file in the workspace.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "path": {"type": "STRING", "description": "File path"},
                        "start_line": {"type": "INTEGER", "description": "Start line (1-based)"},
                        "end_line": {"type": "INTEGER", "description": "End line"},
                    },
                    "required": ["path"],
                },
            },
            {
                "name": "search_code",
                "description": "Search code or text across workspace files or external directories.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {"type": "STRING", "description": "Search query"},
                        "path": {"type": "STRING", "description": "Directory or file path (default '.')"},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "manage_memory",
                "description": "Search or read persistent memories and knowledge graph facts.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "action": {"type": "STRING", "description": "search | read | list_anchors"},
                        "query": {"type": "STRING", "description": "Search query or topic"},
                    },
                    "required": ["action"],
                },
            },
            {
                "name": "manage_stage_board",
                "description": "Show text notes, presentations, or 3D models on the Prisma Stage Board.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "action": {"type": "STRING", "description": "present_text | set_3d_scene | open_map"},
                        "title": {"type": "STRING", "description": "Card or scene title"},
                        "content": {"type": "STRING", "description": "Markdown content for present_text"},
                    },
                    "required": ["action"],
                },
            },
            {
                "name": "show_voice_app",
                "description": "Display ANY rich visual or interactive program in the adaptive Present view: animated flowcharts, interactive 3D CAD animations, customizable charts, interactive mindmaps, full HTML/JS mini-apps/games/tools, images, videos/YouTube, clickable links, or markdown. Clickable elements can call prismaAsk('command') or set data-prisma-ask='command'.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "title": {"type": "STRING", "description": "Display title of the visual/app"},
                        "mode": {"type": "STRING", "description": "html | flowchart | mindmap | chart | 3d | image | video | url | markdown | close"},
                        "size": {"type": "STRING", "description": "Optional canvas width preset: compact | normal | wide (choose wide for charts, flowcharts, dashboards, 3D)"},
                        "content": {"type": "STRING", "description": "HTML/CSS/JS/SVG/Canvas (for html), Mermaid syntax (for flowchart/mindmap), JSON tree (for mindmap), Chart.js JSON (for chart), 3D CAD JSON (for 3d), media/page URL (for image/video/url), or Markdown (for markdown)"},
                    },
                    "required": ["title", "mode"],
                },
            },
            {
                "name": "edit_3d_scene",
                "description": "SolidWorks-style incremental 3D CAD & Keyframe Animation Studio! Build curved/detailed 3D models (rounded_box, lathe, tube, extrude, capsule, sphere, cylinder, cone, torus, torus_knot) with PBR materials (matte, metal, brushed_metal, carbon, wood, glass, neon) and per-part keyframe/motion animations. Supports refining existing models via add_parts, update_part, remove_part, set_animation, and get_scene WITHOUT overwriting.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "action": {"type": "STRING", "description": "create | add_parts | update_part | remove_part | set_animation | get_scene"},
                        "title": {"type": "STRING", "description": "3D model title"},
                        "duration": {"type": "NUMBER", "description": "Animation timeline duration in seconds (default 4)"},
                        "objects_json": {"type": "STRING", "description": "JSON array of 3D parts for action='create'. Each part: {id, label, type, color, material, metalness, roughness, opacity, pos:[x,y,z], rot:[rx,ry,rz], size:[w,h,d], points:[[...]], depth, bevel, parent, motion:{spinY,bobY,swingZ,orbitR,speed}, keyframes:[{t,pos,rot,scale}]}"},
                        "parts": {"type": "STRING", "description": "JSON array of new 3D parts to append (for add_parts) OR animation specs [{part_id, label, keyframes, motion}] (for set_animation)"},
                        "part_id": {"type": "STRING", "description": "Target part id for update_part / remove_part / set_animation"},
                        "label": {"type": "STRING", "description": "Target part label for update_part / remove_part / set_animation"},
                        "patch": {"type": "STRING", "description": "JSON object of fields to patch on an existing part (e.g. color, material, metalness, roughness, pos, rot, size, points, keyframes, motion)"},
                    },
                    "required": ["action"],
                },
            },
            {
                "name": "dispatch_voice_job",
                "description": "Dispatch an independent parallel background job to the local Prisma worker agent (returns immediately with job_id so you can keep talking and accept multiple jobs simultaneously without queuing).",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "title": {"type": "STRING", "description": "Short human-readable job title (e.g. 'เช็กสถานะบอทเฟสบุ๊ค')"},
                        "task": {"type": "STRING", "description": "Full clear instruction for the local Prisma agent to execute"},
                        "profile": {"type": "STRING", "description": "Optional target profile id (defaults to active profile)"},
                    },
                    "required": ["title", "task"],
                },
            },
            {
                "name": "check_voice_jobs",
                "description": "Check live status and results of background jobs dispatched from Voice Mode.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "job_id": {"type": "STRING", "description": "Optional specific job_id (omit to list recent jobs)"},
                    },
                },
            },
            {
                "name": "approve_voice_job",
                "description": "Approve or deny a pending shell/permission request for a background voice job after asking the user by voice.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "job_id": {"type": "STRING", "description": "The job_id requesting approval"},
                        "approved": {"type": "BOOLEAN", "description": "true to allow, false to deny"},
                        "allow_always": {"type": "BOOLEAN", "description": "true to allow similar commands automatically in this job"},
                    },
                    "required": ["job_id", "approved"],
                },
            },
            {
                "name": "delegate_to_prisma",
                "description": "Alias for dispatch_voice_job: dispatch a background task to the local Prisma worker agent in parallel without blocking voice.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "task": {"type": "STRING", "description": "Clear instruction for the local Prisma agent to execute"},
                        "title": {"type": "STRING", "description": "Optional short job title"},
                    },
                    "required": ["task"],
                },
            },
            {
                "name": "recall_voice_memory",
                "description": "Search Prisma's long-term Knowledge Graph and past SQLite conversation history mid-call to recall facts, preferences, or prior tasks.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "query": {"type": "STRING", "description": "Topic, keyword, or entity to recall from memory"},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "manage_all_settings",
                "description": "Inspect or modify ANY Prisma setting (system, timezone, voice, visualizer, saved models, loops, avatar, wallpaper, UI theme/lang) or open & highlight any Settings section on screen (`open_ui`). Factory reset is blocked.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "action": {"type": "STRING", "description": "read_all | open_ui | fill_ui | list_ui_targets | set_system | set_profile | set_profile_avatar | set_wallpaper | set_voice | set_capability_loop | set_saved_model | set_ui"},
                        "target": {"type": "STRING", "description": "UI section or capability (timezone, avatar, wallpaper, voice, visualizer, models, saved_models, capability_loops, bots, mcp, security, update, dev_mode, tunnel, autostart, cron, about)"},
                        "section": {"type": "STRING"},
                        "key": {"type": "STRING"},
                        "value": {"type": "STRING"},
                        "profile_id": {"type": "STRING"},
                        "data_json": {"type": "STRING"},
                        "open_ui": {"type": "BOOLEAN"},
                    },
                    "required": ["action"],
                },
            },
            {
                "name": "ask_prisma_deep_think",
                "description": "Escalate a complex reasoning, research, calculation, or multi-step verification question to Prisma's full text LLM + tools and get an accurate verified answer back.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "question": {"type": "STRING", "description": "Full question or verification request"},
                    },
                    "required": ["question"],
                },
            },
        ]

        # v136: Auto-bridge any enabled MCP tools (mcp__*) into Gemini Live functionDeclarations
        def _to_gemini_schema(node: Any) -> Any:
            if not isinstance(node, dict):
                return node
            out: dict[str, Any] = {}
            for k, v in node.items():
                if k in ("additionalProperties", "$schema", "default", "title"):
                    continue
                if k == "type" and isinstance(v, str):
                    out[k] = v.upper()
                elif k == "properties" and isinstance(v, dict):
                    out[k] = {pk: _to_gemini_schema(pv) for pk, pv in v.items()}
                elif k == "items" and isinstance(v, dict):
                    out[k] = _to_gemini_schema(v)
                else:
                    out[k] = v
            return out

        try:
            seen_names = {t["name"] for t in tools_decl}
            for sc in self.registry.get_schemas_for_role(pid):
                fn = sc.get("function") if isinstance(sc, dict) else None
                if not isinstance(fn, dict):
                    continue
                tname = str(fn.get("name") or "")
                if not tname.startswith("mcp__") or tname in seen_names:
                    continue
                seen_names.add(tname)
                params = _to_gemini_schema(fn.get("parameters") or {"type": "OBJECT", "properties": {}})
                tools_decl.append({
                    "name": tname,
                    "description": str(fn.get("description") or tname)[:500],
                    "parameters": params,
                })
        except Exception:
            pass
        ws_url = (
            "wss://generativelanguage.googleapis.com/ws/"
            "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
        )
        return {
            "ok": True,
            "profile_id": pid,
            "mode": cfg.get("mode", "hybrid"),
            "provider": cfg.get("provider", "gemini_live"),
            "model": model,
            "voice_name": _v_norm,
            "voice_gender": _v_gender,
            "lang": lang,
            "auto_speak": bool(cfg.get("auto_speak", True)),
            "barge_in": bool(cfg.get("barge_in", True)),
            "has_key": bool(api_key),
            "api_key": api_key,
            "ws_url": ws_url,
            "system_instruction": sys_inst,
            "tools": [{"functionDeclarations": tools_decl}, {"googleSearch": {}}],
            "voice_memory_stats": voice_mem_stats,
        }

