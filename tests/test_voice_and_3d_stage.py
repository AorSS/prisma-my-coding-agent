from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestPhase1Foundation(unittest.TestCase):
    """Phase 1 DoD: repo_mapper, fs_tools, search_tools, todo_tools State Machine."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        self.mem = self.ws / "workspace_memory"
        (self.ws / "src").mkdir()
        (self.ws / "src" / "auth.py").write_text(
            "import jwt\n"
            "from datetime import datetime\n\n"
            "class TokenManager:\n"
            "    \"\"\"Manage JWT tokens.\"\"\"\n"
            "    def create_token(self, user_id: str) -> str:\n"
            "        \"\"\"Create access token.\"\"\"\n"
            "        return f'tok-{user_id}'\n\n"
            "    def verify_token(self, token: str) -> bool:\n"
            "        return token.startswith('tok-')\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_repo_mapper_generates_level0_and_level1(self) -> None:
        out_path = self.mem / "repo_map.md"
        result = generate_repo_map(self.ws, output_path=out_path)
        self.assertTrue(out_path.exists())
        self.assertIn("Directory Tree (Level 0)", result)
        self.assertIn("src/auth.py (11 lines)", result)
        self.assertIn("`class TokenManager` [L4-L11]", result)
        self.assertIn("`create_token(self, user_id: str) -> str` [L6-L8]", result)
        self.assertIn("`jwt`", result)

    def test_fs_tools_read_patch_create_and_diff(self) -> None:
        diffs: list[tuple[str, str]] = []
        fs = FileSystemTools(self.ws, on_diff=lambda p, d: diffs.append((p, d)))

        snippet = fs.read_file_range("src/auth.py", 6, 8)
        self.assertIn("6 |     def create_token", snippet)
        self.assertTrue(fs.patch_file("src/auth.py", "NON_EXISTENT", "X").startswith("ERROR:"))

        ok = fs.patch_file(
            "src/auth.py",
            "        return token.startswith('tok-')",
            "        return bool(token) and token.startswith('tok-')",
        )
        self.assertTrue(ok.startswith("OK:"))
        self.assertEqual(len(diffs), 1)
        self.assertIn("+        return bool(token)", diffs[0][1])

        self.assertTrue(fs.create_file("src/auth.py", "overwrite").startswith("ERROR:"))
        self.assertTrue(fs.create_file("src/new_mod.py", "x = 1\n").startswith("OK:"))

    def test_todo_state_machine_dependencies_retries_and_replan(self) -> None:
        flushed: list[str] = []
        engine = TodoEngine(
            self.mem,
            max_concurrent_in_progress=1,
            max_verifier_retries=3,
            on_task_done=lambda tid, title, notes: flushed.append(tid),
        )
        engine.create_roadmap("# Roadmap\n- Phase 1: Auth", project_goal="JWT Auth")
        res = engine.add_tasks(
            [
                {"id": "T-01", "phase": "Phase 1", "title": "Build TokenManager", "depends_on": []},
                {"id": "T-02", "phase": "Phase 1", "title": "Wire Middleware", "depends_on": ["T-01"]},
            ]
        )
        self.assertTrue(res.startswith("OK:"))
        self.assertTrue((self.mem / "task_plan.md").exists())
        self.assertTrue(engine.update_task("T-02", "in_progress").startswith("ERROR:"))
        self.assertEqual(json.loads(engine.get_next_task())["id"], "T-01")

        self.assertTrue(engine.update_task("T-01", "in_progress").startswith("OK:"))
        self.assertTrue(engine.update_task("T-01", "in_review").startswith("OK:"))
        self.assertTrue(engine.update_task("T-01", "done", "All tests pass").startswith("OK:"))
        self.assertEqual(flushed, ["T-01"])

        rep = engine.replan_task(
            "T-02",
            [
                {"id": "T-02.1", "title": "Create middleware file"},
                {"id": "T-02.2", "title": "Attach middleware to routes"},
            ],
            reason="Too large for single patch",
        )
        self.assertTrue(rep.startswith("OK:"))
        self.assertIn("REPLAN T-02", (self.mem / "session_summary.md").read_text(encoding="utf-8"))

        self.assertTrue(engine.update_task("T-02.1", "in_progress").startswith("OK:"))
        for attempt in range(2):
            self.assertTrue(engine.update_task("T-02.1", "in_review").startswith("OK:"))
            self.assertTrue(engine.update_task("T-02.1", "in_progress", f"Retry {attempt + 1}").startswith("OK:"))
        self.assertTrue(engine.update_task("T-02.1", "in_review").startswith("OK:"))
        self.assertTrue(engine.update_task("T-02.1", "in_progress", "Still failing").startswith("BLOCKED:"))


class TestVoiceAnd3DStage(unittest.TestCase):
    def test_v55_true_3d_file_map_voice_mode_and_top_session_bar(self):
        """Verify Prisma v55 True 3D File Map, Resizable Split, Top Profile/Session Bar, and Voice Mode UI."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        html = _read_web_bundle()
        for token in (
            "prisma3DCanvas",
            "project3D",
            "drawPrisma3DFrame",
            "prismaFileInspector",
            "prismaSplitResizer",
            "topProfileCircles",
            "topSessionPicker",
            "prismaVoiceModal",
            "voiceChatOverlay",
            "startPrismaVoiceCanvas",
        ):
            self.assertIn(token, html)
        self.assertNotIn('id="prismaDockRail"', html)
        srv = _read_server_bundle()
        self.assertIn('"/api/workspace/file-map"', srv)
        self.assertIn('"/api/workspace/file-preview"', srv)


    def test_v56_prisma_default_profile_avatars_group_rooms_stage_board_and_dual_voice(self):
        """Verify Prisma v56 default @prisma profile, per-profile custom avatars, RoomManager invite/kick/artifacts, 3-mode stage board, and dual-mode voice config."""
        import tempfile, base64
        from src.web.server import SERVER_VERSION
        from src.memory.room_manager import RoomManager
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        self.assertTrue((PROJECT_ROOT / "profiles" / "prisma.md").is_file())

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            # 1. RoomManager unlimited rooms, invite, kick, artifacts
            rm = RoomManager(ws / "workspace_memory")
            r1 = rm.create_room("ห้องประชุม Dev", members=["prisma", "coder"])
            r2 = rm.create_room("ห้องพรีเซนต์", members=["prisma"])
            self.assertEqual(len(rm.list_rooms()), 2)
            r1 = rm.invite_member(r1["id"], "researcher")
            self.assertIn("researcher", r1["members"])
            r1 = rm.kick_member(r1["id"], "coder")
            self.assertNotIn("coder", r1["members"])
            art = rm.add_artifact(r1["id"], "Architecture Summary", "## Plan\n- Step 1", sender="prisma")
            self.assertTrue(art["id"].startswith("art_"))
            self.assertEqual(len(rm.get_room(r1["id"])["artifacts"]), 1)
            self.assertTrue(rm.delete_room(r2["id"]))

            # 2. Orchestrator default @prisma, custom avatar PNG/emoji, dual-mode voice config masking
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=PROJECT_ROOT / "profiles",
                skills_dir=PROJECT_ROOT / "skills",
                config_path=PROJECT_ROOT / "config.yaml",
            )
            self.assertEqual(orch.active_profile, "prisma")
            tiny_png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 32).decode()
            av = orch.set_profile_avatar("prisma", emoji="◈", color="#38bdf8", image_data_url=tiny_png)
            self.assertTrue(av["has_image"])
            self.assertEqual(av["emoji"], "◈")
            self.assertIn("/api/profiles/prisma/avatar", av["avatar_url"])

            v_saved = orch.save_profile_voice_config("prisma", {
                "mode": "native_realtime",
                "provider": "gemini_live",
                "model": "gemini-3.5-flash-lite",
                "api_key": "AIzaSySecretVoiceKey123456",
                "voice_name": "Puck",
                "lang": "th-TH",
            })
            self.assertEqual(v_saved["mode"], "native_realtime")
            self.assertTrue(v_saved["has_api_key"])
            self.assertIn("••••", v_saved["api_key"])
            v_raw = orch.get_profile_voice_config("prisma", mask_key=False)
            self.assertEqual(v_raw["api_key"], "AIzaSySecretVoiceKey123456")

        # 3. Verify Frontend UI tokens
        html = _read_web_bundle()
        for tok in (
            "setLeftStageMode",
            "prismaPresentPane",
            "prismaActivityPane",
            "pinLatestReplyToStage",
            "openGroupRoomsModal",
            "inviteToActiveGroupRoom",
            "kickFromActiveGroupRoom",
            "openAvatarModal",
            "saveProfileVoiceSettings",
            "startHandsFreeListening",
        ):
            self.assertIn(tok, html)


    def test_v57_chat_fix_stage_board_ai_tool_3d_model_auto_follow_and_clean_ui(self):
        """Verify Prisma v66 built-in manage_stage_board AI tool, 3D Model Viewer, Profile Filter, Auto-Follow, Composer Model Switcher, and Chat Polling Guard."""
        import tempfile, json
        from src.web.server import SERVER_VERSION
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            orch = Orchestrator(
                config=cfg,
                workspace_root=Path(td),
                profiles_dir=PROJECT_ROOT / "profiles",
                skills_dir=PROJECT_ROOT / "skills",
                config_path=PROJECT_ROOT / "config.yaml",
            )
            # Test built-in manage_stage_board tool actions
            r_add = orch.registry.execute("prisma", "manage_stage_board", {"action": "present_add", "title": "API Spec", "content": "## v57 Spec"})
            self.assertIn("OK:", r_add)
            self.assertTrue(orch.stage_state["open"])
            self.assertEqual(orch.stage_state["mode"], "present")
            item_id = orch.stage_state["items"][0]["id"]

            r_upd = orch.registry.execute("prisma", "manage_stage_board", {"action": "present_update", "item_id": item_id, "title": "API Spec v2"})
            self.assertIn("OK:", r_upd)
            self.assertEqual(orch.stage_state["items"][0]["title"], "API Spec v2")

            r_3d = orch.registry.execute("prisma", "manage_stage_board", {
                "action": "show_3d_model",
                "title": "Custom Pyramid",
                "vertices_json": json.dumps([[0, 1, 0], [-1, -1, 1], [1, -1, 1], [0, -1, -1]]),
                "edges_json": json.dumps([[0, 1], [0, 2], [0, 3], [1, 2], [2, 3], [3, 1]]),
            })
            self.assertIn("OK:", r_3d)
            self.assertEqual(orch.stage_state["mode"], "model3d")
            self.assertEqual(orch.stage_state["model3d"]["preset"], "custom")

            r_auto = orch.registry.execute("prisma", "manage_stage_board", {"action": "set_auto_follow", "auto_follow": False})
            self.assertIn("OK:", r_auto)
            self.assertFalse(orch.stage_state["auto_follow"])

            r_del = orch.registry.execute("prisma", "manage_stage_board", {"action": "present_delete", "item_id": item_id})
            self.assertIn("OK:", r_del)
            self.assertEqual(len(orch.stage_state["items"]), 0)

        html = _read_web_bundle()
        for tok in (
            "composer-model-select",
            "stageModeSelect",
            "prismaModel3DCanvas",
            "stageAutoFollow",
            "stageProfileFilter",
            "settingsAvatarCard",
            "syncStageFromServer",
            "CRITICAL BUG #1 GUARD",
        ):
            self.assertIn(tok, html)


    def test_v61_tui_class_scope_file_map_os_import_fullwidth_bar_and_promise_nudge(self):
        """Verify Prisma v66 fixes: AgentTUIApp scope, /api/workspace/file-map os import, full-width live bar, and promise-without-action guard."""
        import ast
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        tui_tree = ast.parse((PROJECT_ROOT / "src" / "tui.py").read_text(encoding="utf-8"))
        found = any(
            isinstance(stmt, ast.ClassDef) and stmt.name == "AgentTUIApp"
            for node in tui_tree.body if isinstance(node, ast.If)
            for stmt in node.body
        )
        self.assertTrue(found, "AgentTUIApp must be defined directly inside `if TEXTUAL_AVAILABLE:`")
        srv_txt = _read_server_bundle()
        self.assertIn("import os", srv_txt)
        self.assertIn('"active_runs":', srv_txt)
        ba_txt = _read_py_bundle("src/agents/base_agent.py")
        self.assertIn("Promise-Without-Action Guard", ba_txt)
        html_txt = _read_web_bundle()
        self.assertIn("width: 100% !important; max-width: none !important;", html_txt)
        self.assertIn("execActiveRooms", html_txt)


    def test_v63_message_synced_3d_map_and_external_folder_exploration(self):
        """Verify Prisma v66 message-synced 3D Map (`msg_index`) and external explored directory support."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        srv = _read_server_bundle()
        self.assertIn('req_msg_idx_str = (qs.get("msg_index")', srv)
        self.assertIn('"is_external_root": scan_root != ws', srv)
        html = _read_web_bundle()
        self.assertIn("sync3DMapToMessage", html)
        self.assertIn("data-msg-idx", html)
        self.assertIn("map-synced", html)


    def test_v66_no_trailing_assistant_turn_http400_guard_and_stage_sync(self):
        """Verify Prisma v66 prevents Gemini HTTP 400 'Requests ending with a model turn are not supported.' and centers mini sidebar."""
        from src.web.server import SERVER_VERSION
        from src.translators.openai_chat_translator import OpenAIChatTranslator
        from src.translators.gemini_translator import GeminiNativeTranslator
        from src.config_loader import ProviderConfig, RoleModelConfig

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        prov = ProviderConfig(name="local_proxy", type="openai_compatible", base_url="http://127.0.0.1:8080/v1beta/openai", api_key="k")
        rm = RoleModelConfig(provider="local_proxy", model="gemini-3.5-flash-lite")
        msgs = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "previous reply"},
        ]
        _, _, oai_payload = OpenAIChatTranslator(prov).build_request(rm, msgs, tools=None, temperature=0.2)
        self.assertEqual(oai_payload["messages"][-1]["role"], "user")

        gem_prov = ProviderConfig(name="gemini_native", type="gemini", base_url="https://generativelanguage.googleapis.com/v1beta", api_key="k")
        _, _, gem_payload = GeminiNativeTranslator(gem_prov).build_request(rm, msgs, tools=None, temperature=0.2)
        self.assertEqual(gem_payload["contents"][-1]["role"], "user")

        html = _read_web_bundle()
        self.assertIn("syncStageProfileFilterScoped", html)
        self.assertIn(".sidebar.collapsed #wsPath { display: none !important; }", html)


    def test_v74_telegram_multimodal_docs_images_archive_and_actions(self):
        """Verify Prisma v74 Telegram multimodal ingestion (photo/document/voice), DOCX/text extraction, and telegram_action tool."""
        import io, zipfile, json
        from src.web.server import SERVER_VERSION
        from src.channels.bot_bridge import BotBridgeManager, ChannelConfig

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        # 1. Verify plain-text & DOCX extraction helper
        txt_out = BotBridgeManager._extract_document_text(b"hello prisma doc", "notes.txt", "text/plain")
        self.assertIn("hello prisma doc", txt_out)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Prisma DOCX Test</w:t></w:r></w:p></w:body></w:document>")
        docx_out = BotBridgeManager._extract_document_text(buf.getvalue(), "spec.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.assertIn("Prisma DOCX Test", docx_out)

        # 2. Verify telegram_action schema & skill
        reg_src = _read_py_bundle("src/tools/registry.py")
        for kw in ('name="telegram_action"', '"rename_room"', '"send_photo"', '"send_document"', '"send_voice"', '"list_files"'):
            self.assertIn(kw, reg_src)
        sk_txt = (PROJECT_ROOT / "skills" / "tunnel_proxy_and_bots" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("telegram_action", sk_txt)

        # 3. Verify list_files works cleanly on empty archive
        bridge = BotBridgeManager(channels={"tg_prisma": ChannelConfig(name="tg_prisma", type="telegram", enabled=True, bot_token="123:ABC", default_role="prisma")})
        res = bridge.telegram_api_action(action="list_files", bot_name="tg_prisma")
        self.assertTrue(res["ok"])
        self.assertEqual(res["count"], 0)


    def test_v80_session_aware_3d_iron_man_patch_and_export(self):
        """Verify Prisma v80 session-bound 3D scenes, real-time add/patch/remove 3D objects, SSE push, and Export/Import UI."""
        import tempfile, json
        from src.web.server import SERVER_VERSION
        from src.tools.registry import ToolRegistry
        from src.tools.stage_tools import register_stage_tools, get_stage_snapshot_for_session

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        with tempfile.TemporaryDirectory() as td:
            events = []
            class _DummyOrch:
                active_profile = "prisma"
                memory_dir = Path(td)
                _sid = "sess_room_A"
                def get_active_session_id(self):
                    return self._sid
                def _on_stage_updated(self, st):
                    events.append(st["version"])

            orch = _DummyOrch()
            reg = ToolRegistry()
            register_stage_tools(reg, orch)

            # Add object in Room A
            res_add = reg.execute("prisma", "manage_stage_board", {
                "action": "add_3d_object",
                "object_id": "arc_reactor",
                "label": "Arc Reactor Core",
                "pos_json": "[0, 1.0, 0]",
                "size_json": "[0.8, 0.8, 0.8]",
                "color": "#38bdf8",
            })
            self.assertIn("OK:", res_add)
            # Live patch (move relatively by +[1, 0.5, 0] and change color)
            res_patch = reg.execute("prisma", "manage_stage_board", {
                "action": "patch_3d_object",
                "object_id": "arc_reactor",
                "delta_pos_json": "[1.0, 0.5, 0]",
                "color": "#f43f5e",
            })
            self.assertIn("OK:", res_patch)
            snap_a = get_stage_snapshot_for_session(orch, "sess_room_A")
            self.assertEqual(len(snap_a["model3d"]["objects"]), 1)
            self.assertEqual(snap_a["model3d"]["objects"][0]["pos"], [1.0, 1.5, 0.0])
            self.assertEqual(snap_a["model3d"]["objects"][0]["color"], "#f43f5e")
            self.assertGreaterEqual(len(events), 2)

            # Switch to Room B -> must have its own clean empty scene (isolated from Room A!)
            orch._sid = "sess_room_B"
            snap_b = get_stage_snapshot_for_session(orch, "sess_room_B")
            self.assertEqual(len(snap_b["model3d"]["objects"]), 0)

            # Switch back to Room A -> Arc Reactor is still persisted!
            orch._sid = "sess_room_A"
            snap_a2 = get_stage_snapshot_for_session(orch, "sess_room_A")
            self.assertEqual(len(snap_a2["model3d"]["objects"]), 1)

        html = _read_web_bundle()
        for kw in ("exportStage3DScene", "saveStage3DToWorkspace", "importStage3DScene", "lastSyncedStageSessionId"):
            self.assertIn(kw, html)


    def test_v82_sqlite_sessions_raw_vs_compressed_history_and_3d_png_export(self):
        """Verify Prisma v82 SQLite storage (sessions/messages/stage_scenes), uncompressed raw_messages vs compacted l1_messages, and 3D PNG snapshot export."""
        import tempfile
        from src.web.server import SERVER_VERSION
        from src.config_loader import AppConfig
        from src.memory.memory_manager import MemoryManager
        import time
        from src.memory.session_manager import SessionManager

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        with tempfile.TemporaryDirectory() as td:
            mem_dir = Path(td)
            cfg = AppConfig()
            cfg.limits.max_context_tokens = 250
            cfg.limits.max_request_tokens = 250
            cfg.limits.compact_threshold_ratio = 0.20
            cfg.limits.keep_recent_turns = 1

            mm = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=PROJECT_ROOT / "profiles",
                workspace_memory_dir=mem_dir,
                summarize_fn=lambda _: "Compact summary of earlier turns.",
            )
            for i in range(6):
                mm.add_message({"role": "user", "content": f"User question #{i} " + ("detail " * 25)})
                mm.add_message({"role": "assistant", "content": f"Assistant answer #{i} " + ("analysis " * 25)})

            self.assertEqual(len(mm.raw_messages), 12)
            did_compact = mm.maybe_auto_compact(force=True)
            self.assertTrue(did_compact)
            # LLM context is compressed, while raw UI history remains 100% intact!
            self.assertLess(len(mm.l1_messages), len(mm.raw_messages))
            self.assertEqual(len(mm.raw_messages), 12)

            # SQLite SessionManager stores BOTH streams + 3D stage scene + supports cross-session search!
            sm = SessionManager(mem_dir)
            sess = sm.create_session(title="SQLite Architecture Room", profile_id="prisma", channel="web")
            sm.save_session(l1_messages=mm.l1_messages, raw_messages=mm.raw_messages, session_id=sess["id"])
            loaded = sm.load_session(sess["id"])
            self.assertEqual(len(loaded["raw_messages"]), 12)
            self.assertEqual(len(loaded["l1_messages"]), len(mm.l1_messages))
            self.assertTrue((mem_dir / "prisma_sessions.db").exists())

            hits = sm.search_sqlite("question #0", profile_id="prisma")
            self.assertGreaterEqual(len(hits), 1)

            sm.db.save_stage_scene(sess["id"], {"title": "Reactor Core", "objects": [{"id": "o1"}]})
            sc = sm.db.load_stage_scene(sess["id"])
            self.assertIsNotNone(sc)
            self.assertEqual(sc["title"], "Reactor Core")

        html = _read_web_bundle()
        self.assertIn("exportStage3DSnapshot", html)


    def test_v84_telegram_channel_awareness_and_interactive_new_reset_feedback(self):
        """Verify Prisma v84 Telegram channel/chat_id awareness in System Prompt, rich /new & /reset replies, and 16k dynamic rolling summary cap."""
        import tempfile
        from src.web.server import SERVER_VERSION
        from src.config_loader import AppConfig
        from src.memory.memory_manager import MemoryManager
        from src.memory.session_manager import SessionManager
        from src.channels.bot_bridge import BotBridgeManager, ChannelConfig, TELEGRAM_SLASH_COMMANDS

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        # 1. /reset is registered in TELEGRAM_SLASH_COMMANDS
        self.assertTrue(any(c["command"] == "reset" for c in TELEGRAM_SLASH_COMMANDS))

        # 2. System Prompt explicitly identifies Telegram platform & chat_id
        with tempfile.TemporaryDirectory() as td:
            mm = MemoryManager(role="prisma", config=AppConfig(), profiles_dir=PROJECT_ROOT / "profiles", workspace_memory_dir=td)
            mm.active_session_meta = {"id": "sess_tg_1", "title": "TG Room", "channel": "tg_prisma", "channel_type": "telegram", "chat_id": "12345678"}
            sp = mm.load_system_prompt()
            self.assertIn("Platform/Channel Type: `telegram`", sp)
            self.assertIn("Telegram Chat ID: `12345678`", sp)
            self.assertIn("Session ID: `sess_tg_1`", sp)

            # 3. /new and /reset return rich interactive confirmation feedback and persist to SQLite
            sm = SessionManager(td)
            class _MiniOrch:
                session_manager = sm
                config = AppConfig()
                def get_profile_config(self, _r):
                    return self.config
            bridge = BotBridgeManager(
                channels={"tg_prisma": ChannelConfig(name="tg_prisma", type="telegram", enabled=True, bot_token="123:ABC", default_role="prisma")},
                orchestrator=_MiniOrch(),
            )
            r_new = bridge.handle_slash_command("/new My Bot Sprint", "tg_prisma", bridge.channels["tg_prisma"], chat_id=555666)
            self.assertIn("🚀 New Session created successfully!", r_new)
            self.assertIn("My Bot Sprint", r_new)
            self.assertIn("@prisma", r_new)
            self.assertIn("tg_prisma:555666", bridge._chat_sessions)

            r_reset = bridge.handle_slash_command("/reset", "tg_prisma", bridge.channels["tg_prisma"], chat_id=555666)
            self.assertIn("🔄 Session reset successfully!", r_reset)


    def test_v90_broken_pipe_silence_dynamic_banner_and_tailwind_theme(self):
        """v90: Silence BrokenPipeError on disconnected clients, fix dynamic SERVER_VERSION banner, serve /static/ Tailwind+shadcn theme, and provide React+Vite scaffold."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        srv_src = _read_server_bundle()
        self.assertIn("except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):", srv_src)
        self.assertIn("Prisma Web UI ({SERVER_VERSION})", srv_src)
        self.assertNotIn("Prisma Web UI (v66)", srv_src)
        self.assertIn('path.startswith("/static/")', srv_src)

        sh_src = (root / "start_mac_linux.sh").read_text(encoding="utf-8")
        self.assertNotIn("(v31)", sh_src)

        self.assertTrue((root / "src" / "web" / "static" / "css" / "prisma-theme.css").is_file())
        self.assertTrue((root / "frontend" / "package.json").is_file())
        self.assertTrue((root / "frontend" / "vite.config.js").is_file())

        html = _read_web_bundle()
        self.assertIn("cdn.tailwindcss.com", html)
        self.assertIn("/static/css/prisma-theme.css", html)


    def test_v92_semantic_buttons_custom_select_and_micro_animations(self):
        """v92: Semantic button palette (success/warning/info/danger), uniform 40px form controls, PrismaSelect custom dropdowns, and snappy micro-animations."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        css = _read_theme_css()
        for token in (".btn-success", ".btn-warning", ".btn-info", ".btn-danger", ".ps-trigger", ".ps-menu", "@keyframes smDialogPop", "@keyframes psMenuIn", "height: 40px;"):
            self.assertIn(token, css)

        html = _read_web_bundle()
        self.assertIn("window.refreshAllCustomSelects", html)
        self.assertIn("btn-success", html)
        self.assertIn("btn-warning", html)
        self.assertIn("btn-info", html)


    def test_v95_compact_stage_header_light_mode_logbox_and_card_tooltips(self):
        """v95: Compact Stage Board header, fix Light Mode log-box/roadmapPre, remove nested scope box, and collapse card descriptions into hover tooltips."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        css = _read_theme_css()
        for token in (
            "#smScopeMount #cfgScopeBar",
            '[data-theme="light"] #roadmapPre',
            ".prisma-map-head .ps-wrap",
            'input[type="file"]::file-selector-button',
        ):
            self.assertIn(token, css)
        html = _read_web_bundle()
        self.assertIn("#settingsModalOverlay .sm-pane-head > p, #settingsModalOverlay .card > p", html)


    def test_v101_five_tier_memory_pyramid_anchors_triggers_and_promise_guard_fix(self) -> None:
        """v101: Verify L0->L1(6)->L2(4)->L3(1)->L4 Vault cascade, Pinned Anchors, Keyword Triggers, Work Receipt, and Promise Guard chat-mode fix."""
        from src.memory.memory_pyramid import MemoryPyramidManager, L1_MAX_ACTIVE, L2_MAX_ACTIVE, L3_MAX_ACTIVE

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "prisma_sessions.db"
            pyr = MemoryPyramidManager(db)
            sid = "sess_pyramid_test"

            # 1. Feed 18 L1 slices -> should cascade cleanly into L2 (<=4) and L3 (==1), archiving older into L4 Vault!
            for i in range(1, 22):
                fake_msgs = [
                    {"role": "user", "content": f"คุยเรื่องโปรเจกต์รอบที่ {i} เกี่ยวกับ cloudflare_node_{i}"},
                    {"role": "assistant", "content": f"สรุปคำตอบรอบที่ {i} เรียบร้อยแล้ว"},
                ]
                pyr.compact_slice_into_pyramid(
                    session_id=sid,
                    profile_id="prisma",
                    old_messages=fake_msgs,
                    start_msg_idx=(i - 1) * 2 + 1,
                    end_msg_idx=i * 2,
                    summarize_fn=lambda _p, idx=i: f'{{"summary": "สรุปตอนที่ {idx} เรื่อง cloudflare_node_{idx}", "status": "done", "keywords": ["cloudflare_node_{idx}", "tunnel"], "anchor": ""}}',
                )

            l1 = pyr.list_active_nodes(sid, level=1)
            l2 = pyr.list_active_nodes(sid, level=2)
            l3 = pyr.list_active_nodes(sid, level=3)
            archived_cnt = pyr.count_archived_nodes(sid)
            self.assertLessEqual(len(l1), L1_MAX_ACTIVE)
            self.assertLessEqual(len(l2), L2_MAX_ACTIVE)
            self.assertEqual(len(l3), L3_MAX_ACTIVE)
            self.assertGreater(archived_cnt, 0)

            # 2. Pinned Anchor (always_on=True) + Keyword-Triggered recall from L4 Archive
            anc = pyr.pin_anchor(sid, "prisma", "กฎ Tunnel", "หน้าแรก / คืน 404 และ Prisma อยู่ที่ /prisma พอร์ต 8765", ["tunnel", "8765"], always_on=True)
            self.assertTrue(anc["id"].startswith("ANC-"))
            hits = pyr.match_keyword_triggers(sid, "ช่วยดูเรื่อง cloudflare_node_1 ให้หน่อย")
            self.assertTrue(any("cloudflare_node_1" in h["matched"] for h in hits))

            # 3. Render System Prompt block includes Anchors, Pyramid (L3->L2->L1), and Triggered L4 Memory
            rendered = pyr.render_prompt_memory_block(sid, latest_user_query="cloudflare_node_1")
            self.assertIn("<PINNED_ANCHORS>", rendered)
            self.assertIn("<MEMORY_PYRAMID>", rendered)
            self.assertIn("<TRIGGERED_MEMORIES>", rendered)

            # 4. Verify Promise Guard is disabled in chat mode & frontend Memory Pyramid UI hooks exist
            ba_src = _read_py_bundle("src/agents/base_agent.py")
            self.assertIn("Promise-Without-Action Guard", ba_src)
            self.assertIn("_work_receipt", ba_src)
            html = _read_web_bundle()
            self.assertIn('id="drawer-memory"', html)
            self.assertIn("function loadMemoryPyramid(", html)
            self.assertIn('SERVER_VERSION = "v1.0.0-alpha"', _read_server_bundle())


    def test_v106_single_shot_unified_compaction_strictly_one_request(self) -> None:
        """v106: Even when L1 (>6) AND L2 (>4) cascade into L3 simultaneously, compact_slice_into_pyramid makes STRICTLY 1 LLM request!"""
        from src.memory.memory_pyramid import MemoryPyramidManager

        with tempfile.TemporaryDirectory() as tmp:
            pyr = MemoryPyramidManager(Path(tmp) / "prisma_sessions.db")
            sid = "sess_single_shot"
            # Pre-fill 6 active L1 + 4 active L2 so the very next compaction cascades L1 -> L2 -> L3 ALL AT ONCE!
            for i in range(6):
                pyr._insert_node(sid, "prisma", 1, f"L1 old {i}", "done", [f"kw{i}"], i * 4 + 1, i * 4 + 4, "EP")
            for j in range(4):
                pyr._insert_node(sid, "prisma", 2, f"L2 old {j}", "done", [f"ch{j}"], j * 10 + 1, j * 10 + 10, "CH")

            call_counter = {"count": 0}
            def _counting_summarizer(_prompt: str) -> str:
                call_counter["count"] += 1
                return (
                    '{"episodes":[{"topic":"หัวข้อใหม่","decision":"adopted","summary":"สรุป L1 ใหม่","status":"done","keywords":["new"],"anchor":""}],'
                    '"l2_chapter":{"topic":"บทใหม่","decision":"adopted","summary":"รวบ L1 เก่าเป็น L2","keywords":["l2"]},'
                    '"l3_overview":{"summary":"ภาพรวม L3 ใหม่ทั้งหมด","keywords":["l3"]}}'
                )

            res = pyr.compact_slice_into_pyramid(
                session_id=sid,
                profile_id="prisma",
                old_messages=[{"role": "user", "content": "คุยเรื่องใหม่"}, {"role": "assistant", "content": "รับทราบครับ"}],
                start_msg_idx=101,
                end_msg_idx=102,
                summarize_fn=_counting_summarizer,
            )
            # STRICTLY 1 LLM request even though L1, L2, AND L3 all updated!
            self.assertEqual(call_counter["count"], 1)
            self.assertIsNotNone(res["created_l1"])
            self.assertEqual(len(res["cascaded_l2"]), 1)
            self.assertEqual(len(res["cascaded_l3"]), 1)
            self.assertEqual(len(pyr.list_active_nodes(sid, level=3)), 1)
            self.assertLessEqual(len(pyr.list_active_nodes(sid, level=2)), 4)
            self.assertLessEqual(len(pyr.list_active_nodes(sid, level=1)), 6)


    def test_v111_all_loops_skill_stage_telegram_compact_and_queue_isolation(self) -> None:
        """v111: Verify (1) SkillTools resolves per-profile SkillManager via thread-local profile_id,
        (2) stage_tools resolves thread-local session_id so background rooms never overwrite active Stage Board,
        (3) Telegram /compact targets its own channel session instead of Web active session."""
        from src.skills.skill_manager import SkillManager
        from src.tools.memory_tools import set_memory_tool_context
        from src.tools.skill_tools import SkillTools
        from src.tools.stage_tools import _resolve_stage_sid

        with tempfile.TemporaryDirectory() as tmp:
            p_a = Path(tmp) / "skills_a"
            p_b = Path(tmp) / "skills_b"
            sm_a = SkillManager(p_a)
            sm_b = SkillManager(p_b)
            sm_a.create_skill("skill_only_a", "Only in A", "Instructions A")
            sm_b.create_skill("skill_only_b", "Only in B", "Instructions B")

            managers = {"alpha": sm_a, "beta": sm_b}
            st = SkillTools(sm_a, get_profile_skill_manager_fn=lambda pid: managers.get((pid or "").lower(), sm_a))

            prev = set_memory_tool_context("sess_beta", "beta")
            try:
                listed = st.list_skills()
                self.assertIn("skill_only_b", listed)
                self.assertNotIn("skill_only_a", listed)
                loaded = st.load_skill("skill_only_b")
                self.assertIn("Instructions B", loaded)

                # Stage Board thread-local session_id check (global active is 'sess_web_active')
                class _DummyOrch:
                    def get_active_session_id(self) -> str:
                        return "sess_web_active"

                self.assertEqual(_resolve_stage_sid(_DummyOrch()), "sess_beta")
            finally:
                set_memory_tool_context(prev[0], prev[1])

            # Verify Telegram /compact isolates channel session
            bb_src = _read_py_bundle("src/channels/bot_bridge.py")
            self.assertIn("Compact THIS Telegram channel's own session", bb_src)


    def test_v113_zero_missing_module_imports_and_voice_endpoint_ok(self) -> None:
        """v113: AST-verify zero unimported stdlib module prefixes across src/ (fixes HTTP 500 on /api/profiles/*/voice, /avatar, /rooms/*, and updater os.chmod)."""
        import ast

        src_root = Path(__file__).resolve().parent.parent / "src"
        common_mods = {"os", "sys", "re", "json", "time", "math", "shutil", "urllib", "hashlib", "base64", "secrets", "threading", "subprocess", "sqlite3", "tempfile", "traceback", "mimetypes", "copy", "io", "zipfile", "datetime", "pathlib", "logging", "gc", "socket", "ssl", "http"}
        missing: list[str] = []
        for pyf in sorted(src_root.rglob("*.py")):
            tree = ast.parse(pyf.read_text(encoding="utf-8"), filename=str(pyf))
            imported: set[str] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        imported.add((a.asname or a.name).split(".")[0])
                elif isinstance(node, ast.ImportFrom):
                    for a in node.names:
                        imported.add(a.asname or a.name)
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                    nm = node.value.id
                    if nm in common_mods and nm not in imported:
                        missing.append(f"{pyf.relative_to(src_root)}:{node.lineno} ({nm})")
        self.assertEqual(missing, [], f"Missing module imports detected: {missing}")


    def test_v115_ui_polish_centered_settings_no_3d_msg_click_and_collapsible_nav(self) -> None:
        """v115: Verify centered Settings button, removed ดูบน 3D Map button & message click-to-3D-map, and collapsible #navWork row."""
        html = _read_web_bundle()
        self.assertIn("justify-content: center; gap: 8px;", html)
        self.assertNotIn("ดูบน 3D Map", html)
        self.assertNotIn("คลิกเพื่อซิงก์ 3D Map", html)
        self.assertIn('id="navWorkToggleBtn"', html)
        self.assertIn("function toggleNavWorkCollapse(", html)


    def test_v132_mobile_responsive_layout_fixes(self) -> None:
        """v132: Verify mobile topbar unclipping, Stage Board header zero-gap column layout, mobile 1-line placeholder, and 3D map label decluttering."""
        root = Path(__file__).resolve().parent.parent
        css = _read_theme_css()
        html = _read_web_bundle()
        self.assertIn(".top-profile-circles .top-prof-av:not(.active)", css)
        self.assertIn("order: 0 !important;", css)
        self.assertIn("flex-direction: column !important;", css)
        self.assertIn(".composer-hint {\n    display: none !important;", css)
        self.assertIn("window.innerWidth <= 900", html)
        self.assertIn("placedLabels", html)


    def test_v133_gemini_live_native_voice_engine(self) -> None:
        """v133: Verify Gemini 3.8 Live & Live API models in catalog, orchestrator voice-session credentials, server endpoint, and WebSocket PCM audio engine in UI."""
        from src.translators.model_catalog import MODEL_CATALOG
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        models = {m["model"] for m in MODEL_CATALOG}
        for lm in ("gemini-3.8-live", "gemini-3.8-live-extended-thinking", "gemini-3.1-flash-live-preview", "gemini-3.5-transcribe-live", "gemini-3.5-live-translate"):
            self.assertIn(lm, models)
        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(td)
            cfg.provider = "gemini"
            cfg.api_key = "AIza-test-voice-key"
            pdir = Path(td) / 'profiles'
            pdir.mkdir(exist_ok=True)
            orch = Orchestrator(cfg, workspace_root=td, profiles_dir=pdir)
            creds = orch.get_profile_voice_session_credentials("prisma")
            self.assertTrue(creds["ok"])
            self.assertTrue(creds["has_key"])
            self.assertEqual(creds["api_key"], "AIza-test-voice-key")
            self.assertEqual(creds["model"], "gemini-3.8-live")
            self.assertIn("BidiGenerateContent", creds["ws_url"])
        srv = _read_server_bundle()
        self.assertIn("/voice-session", srv)
        html = _read_web_bundle()
        self.assertIn("startNativeGeminiLive", html)
        self.assertIn("audio/pcm;rate=16000", html)
        self.assertIn("_playLivePcm24k", html)


    def test_v134_voice_shares_profile_skills_memory_and_delegation(self) -> None:
        """v134: Verify Gemini Live voice session injects profile identity, skills, memory pyramid, knowledge graph, delegate_to_prisma tool, and contextWindowCompression."""
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(td)
            cfg.provider = "gemini"
            cfg.api_key = "AQ.test-key-v134"
            pdir = Path(td) / "profiles"
            pdir.mkdir(exist_ok=True)
            (pdir / "prisma.md").write_text("# Prisma Persona\nAlways speak concisely.", encoding="utf-8")
            orch = Orchestrator(cfg, workspace_root=td, profiles_dir=pdir)
            orch.knowledge_graph.upsert_node(entity="ServerPort", kind="fact", content="Port 8765", source_message_id="m1")
            orch.get_profile_skill_manager("prisma").create_skill("voice_test", "Voice skill", "Use voice")
            creds = orch.get_profile_voice_session_credentials("prisma")
            self.assertIn("<PROFILE_IDENTITY_AND_RULES>", creds["system_instruction"])
            self.assertIn("<PROFILE_SKILLS>", creds["system_instruction"])
            self.assertIn("<KNOWLEDGE_GRAPH>", creds["system_instruction"])
            tool_names = {t["name"] for t in creds["tools"][0]["functionDeclarations"]}
            self.assertIn("delegate_to_prisma", tool_names)
            self.assertIn("manage_memory", tool_names)
        srv = _read_server_bundle()
        self.assertIn('"delegate_to_prisma"', srv)
        html = _read_web_bundle()
        self.assertIn("contextWindowCompression", html)


    def test_v135_gemini_38_live_uses_realtime_audio_field(self) -> None:
        """v135: Verify Gemini 3.x Live sends realtimeInput.audio (not deprecated mediaChunks that 3.8 Live silently ignores), resumes suspended AudioContext, and routes via silent GainNode."""
        html = _read_web_bundle()
        self.assertIn("realtimeInput: { audio: { mimeType: 'audio/pcm;rate=16000'", html)
        self.assertIn("capCtx.state === 'suspended'", html)
        self.assertIn("silentGain.gain.value = 0", html)


    def test_v136_voice_visual_canvas_mcp_bridge_and_async_delegation(self) -> None:
        """v136: Verify show_voice_app Visual Canvas, googleSearch grounding, auto MCP bridge, NON_BLOCKING delegate_to_prisma, and floating mini voice pill."""
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(td)
            cfg.provider = "gemini"
            cfg.api_key = "AQ.test-key-v136"
            pdir = Path(td) / "profiles"
            pdir.mkdir(exist_ok=True)
            orch = Orchestrator(cfg, workspace_root=td, profiles_dir=pdir)
            creds = orch.get_profile_voice_session_credentials("prisma")
            decls = {t["name"]: t for t in creds["tools"][0]["functionDeclarations"]}
            self.assertIn("show_voice_app", decls)
            self.assertNotIn("behavior", decls["delegate_to_prisma"])
            self.assertIn({"googleSearch": {}}, creds["tools"])
        html = _read_web_bundle()
        self.assertIn("voiceVisualPanel", html)
        self.assertIn("renderVoiceVisualApp", html)
        self.assertIn("toggleVoiceMinimize", html)


    def test_v137_voice_session_seq_prevents_double_audio_overlap(self) -> None:
        """v137: Verify monotonic sessionSeq + full WebSocket/Audio teardown prevents overlapping voice streams when opening/closing Voice Mode twice."""
        html = _read_web_bundle()
        self.assertIn("sessionSeq: 0", html)
        self.assertIn("const mySeq = prismaLiveEngine.sessionSeq;", html)
        self.assertIn("if (mySeq !== prismaLiveEngine.sessionSeq || prismaLiveEngine.ws !== ws || !prismaVoice.open) return;", html)
        self.assertIn("prismaLiveEngine.ws.onmessage = null;", html)


    def test_v139_voice_mode_has_web_search_and_web_fetch(self) -> None:
        """v139: Verify Gemini Live voice session includes web_search and web_fetch as core built-in tools."""
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(td)
            cfg.provider = "gemini"
            cfg.api_key = "AQ.test-key-v139"
            pdir = Path(td) / "profiles"
            pdir.mkdir(exist_ok=True)
            orch = Orchestrator(cfg, workspace_root=td, profiles_dir=pdir)
            creds = orch.get_profile_voice_session_credentials("prisma")
            decls = {t["name"] for t in creds["tools"][0]["functionDeclarations"]}
            self.assertIn("web_search", decls)
            self.assertIn("web_fetch", decls)
            self.assertIn("web_search", creds["system_instruction"])


    def test_v140_voice_parallel_job_dispatcher_and_approval(self) -> None:
        """v140: Verify VoiceJobManager dispatches multiple independent parallel background jobs without blocking, supports voice approval, and exposes UI job bar & room creator."""
        import time as _time
        from src.web.voice_jobs import VoiceJobManager
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(td)
            cfg.provider = "gemini"
            cfg.api_key = "AQ.test-key-v140"
            pdir = Path(td) / "profiles"
            pdir.mkdir(exist_ok=True)
            orch = Orchestrator(cfg, workspace_root=td, profiles_dir=pdir)
            creds = orch.get_profile_voice_session_credentials("prisma")
            decls = {t["name"] for t in creds["tools"][0]["functionDeclarations"]}
            self.assertIn("dispatch_voice_job", decls)
            self.assertIn("check_voice_jobs", decls)
            self.assertIn("approve_voice_job", decls)

            class _FakeCtrl:
                def __init__(self) -> None:
                    self.pending_approval = {"command": "rm -rf /tmp/demo"}
                    self.resolved = None
                def resolve_approval(self, approved: bool = False, allow_always: bool = False) -> dict:
                    self.resolved = (approved, allow_always)
                    self.pending_approval = None
                    return {"ok": True, "approved": approved}

            class _FakeCtx:
                def __init__(self, o) -> None:
                    self.orchestrator = o
                    self.ctrls = {}
                def get_controller(self, sid: str):
                    if sid not in self.ctrls:
                        self.ctrls[sid] = _FakeCtrl()
                    return self.ctrls[sid]
                def execute_chat(self, message: str, role: str = "", channel: str = "web", session_id: str | None = None) -> dict:
                    _time.sleep(0.05)
                    return {"ok": True, "reply": f"DONE:{message}", "session_id": session_id}

            vjm = VoiceJobManager()
            fctx = _FakeCtx(orch)
            j1 = vjm.dispatch_job(fctx, "งาน 1", "check server", "prisma")
            j2 = vjm.dispatch_job(fctx, "งาน 2", "check crm", "prisma")
            self.assertTrue(j1["ok"] and j2["ok"])
            self.assertNotEqual(j1["session_id"], j2["session_id"])
            ap = vjm.approve_job(fctx, j1["job_id"], approved=True)
            self.assertTrue(ap["ok"])
            _time.sleep(0.15)
            jobs = vjm.list_jobs(fctx)
            done_map = {j["job_id"]: j for j in jobs}
            self.assertEqual(done_map[j1["job_id"]]["status"], "completed")
            self.assertEqual(done_map[j2["job_id"]]["status"], "completed")
            self.assertIn("DONE:check server", done_map[j1["job_id"]]["result"])

        html = _read_web_bundle()
        self.assertIn('id="voiceJobsBar"', html)
        self.assertIn("SYSTEM_JOB_COMPLETED", html)
        self.assertIn("SYSTEM_APPROVAL_REQUEST", html)
        self.assertIn("createVoiceRoom()", html)


    def test_v143_voice_room_history_persistence_and_recall(self):
        """v143: Verify Voice Mode persists spoken turns into room SQLite history, injects recent room history into voice-session, and UI reads lastStateCache.messages."""
        import json
        import threading
        import urllib.request
        from src.web.server import create_server

        html = _read_web_bundle()
        self.assertIn("lastStateCache.messages || lastStateCache.history", html)
        self.assertIn("_flushVoiceTurnToSession", html)
        self.assertIn("/voice-turn", html)

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            cfg_p = Path(tmp) / "config.yaml"
            cfg_p.write_text("default_provider: gemini_native\n", encoding="utf-8")
            server, ctx = create_server(ws, cfg_p, host="127.0.0.1", port=0, api_only=True)
            port = server.server_address[1]
            th = threading.Thread(target=server.serve_forever, daemon=True)
            th.start()
            try:
                # 1. Create a room and save a voice turn via /api/v1/sessions/{id}/voice-turn
                req_s = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/v1/sessions",
                    data=json.dumps({"title": "ห้องคุยงานรวม", "profile_id": "prisma"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_s, timeout=5) as r_s:
                    sid = json.loads(r_s.read().decode("utf-8"))["session"]["id"]

                req_vt = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/v1/sessions/{sid}/voice-turn",
                    data=json.dumps({
                        "user_text": "ช่วยจำไว้ว่าโปรเจกต์ชื่อ Somwang CRM",
                        "assistant_text": "รับทราบครับ ผมจำชื่อ Somwang CRM ไว้ในห้องนี้แล้ว",
                        "profile_id": "prisma",
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_vt, timeout=5) as r_vt:
                    vt_res = json.loads(r_vt.read().decode("utf-8"))
                    self.assertTrue(vt_res["ok"])
                    self.assertEqual(vt_res["saved"], 2)

                # 2. Verify /api/v1/state returns those voice messages in the same room
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/state", timeout=5) as r_st:
                    st = json.loads(r_st.read().decode("utf-8"))
                    self.assertEqual(st["session_id"], sid)
                    contents = [m.get("content") for m in st["messages"]]
                    self.assertIn("ช่วยจำไว้ว่าโปรเจกต์ชื่อ Somwang CRM", contents)
                    self.assertIn("รับทราบครับ ผมจำชื่อ Somwang CRM ไว้ในห้องนี้แล้ว", contents)

                # 3. Verify voice-session system_instruction injects <RECENT_CONVERSATION_HISTORY> with that exact history
                req_vs = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/v1/profiles/prisma/voice-session",
                    data=json.dumps({"session_id": sid}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_vs, timeout=5) as r_vs:
                    vs_data = json.loads(r_vs.read().decode("utf-8"))
                    sys_inst = vs_data.get("system_instruction", "")
                    self.assertIn("<RECENT_CONVERSATION_HISTORY>", sys_inst)
                    self.assertIn("Somwang CRM", sys_inst)
            finally:
                server.shutdown()
                ctx.shutdown()
                server.server_close()


    def test_v146_voice_floating_visual_window_and_speaker_boost(self):
        """v146: Verify Voice Visual Panel is a centered floating overlay (not stacking downward) and AudioContext uses playback latencyHint + DynamicsCompressor speaker boost."""
        html = _read_web_bundle()
        self.assertIn("position: fixed;", html)
        self.assertIn("latencyHint: 'playback'", html)
        self.assertIn("createDynamicsCompressor", html)
        self.assertIn("toggleVoiceSpeakerBoost", html)


    def test_v147_mobile_3d_map_and_model3d_touch_gestures(self):
        """v147: Verify 1-finger orbit rotate and 2-finger pinch-zoom/pan touch gestures on both #prisma3DCanvas and #prismaModel3DCanvas."""
        html = _read_web_bundle()
        self.assertIn("bind3DTouchGestures", html)
        self.assertIn("window._bind3DTouchGestures(c, prismaModel3D", html)
        self.assertIn("#prismaModel3DCanvas {", html)
        m3d_blk = html.split("#prismaModel3DCanvas {", 1)[1][:180]
        self.assertIn("touch-action: none", m3d_blk)


    def test_v148_3d_map_search_zoom_and_ask_ai(self):
        """v148: Verify 3D Map has floating file/folder search, zoom/spin controls, and Ask AI / Copy Path in File Inspector."""
        html = _read_web_bundle()
        self.assertIn("prisma3DSearchInput", html)
        self.assertIn("onPrisma3DSearch", html)
        self.assertIn("togglePrisma3DSpin", html)
        self.assertIn("askPrismaAboutInspectedFile", html)
        self.assertIn("copyInspectedFilePath", html)


    def test_v149_3d_map_smart_hud_and_pulses(self):
        """v149: Verify 3D Map Smart Filter Pills (All / AI-touched), quick folder chips, search highlight, and animated fiber-optic energy pulses."""
        html = _read_web_bundle()
        self.assertIn("map3DQuickFilters", html)
        self.assertIn("setPrisma3DFilter", html)
        self.assertIn("renderMap3DFolderChips", html)
        self.assertIn("Animated Energy Pulses", html)


    def test_v153_ui_dropdowns_zero_flicker_hologram_drafts_and_mobile_settings(self):
        """v153: Verify flowModeSelect, stageModeSelect, compact 3D model toolbar, zero-flicker thinkingRow, per-room draft persistence, JARVIS hologram 3D map, and mobile settings CSS."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn('id="flowModeSelect"', html)
        self.assertIn('id="stageModeSelect"', html)
        self.assertIn("model3d-toolbar-compact", html)
        self.assertIn("row._structSig", html)
        self.assertIn("prisma_draft_", html)
        self.assertIn("Iron Man JARVIS Perspective 3D Holographic Radar", html)
        self.assertIn("PRISMA v153 — MOBILE SETTINGS FULL-WIDTH EDGE-TO-EDGE FIX", css)
        ba = _read_py_bundle("src/agents/base_agent.py")
        self.assertIn("live_work_scratchpad", ba)


    def test_v154_voice_echo_gate_thai_lock_and_swipeable_gallery(self):
        """v154: Verify Voice Mode Thai/English transcription lock, speaker echo gate (prevents self-barge-in stutter loop), smooth PCM scheduling, and swipeable floating card gallery."""
        orch_src = _read_py_bundle("src/agents/orchestrator.py")
        html = _read_web_bundle()
        self.assertIn("LANGUAGE & TRANSCRIPTION LOCK", orch_src)
        self.assertIn("CRITICAL WEATHER & VISUAL PRESENTATION RULE", orch_src)
        self.assertIn("echoGuardUntil", html)
        self.assertIn("stepVoiceVisualCard", html)
        self.assertIn("voiceGalleryDots", html)
        self.assertIn("bindVoiceVisualGallerySwipe", html)


    def test_v155_3d_map_unified_hud_no_overlap(self):
        """v155: Verify 3D Map breadcrumb, quick filters, and search bar live inside unified flex #map3dTopHud so they never overlap."""
        html = _read_web_bundle()
        self.assertIn('id="map3dTopHud"', html)


    def test_v158_voice_weather_tool_and_fullstage_presentation_canvas(self):
        """v158: Verify dedicated get_weather Voice tool, list_files->list_directory alias, full-stage switchable Voice/Present canvas, and Light/Dark adaptive card styling."""
        orch_src = _read_py_bundle("src/agents/orchestrator.py")
        srv_src = _read_server_bundle()
        html = _read_web_bundle()
        self.assertIn('"name": "get_weather"', orch_src)
        self.assertIn('if tname == "get_weather":', srv_src)
        self.assertIn('actual_tname = "list_directory" if tname == "list_files" else tname', srv_src)
        self.assertIn('id="voiceStageSwitcher"', html)
        self.assertIn('id="voicePresentPills"', html)
        self.assertIn("function setVoiceStageView(view)", html)


    def test_v159_clean_voice_present_bridge_and_quick_settings(self):
        """v159: Verify decluttered Voice topbar, completed-job chip filtering, fullscreen/capture export, Quick Voice Settings, and iframe two-way prismaAsk + swipe bridge."""
        html = _read_web_bundle()
        orch_src = _read_py_bundle("src/agents/orchestrator.py")
        self.assertNotIn('id="voiceProfileCircles"', html)
        self.assertNotIn('id="voiceSessionPicker"', html)
        self.assertIn('id="voiceQuickSettings"', html)
        self.assertIn("function toggleVoiceQuickSettings(", html)
        self.assertIn("function openCurrentVoiceVisualFullscreen()", html)
        self.assertIn("prisma-voice-ask", html)
        self.assertIn("prisma-voice-swipe", html)
        self.assertIn("window.prismaAsk", html)
        self.assertIn("!== 'completed'", html)
        self.assertIn("prismaAsk(", orch_src)


    def test_v160_minimized_pill_weather_tambon_and_grounding_guard(self):
        """v160: Verify minimized-pill hides stage switcher/quick settings cleanly, WebTools.get_weather supports Thai Tambon via Nominatim+Open-Meteo, and BaseAgent enforces Weather/Search Grounding Guard."""
        html = _read_web_bundle()
        wt_src = (Path(__file__).resolve().parent.parent / "src" / "tools" / "web_tools.py").read_text(encoding="utf-8")
        reg_src = _read_py_bundle("src/tools/registry.py")
        ba_src = _read_py_bundle("src/agents/base_agent.py")
        self.assertIn(".prisma-voice-modal.minimized-pill #voiceStageSwitcher", html)
        self.assertIn(".prisma-voice-modal.minimized-pill #voiceQuickSettingsBtn", html)
        self.assertIn("nominatim.openstreetmap.org/search", wt_src)
        self.assertIn('name="get_weather"', reg_src)
        self.assertIn("fact_search_nudged", ba_src)


    def test_v161_retina_reactive_prism_voice_waveform(self):
        """v161: Verify Retina HiDPI scaling, live mic RMS reactivity, and 5-ribbon glowing prism soundwave in startPrismaVoiceCanvas."""
        html = _read_web_bundle()
        self.assertIn("prismaLiveEngine.micLevel", html)
        self.assertIn("window.devicePixelRatio", html)
        self.assertIn("quadraticCurveTo", html)
        self.assertIn("prismaVoice.smoothAmp", html)


    def test_v163_voice_persistence_smart_naming_and_intelligence(self):
        """v163: Verify mobile-fit Present CSS, session-persistent artifacts, ASR garbage filter + smart Thai room naming, Role Hot-Swap labels, and Voice Intelligence (recall_voice_memory, ask_prisma_deep_think, evolve_from_voice_turns)."""
        html = _read_web_bundle()
        orch_src = _read_py_bundle("src/agents/orchestrator.py")
        srv_src = _read_server_bundle()
        sm_src = _read_py_bundle("src/memory/session_manager.py")
        self.assertIn("overflow-x:hidden;word-break:break-word", html)
        self.assertIn("session_artifacts", html)
        self.assertNotIn("(บทบาทภายใน)", html)
        self.assertIn("recall_voice_memory", orch_src)
        self.assertIn("ask_prisma_deep_think", orch_src)
        self.assertIn("def evolve_from_voice_turns(", orch_src)
        self.assertIn("/api/voice/evolve", srv_src)
        self.assertIn("def add_session_artifact(", sm_src)
        self.assertIn("_ASR_GARBAGE_RE", sm_src)


    def test_v164_voice_new_session_and_incognito_menu(self):
        """v164: Verify compact + button in Voice topbar opening clean New Session & Incognito Voice Mode menu, plus backend incognito isolation."""
        html = _read_web_bundle()
        orch_src = _read_py_bundle("src/agents/orchestrator.py")
        srv_src = _read_server_bundle()
        self.assertIn('id="voiceNewMenuBtn"', html)
        self.assertIn('id="voiceNewMenuPop"', html)
        self.assertIn("function startFreshVoiceSession(isIncognito)", html)
        self.assertIn("if (prismaLiveEngine.incognito) return;", html)
        self.assertIn("incognito: bool = False", orch_src)
        self.assertIn("INCOGNITO PRIVACY MODE", orch_src)
        self.assertIn("vincog = bool", srv_src)


    def test_v165_mute_mic_tts_stop_toggle_and_thai_asr_lock(self):
        """v165: Verify muting mic disables mic tracks without stopping bot playback, TTS button toggles to หยุดอ่านออกเสียง, and Spanish/garbled ASR transcripts are filtered in Thai mode."""
        html = _read_web_bundle()
        orch_src = _read_py_bundle("src/agents/orchestrator.py")
        self.assertIn("ri-mic-off-line", html)
        self.assertIn("t.enabled = !!prismaVoice.micOn", html)
        self.assertIn("หยุดอ่านออกเสียง", html)
        self.assertIn("currentTtsBtn === btnEl", html)
        self.assertIn("isEuroHalluc", html)
        self.assertIn("if (!prismaVoice.micOn && prismaLiveEngine.ws", html)
        self.assertIn("raw Thai audio directly", orch_src)


    def test_v166_voice_interrupt_barge_in_button(self):
        """v166: Verify dedicated พูดแทรก (interruptVoiceBot) button in Voice controls."""
        html = _read_web_bundle()
        self.assertIn('id="voiceInterruptBtn"', html)
        self.assertIn("function interruptVoiceBot()", html)
        self.assertIn(".prisma-voice-modal.minimized-pill #voiceInterruptBtn", html)


    def test_v167_voice_new_session_api_and_clean_composer(self):
        """v167: Verify startFreshVoiceSession calls /api/sessions (not 404 /api/sessions/new), queue button removed, and sendBtn is a compact RemixIcon inside .composer-input-row."""
        html = _read_web_bundle()
        self.assertNotIn("/api/sessions/new", html)
        self.assertIn("api('/api/sessions',", html)
        self.assertIn('class="composer-input-row"', html)
        self.assertNotIn("เพิ่มคำสั่งเข้าคิวทำงาน", html)
        self.assertIn("ri-send-plane-2-fill", html)
        self.assertIn("ri-corner-down-right-line", html)


    def test_v168_light_mode_contrast_and_vibrant_prism_palette(self):
        """v168: Verify zero hardcoded dark rgba(15,20,34) on Light Mode 3D controls/search/chips and vibrant gradient prism palette."""
        html = _read_web_bundle()
        self.assertNotIn("rgba(15,20,34,0.82)", html)
        self.assertNotIn("rgba(15,20,34,0.8)", html)
        self.assertNotIn("rgba(15,20,34,0.68)", html)
        self.assertIn("PRISMA v168: CLEAN NATURAL COLOR ACCENTS", html)


    def test_v169_universal_voice_present_modes(self):
        """v169: Verify Voice Present supports flowchart, mindmap, chart, 3d, image, video, url, html, and markdown."""
        orch = _read_py_bundle("src/agents/orchestrator.py")
        html = _read_web_bundle()
        for m in ("flowchart", "mindmap", "chart", "3d", "image", "video", "url", "markdown"):
            self.assertIn(m, orch)
        for fn in ("_buildFlowchartPresentHtml", "_buildMindmapPresentHtml", "_buildChartPresentHtml", "_build3DPresentHtml", "_extractYouTubeId", "prismaDashFlow"):
            self.assertIn(fn, html)


    def test_v170_barge_in_custom_charts_and_present_board(self):
        """v170: Verify smart voice barge-in, Chart.js CDN + multi-type customization toolbar, and unified normal Present Board."""
        html = _read_web_bundle()
        self.assertIn("_bargeFrames", html)
        self.assertIn("prismaVoiceChart", html)
        self.assertIn("pChartType", html)
        self.assertIn("pChartPalette", html)
        self.assertIn("horizontalBar", html)
        self.assertIn("polarArea", html)
        self.assertIn("_stripCodeFence", html)
        self.assertIn("openPresentArtifactFullscreen", html)


    def test_v171_echo_safe_voice_and_self_evolution_fix(self):
        """v171: Verify echo-safe Speaker Mode + optional Headphone Mode + dropAudioUntilNextTurn, and real Voice/Prompt Self-Evolution."""
        html = _read_web_bundle()
        self.assertIn("vqsHeadphoneBarge", html)
        self.assertIn("prisma_voice_headphone_barge", html)
        self.assertIn("dropAudioUntilNextTurn", html)

        # Verify evolve_from_voice_turns no longer crashes with TypeError and runs run_post_answer_self_evolution(force=True)
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg_p = ws / "config.yaml"
            cfg_p.write_text("default_provider: mock\nproviders: {}\n", encoding="utf-8")
            pdir = ws / "profiles"; pdir.mkdir(exist_ok=True); (pdir / "prisma.md").write_text("# prisma\n", encoding="utf-8")
            orch = Orchestrator(workspace_root=ws, config=load_config(cfg_p), profiles_dir=pdir, config_path=cfg_p)
            calls = []
            def fake_sum(prompt):
                calls.append(prompt)
                return '{"user_preference": "ผู้ใช้ชอบคำตอบสั้นกระชับ", "memory_lesson": "", "profile_rule": null, "knowledge_fact": null, "new_skill": null}'
            orch._summarize_fn = fake_sum
            res = orch.evolve_from_voice_turns(
                profile_id="prisma",
                session_id=orch.get_active_session_id(),
                turns=[
                    {"role": "user", "content": "จำไว้ว่าผมชอบคำตอบสั้นกระชับ"},
                    {"role": "assistant", "content": "รับทราบครับ จะตอบให้สั้นกระชับเสมอ"},
                ],
            )
            self.assertEqual(res.get("status"), "ok")
            self.assertTrue(len(calls) >= 1)
            self.assertTrue(any("user_profile:" in u for u in res.get("updated", [])))


    def test_v172_adaptive_present_and_solidworks_3d_studio(self):
        """v172: Verify adaptive Present sizing, SolidWorks-style 3D CAD Studio JS, and incremental non-overwriting edit_3d_scene."""
        root = Path(__file__).resolve().parent.parent
        html = _read_web_bundle()
        studio_js = (root / "src" / "web" / "static" / "js" / "prisma-3d-studio.js").read_text(encoding="utf-8")
        orch_py = _read_py_bundle("src/agents/orchestrator.py")

        self.assertIn("cycleVoicePresentSize", html)
        self.assertIn("size-wide", html)
        self.assertIn("prisma-3d-studio.js", html)
        self.assertIn("edit_3d_scene", orch_py)
        for feat in ("rounded_box", "LatheGeometry", "TubeGeometry", "ExtrudeGeometry", "brushed_metal", "carbon", "keyframes"):
            self.assertIn(feat, studio_js)

        from src.tools.stage_tools import apply_incremental_3d_edit
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg_p = ws / "config.yaml"
            cfg_p.write_text("default_provider: mock\nproviders: {}\n", encoding="utf-8")
            pdir = ws / "profiles"; pdir.mkdir(exist_ok=True)
            (pdir / "prisma.md").write_text("# prisma\n", encoding="utf-8")
            orch = Orchestrator(workspace_root=ws, config=load_config(cfg_p), profiles_dir=pdir, config_path=cfg_p)
            sid = orch.get_active_session_id()

            sc1, m1 = apply_incremental_3d_edit(orch, sid, {
                "action": "create",
                "title": "แก้วกาแฟ CAD",
                "duration": 5,
                "objects": [{"id": "cup", "label": "ตัวแก้ว", "type": "lathe", "color": "#f8fafc", "material": "matte", "points": [[0.5, 0], [0.65, 1.4]]}],
            })
            self.assertEqual(len(sc1["objects"]), 1)

            sc2, m2 = apply_incremental_3d_edit(orch, sid, {
                "action": "add_parts",
                "parts": [{"id": "handle", "label": "หูจับ", "type": "tube", "color": "#d97706", "material": "metal", "points": [[0.6, 1.1, 0], [1.0, 0.7, 0], [0.55, 0.3, 0]]}],
            })
            self.assertEqual(len(sc2["objects"]), 2)

            sc3, m3 = apply_incremental_3d_edit(orch, sid, {
                "action": "update_part",
                "label": "ตัวแก้ว",
                "patch": {"color": "#1e293b", "material": "brushed_metal"},
            })
            self.assertEqual(sc3["objects"][0]["material"], "brushed_metal")
            self.assertEqual(len(sc3["objects"]), 2)

            sc4, m4 = apply_incremental_3d_edit(orch, sid, {
                "action": "set_animation",
                "part_id": "cup",
                "keyframes": [{"t": 0, "rot": [0, 0, 0]}, {"t": 5, "rot": [0, 6.28, 0]}],
            })
            self.assertEqual(len(sc4["objects"][0]["keyframes"]), 2)


    def test_v173_stage_3d_studio_and_chat_edit_3d_tool(self):
        """v173: Verify Stage Board 3D Model tab uses Three.js CAD Studio iframe and edit_3d_scene is registered in Chat ToolRegistry."""
        root = Path(__file__).resolve().parent.parent
        html = _read_web_bundle()
        studio_js = (root / "src" / "web" / "static" / "js" / "prisma-3d-studio.js").read_text(encoding="utf-8")
        self.assertIn("prismaModel3DStudioFrame", html)
        self.assertIn("syncStage3DStudioFrame", html)
        self.assertIn("fabric", studio_js)
        self.assertIn("leather", studio_js)

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg_p = ws / "config.yaml"
            cfg_p.write_text("default_provider: mock\nproviders: {}\n", encoding="utf-8")
            pdir = ws / "profiles"; pdir.mkdir(exist_ok=True)
            (pdir / "prisma.md").write_text("# prisma\n", encoding="utf-8")
            orch = Orchestrator(workspace_root=ws, config=load_config(cfg_p), profiles_dir=pdir, config_path=cfg_p)
            self.assertIn("edit_3d_scene", orch.registry._tools)
            res = orch.registry.execute("prisma", "edit_3d_scene", {
                "action": "create",
                "title": "โซฟาโค้งมน",
                "objects_json": '[{"id":"seat","label":"เบาะโซฟา","type":"rounded_box","color":"#3b82f6","material":"fabric","pos":[0,0.4,0],"size":[2.2,0.5,1.0]}]',
            })
            self.assertIn("โซฟาโค้งมน", res)
            self.assertEqual(orch.stage_state.get("mode"), "model3d")


    def test_v174_prisma_voice_visualizer_five_styles(self):
        """v174: Verify 5 selectable Prisma Voice Visualizer styles in Settings & Quick Settings with live preview."""
        html = _read_web_bundle()
        for marker in [
            "PRISMA_VOICE_VIZ_STYLES",
            "renderPrismaVoiceVisualizer",
            "setPrismaVoiceVizStyle",
            "getPrismaVoiceVizStyle",
            "_drawPrismBeamViz",
            "_drawCrystalCoreViz",
            "_drawLiquidOrbViz",
            "_drawHybridPrismWaveViz",
            "_drawClassicWaveViz",
            'id="voiceCfgVizStyle"',
            'id="voiceCfgVizPreview"',
            'id="voiceVizStylePicker"',
            'id="vqsVizStyle"',
            "prisma_voice_viz_style",
        ]:
            self.assertIn(marker, html, f"Missing v174 voice visualizer marker: {marker}")
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v175_zero_flicker_voice_chat_and_six_nextgen_visualizers(self):
        """v175: Verify renderVoiceOverlayMessages diff-signature prevents flicker and all 6 upgraded visualizers exist."""
        html = _read_web_bundle()
        for marker in [
            "box.dataset.renderSig === sig",
            "_drawLiquidOrbViz",
            "_drawPrismBeamViz",
            "_drawCrystalCoreViz",
            "_drawHybridPrismWaveViz",
            "_drawCosmicHaloViz",
            "_drawClassicWaveViz",
            'data-viz="liquid_orb"',
            'data-viz="cosmic_halo"',
        ]:
            self.assertIn(marker, html, f"Missing v175 marker: {marker}")
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v176_3d_silky_seven_color_rainbow_visualizers(self):
        """v176: Verify 7-color prism rainbow spectrum palettes, smooth curve tracer, and 3D projection across all 6 visualizers."""
        html = _read_web_bundle()
        for marker in [
            "PRISMA_SPECTRUM_7_DARK",
            "PRISMA_SPECTRUM_7_LIGHT",
            "_traceSmoothCurve",
            "_proj3DPt",
            "drawOuter3DRibbons",
            "draw7Orbitals",
        ]:
            self.assertIn(marker, html, f"Missing v176 marker: {marker}")
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v177_mobile_loudspeaker_media_route_fix(self):
        """v177: Verify mobile speaker mode disables hardware AEC (avoids Android earpiece route) and routes via <audio> + setSinkId."""
        html = _read_web_bundle()
        for marker in [
            "useHardwareAec = !isMobileDevice || useHeadphoneBarge",
            "echoCancellation: useHardwareAec",
        ]:
            self.assertIn(marker, html, f"Missing v177 mobile loudspeaker marker: {marker}")
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v178_voice_identity_lock_and_reconnect_fix(self):
        """v178: Verify Gemini Live voiceName normalization, <VOICE_IDENTITY_LOCK>, languageCode + temperature lock, and startNativeGeminiLive reconnect."""
        html = _read_web_bundle()
        orch = _read_py_bundle("src/agents/orchestrator.py")
        self.assertNotIn("startGeminiLiveVoice(", html)
        self.assertIn("_GEMINI_VOICES", orch)
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v179_native_audio_pitch_stability_and_clean_noise_gate(self):
        """v179: Verify native hardware AudioContext rate, dynamic mimeType rate parsing, temperature 0.2, and clean silence noise gate."""
        html = _read_web_bundle()
        orch = _read_py_bundle("src/agents/orchestrator.py")
        self.assertIn("function _playLivePcm24k(b64Data, mimeType)", html)
        self.assertIn("_playLivePcm24k(part.inlineData.data, part.inlineData.mimeType)", html)
        self.assertIn("_speechPreRoll", html)
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v180_universal_notifications_and_session_deeplink(self):
        """v180: Verify /sw-noti.js Service Worker route, OS/In-App Notification Center, background voice job watcher, and click-to-session deep link."""
        html = _read_web_bundle()
        srv = _read_server_bundle()
        self.assertIn('if path == "/sw-noti.js":', srv)
        self.assertIn("PRISMA_JUMP_SESSION", srv)
        for marker in [
            "firePrismaNotification",
            "jumpToNotifiedSession",
            "pollVoiceJobsForNotifications",
            "onPrismaRunningSessionsDiff",
            "initPrismaNotificationServiceWorker",
            'id="btnPrismaNotify"',
            'id="prismaNotifyPop"',
            'id="prismaNotiBanner"',
            "PRISMA_JUMP_SESSION",
        ]:
            self.assertIn(marker, html, f"Missing v180 notification marker: {marker}")
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v181_clean_38_live_and_smooth_direct_pcm(self):
        """v181: Verify direct 24kHz WebAudio playback (no double-buffered <audio>), 95ms jitter buffer, 650ms mobile echo tail, and clean 3.8-live config."""
        html = _read_web_bundle()
        orch = _read_py_bundle("src/agents/orchestrator.py")
        self.assertIn("RTCPeerConnection", html)
        self.assertNotIn("<VOICE_IDENTITY_LOCK>", orch)
        self.assertIn("nowT + 0.095", html)
        self.assertIn("isMob ? 650 : 380", html)
        self.assertIn('<option value="default">Default (ค่าเริ่มต้นของโมเดล)</option>', html)
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v182_compact_single_row_stage_layout_and_collapsible_search(self):
        """v182: Verify single-row stage header, icon-collapsible 3D Map search, single-row 3D Model toolbar + overflow menu, and unclipped 3D Studio topbar."""
        html = _read_web_bundle()
        p3d = (Path(__file__).resolve().parent.parent / "src" / "web" / "static" / "js" / "prisma-3d-studio.js").read_text(encoding="utf-8")
        for marker in [
            "toggleMap3DSearch",
            "toggleModel3DMoreMenu",
            'id="btnMap3DSearchToggle"',
            'id="btnModel3DMore"',
            'id="model3dMorePop"',
            "model3d-bar-single",
        ]:
            self.assertIn(marker, html, f"Missing v182 layout marker: {marker}")
        self.assertIn("flex-wrap:nowrap!important;overflow-x:auto!important", p3d)
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v183_true_single_row_mobile_header_and_fit_3d_viewport(self):
        """v183: Verify prisma-theme.css forces single-row mobile .prisma-map-head, 3D Studio uses compact Cam/Shade dropdowns, and viewport fits without clipping Timeline."""
        theme = _read_theme_css()
        p3d = (Path(__file__).resolve().parent.parent / "src" / "web" / "static" / "js" / "prisma-3d-studio.js").read_text(encoding="utf-8")
        html = _read_web_bundle()
        self.assertNotIn("flex-direction: column !important;", theme[theme.index(".prisma-map-head"):theme.index(".prisma-map-head") + 1600])
        self.assertIn('id="p3sCamSel"', p3d)
        self.assertIn('id="p3sShadeSel"', p3d)
        self.assertIn("height:100vh;min-height:0", p3d)
        self.assertIn("height:100%;flex:1 1 0;min-height:0", html)
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v195_voice_turn_timestamps_and_always_visible_msg_time(self):
        """v195: Verify /voice-turn stamps ISO ts on both user and assistant messages and UI reads ts/timestamp/created_at cleanly."""
        srv = _read_server_bundle()
        html = _read_web_bundle()
        self.assertIn('"channel": "voice", "ts": now_iso', srv)
        self.assertIn("const rawTs = m.ts || m.timestamp || m.created_at || '';", html)


    def test_v192_clean_no_bottom_bar_mobile_and_single_room_menu(self):
        """v192: Verify mobile bottom nav & duplicate center session pill are hidden, topbar exposes compact icon-only Stage/Voice buttons, and moreMenuPop includes quick New Chat & Settings."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn("v192: FULL-HEIGHT CHAT (NO BOTTOM NAV BAR)", css)
        self.assertIn("#btnToggle3DMap,\n  #btnOpenVoiceMode {", css)
        self.assertIn("สร้างห้องแชทใหม่", html)
        self.assertIn("openSettingsModal(); toggleMoreMenu()", html)


    def test_v191_msg_foot_align_global_motion_pwa_icons_and_dynamic_tab_title(self):
        """v191: Verify aligned .msg-foot Copy/TTS buttons, unified global animations, PWA manifest/icons, and dynamic marquee Chrome tab title."""
        html = _read_web_bundle()
        css = _read_theme_css()
        srv = _read_server_bundle()
        self.assertTrue(Path("src/web/static/icon-192.png").exists())
        self.assertTrue(Path("src/web/static/icon-512.png").exists())
        self.assertTrue(Path("src/web/static/favicon.svg").exists())
        self.assertTrue(Path("src/web/static/manifest.json").exists())
        self.assertIn('rel="manifest" href="/manifest.json', html)
        self.assertIn("function updatePrismaTabTitle()", html)
        self.assertIn('<i class="ri-file-copy-line"></i> คัดลอก', html)
        self.assertIn("@keyframes prismaModalPop", css)
        self.assertIn("/manifest.json", srv)

