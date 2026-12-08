from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestV41HermesBotChannels(unittest.TestCase):
    """Verify v41 Hermes-style Telegram/LINE/FB/Custom bot slash commands, reply-to quoting, mid-run steering, and room renaming."""

    def test_telegram_slash_commands_reply_to_rename_and_steering(self) -> None:
        from src.agents.execution_controller import ExecutionController
        from src.agents.orchestrator import Orchestrator
        from src.channels.bot_bridge import BotBridgeManager, ChannelConfig
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_file = root / "config.yaml"
            cfg_file.write_text(Path("config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "orchestrator.md").write_text("# Orchestrator\n", encoding="utf-8")
            (profiles_dir / "coder.md").write_text("# Coder\n", encoding="utf-8")

            orch = Orchestrator(
                config=load_config(cfg_file),
                workspace_root=root,
                profiles_dir=profiles_dir,
                config_path=cfg_file,
                llm_client=FakeLLMClient([]),
            )
            ctrl = ExecutionController(session_id="ch_telegram")
            bridge = BotBridgeManager(
                channels={"telegram": ChannelConfig(name="telegram", type="telegram", enabled=True, default_role="orchestrator")},
                orchestrator=orch,
                controller_getter=lambda _ch: ctrl,
            )

            # 1. /help slash command returns full menu + quotes message_id
            r_help = bridge.handle_telegram_webhook(
                {"message": {"message_id": 101, "chat": {"id": 555}, "text": "/help"}},
                bot_name="telegram",
                send_reply=False,
            )
            self.assertTrue(r_help["ok"])
            self.assertEqual(r_help["reply_to_message_id"], 101)
            self.assertIn("/rename", r_help["reply"])

            # 2. /profile coder switches channel profile
            r_prof = bridge.handle_telegram_webhook(
                {"message": {"message_id": 102, "chat": {"id": 555}, "text": "/profile coder"}},
                bot_name="telegram",
                send_reply=False,
            )
            self.assertIn("@coder", r_prof["reply"])
            self.assertEqual(bridge.channels["telegram"].default_role, "coder")

            # 3. /rename renames the channel session cleanly
            r_ren = bridge.handle_telegram_webhook(
                {"message": {"message_id": 103, "chat": {"id": 555}, "text": "/rename ห้องแก้บัคระบบ"}},
                bot_name="telegram",
                send_reply=False,
            )
            self.assertIn("ห้องแก้บัคระบบ", r_ren["reply"])

            # 4. Mid-run steering when channel is busy
            bridge._active_runs["telegram:555"] = True
            r_steer = bridge.handle_telegram_webhook(
                {"message": {"message_id": 104, "chat": {"id": 555}, "text": "อย่าลืมเพิ่ม unit test ด้วยนะ"}},
                bot_name="telegram",
                send_reply=False,
            )
            bridge._active_runs["telegram:555"] = False
            self.assertTrue(r_steer.get("steered"))
            self.assertTrue(ctrl.has_steering())


class TestV45SessionPersistenceTimestampsAndHermesTelegram(unittest.TestCase):
    def test_session_persistence_room_switch_restart_and_timestamps(self) -> None:
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        class _DummyLLM:
            def chat(self, model, messages, tools=None, temperature=0.1):
                return LLMResponse(content='ok')
            def summarize(self, model, prompt):
                return 'sum'

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            orch1 = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=PROJECT_ROOT / "profiles",
                skills_dir=PROJECT_ROOT / "skills",
                llm_client=_DummyLLM(),
            )
            s1 = orch1.new_session("Room A")
            orch1.memory.add_message({"role": "user", "content": "จำไว้ว่าโปรเจกต์ชื่อ Alpha"})
            orch1.memory.add_message({"role": "assistant", "content": "รับทราบครับ จำโปรเจกต์ Alpha แล้ว"})
            self.assertTrue(all(m.get("ts") for m in orch1.memory.l1_messages))
            orch1.save_session()

            s2 = orch1.new_session("Room B")
            orch1.memory.add_message({"role": "user", "content": "ห้อง B"})
            orch1.save_session()

            resumed = orch1.resume_session(s1["id"])
            self.assertEqual(len(resumed["l1_messages"]), 2)
            self.assertEqual(len(orch1.memory.l1_messages), 2)
            sys_prompt = orch1.memory.load_system_prompt()
            self.assertIn("ACTIVE SESSION CONTINUITY", sys_prompt)
            self.assertIn("Room A", sys_prompt)

            resumed_again = orch1.resume_session(s1["id"])
            self.assertEqual(len(resumed_again["l1_messages"]), 2)

            orch2 = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=PROJECT_ROOT / "profiles",
                skills_dir=PROJECT_ROOT / "skills",
                llm_client=_DummyLLM(),
            )
            self.assertEqual(orch2.get_active_session_id(), s1["id"])
            self.assertEqual(len(orch2.memory.l1_messages), 2)
            self.assertIn("Alpha", orch2.memory.l1_messages[0]["content"])
            self.assertTrue(orch2.memory.l1_messages[0].get("ts"))

    def test_telegram_hermes_html_choices_callbacks_and_forcereply(self) -> None:
        import threading
        import time
        from src.agents.execution_controller import ExecutionController
        from src.channels.bot_bridge import (
            BotBridgeManager,
            ChannelConfig,
            build_telegram_approval_markup,
            extract_telegram_reply_markup,
            markdown_to_telegram_html,
        )

        md = "สรุปโค้ด:\n```python\ndef hi():\n    return '<a>'\n```\nเสร็จแล้ว **OK**"
        html_out = markdown_to_telegram_html(md)
        self.assertIn('<pre><code class="language-python">', html_out)
        self.assertIn("&lt;a&gt;", html_out)
        self.assertIn("<b>OK</b>", html_out)

        kb_num = extract_telegram_reply_markup("เลือกตัวเลือกที่ต้องการครับ:\n1. สร้างไฟล์ใหม่\n2. แก้ไฟล์เดิม\n3. ยกเลิก")
        self.assertIsNotNone(kb_num)
        flat_cb = [b["callback_data"] for row in kb_num["inline_keyboard"] for b in row]
        self.assertEqual(flat_cb, ["choice:1", "choice:2", "choice:3"])

        kb_yn = extract_telegram_reply_markup("ต้องการให้ดำเนินการต่อเลยไหมครับ?")
        self.assertIsNotNone(kb_yn)
        yn_cb = [b["callback_data"] for row in kb_yn["inline_keyboard"] for b in row]
        self.assertEqual(yn_cb, ["choice:yes", "choice:no"])

        self.assertIsNone(extract_telegram_reply_markup("```text\n1. a\n2. b\n```"))

        appr_kb = build_telegram_approval_markup("appr_123")
        appr_cbs = [b["callback_data"] for row in appr_kb["inline_keyboard"] for b in row]
        self.assertIn("appr:appr_123:allow", appr_cbs)
        self.assertIn("appr:appr_123:always", appr_cbs)
        self.assertIn("appr:appr_123:deny", appr_cbs)

        ctrl = ExecutionController(session_id="ch_telegram")
        seen_prompts: list[str] = []

        def fake_chat(text: str, role: str, atts: list, channel: str = "telegram", on_progress_event=None):
            seen_prompts.append(text)
            if on_progress_event:
                on_progress_event("tool_call", "[orchestrator] -> web_search({'q': 'test'})")
                on_progress_event("tool_result", "[orchestrator] <- web_search (120ms): ok")
            return {"reply": "ผลลัพธ์:\n```bash\necho ok\n```"}

        bridge = BotBridgeManager(
            channels={"telegram": ChannelConfig(name="telegram", type="telegram", enabled=True, bot_token="TEST_TOK")},
            chat_callback=fake_chat,
            controller_getter=lambda ch: ctrl,
        )

        res = bridge.handle_telegram_webhook(
            {"message": {"message_id": 10, "chat": {"id": 99}, "text": "ทดสอบ"}},
            bot_name="telegram",
            send_reply=False,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["tool_progress_shown"], 1)
        self.assertTrue(res["tool_progress_hidden"])

        r_prompt = bridge.handle_telegram_webhook(
            {"message": {"message_id": 11, "chat": {"id": 99}, "text": "/rename"}},
            bot_name="telegram",
            send_reply=False,
        )
        self.assertTrue(r_prompt["slash_command"])
        self.assertTrue((r_prompt.get("reply_markup") or {}).get("force_reply"))

        cb_choice = bridge.handle_telegram_webhook(
            {"callback_query": {"id": "cb1", "data": "choice:2", "message": {"message_id": 12, "chat": {"id": 99}, "text": "เลือก"}}},
            bot_name="telegram",
            send_reply=False,
        )
        self.assertTrue(cb_choice["ok"])
        self.assertEqual(seen_prompts[-1], "2")

        res_holder: list[bool] = []
        t = threading.Thread(target=lambda: res_holder.append(ctrl.request_shell_approval("ls -la", timeout=5.0)))
        t.start()
        time.sleep(0.05)
        cb_appr = bridge.handle_telegram_webhook(
            {"callback_query": {"id": "cb2", "data": "appr:x:allow", "message": {"message_id": 13, "chat": {"id": 99}, "text": "approve?"}}},
            bot_name="telegram",
            send_reply=False,
        )
        t.join(timeout=3.0)
        self.assertTrue(cb_appr["approval_resolved"])
        self.assertEqual(res_holder, [True])


class TestV46SmartUpdaterTelegramPollingAndIsolatedAgentBus(unittest.TestCase):
    def test_safe_smart_updater_preserves_config_memory_and_ngrok_scripts(self) -> None:
        import base64
        import zipfile
        from src.updater import apply_safe_update

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "installed_app"
            (target / "src").mkdir(parents=True)
            (target / "src" / "app.py").write_text("VERSION = 'old'\n", encoding="utf-8")
            (target / "run.py").write_text("# old run\n", encoding="utf-8")
            (target / "config.yaml").write_text("my_secret_key: KEEP_ME_123\n", encoding="utf-8")
            (target / "my_ngrok_tunnel.sh").write_text("#!/bin/bash\nngrok http 8765\n", encoding="utf-8")
            (target / "profiles").mkdir()
            (target / "profiles" / "custom_me.md").write_text("# My Custom Agent\n", encoding="utf-8")
            (target / "workspace_memory").mkdir()
            (target / "workspace_memory" / "user_profile.md").write_text("KEEP USER DATA\n", encoding="utf-8")

            # Build a new release ZIP containing updated code + different default config.yaml
            rel_zip = root / "release_v46.zip"
            with zipfile.ZipFile(rel_zip, "w") as zf:
                zf.writestr("my-coding-agent/src/app.py", "VERSION = 'v46'\n")
                zf.writestr("my-coding-agent/src/new_mod.py", "NEW = True\n")
                zf.writestr("my-coding-agent/run.py", "# new run v46\n")
                zf.writestr("my-coding-agent/config.yaml", "my_secret_key: OVERWRITTEN_BAD\n")
                zf.writestr("my-coding-agent/profiles/orchestrator.md", "# Default\n")

            # Dry-run first
            dry = apply_safe_update(target, source_path=rel_zip, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertEqual(dry["updated_count"], 3)
            self.assertEqual((target / "src" / "app.py").read_text(encoding="utf-8"), "VERSION = 'old'\n")

            # Real update via base64 upload (simulating browser upload)
            b64 = base64.b64encode(rel_zip.read_bytes()).decode("ascii")
            res = apply_safe_update(target, zip_base64=f"data:application/zip;base64,{b64}", dry_run=False)
            self.assertTrue(res["ok"])
            self.assertEqual(res["updated_count"], 3)
            self.assertTrue(Path(res["backup_path"]).exists())

            # Code updated, ALL user data & ngrok script 100% preserved!
            self.assertEqual((target / "src" / "app.py").read_text(encoding="utf-8"), "VERSION = 'v46'\n")
            self.assertTrue((target / "src" / "new_mod.py").exists())
            self.assertIn("KEEP_ME_123", (target / "config.yaml").read_text(encoding="utf-8"))
            self.assertIn("ngrok http 8765", (target / "my_ngrok_tunnel.sh").read_text(encoding="utf-8"))
            self.assertIn("My Custom Agent", (target / "profiles" / "custom_me.md").read_text(encoding="utf-8"))
            self.assertIn("KEEP USER DATA", (target / "workspace_memory" / "user_profile.md").read_text(encoding="utf-8"))

    def test_single_default_profile_strict_isolation_rename_and_inter_agent_bus(self) -> None:
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            prof_dir = ws / "profiles"
            prof_dir.mkdir()
            (prof_dir / "orchestrator.md").write_text("# Default Main Agent\n", encoding="utf-8")
            cfg = load_config(PROJECT_ROOT / "config.yaml")

            class _BusLLM:
                def chat(self, model, messages, tools=None, temperature=0.1):
                    sys_txt = messages[0]["content"] if messages else ""
                    if "Finance Specialist" in sys_txt:
                        return LLMResponse(content="งบเดือนนี้คงเหลือ 50,000 บาทครับ")
                    return LLMResponse(content="รับทราบครับ")
                def summarize(self, model, prompt):
                    return "sum"

            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=PROJECT_ROOT / "skills",
                llm_client=_BusLLM(),
            )
            # 1. Single default profile out of the box
            profs = orch.list_profiles()
            self.assertEqual([p["name"] for p in profs], ["orchestrator"])

            # Store secret preference on orchestrator
            orch.record_user_preference("ความลับของห้องหลัก ORCH_ONLY_SECRET")

            # 2. Create independent profile -> gets its own isolated folder, ZERO bleed from orchestrator
            created = orch.create_profile("finance_bot", "# Finance Specialist\nดูแลบัญชีแยกอิสระ")
            self.assertEqual(created["name"], "finance_bot")
            self.assertTrue((orch.memory_dir / "agents" / "finance_bot" / "memory.md").exists())

            from src.memory.memory_manager import MemoryManager
            fin_mem = MemoryManager(
                role="finance_bot",
                config=cfg,
                profiles_dir=prof_dir,
                workspace_memory_dir=orch.memory_dir,
            )
            fin_prompt = fin_mem.load_system_prompt()
            self.assertIn("Finance Specialist", fin_prompt)
            self.assertNotIn("ORCH_ONLY_SECRET", fin_prompt)

            # 3. Inter-Agent Bus: orchestrator talks to finance_bot across isolated folders!
            agents_txt = orch.agent_bus.list_agents()
            self.assertIn("@finance_bot", agents_txt)
            bus_reply = orch.agent_bus.talk_to_agent("finance_bot", "ช่วยเช็กงบเดือนนี้หน่อย")
            self.assertIn("50,000", bus_reply)
            self.assertTrue((orch.memory_dir / "agents" / "finance_bot" / "inbox.jsonl").exists())
            self.assertTrue((orch.memory_dir / "agents" / "orchestrator" / "inbox.jsonl").exists())

            # 4. Rename profile -> moves isolated folder cleanly
            orch.rename_profile("finance_bot", "accounting_bot")
            self.assertTrue((prof_dir / "accounting_bot.md").exists())
            self.assertFalse((prof_dir / "finance_bot.md").exists())
            self.assertTrue((orch.memory_dir / "agents" / "accounting_bot" / "inbox.jsonl").exists())

    def test_telegram_polling_mode_and_webhook_subendpoint_validation(self) -> None:
        from src.channels.bot_bridge import BotBridgeManager, ChannelConfig

        bridge = BotBridgeManager(
            channels={
                "tg_work": ChannelConfig(
                    name="tg_work",
                    type="telegram",
                    enabled=True,
                    bot_token="123456:ABCDEF_TEST",
                    default_role="work_bot",
                    mode="polling",
                )
            }
        )
        listed = bridge.list_channels()
        self.assertEqual(listed[0]["mode"], "polling")
        self.assertEqual(listed[0]["webhook_path"], "/api/webhooks/telegram/tg_work")

        # Reject non-HTTPS webhook URL safely
        ok, msg, _ = bridge.set_telegram_webhook("tg_work", "http://insecure.local")
        self.assertFalse(ok)
        self.assertIn("https://", msg)


class TestChannelsAndTunnels(unittest.TestCase):
    def test_v67_multi_profile_telegram_auto_start_collision_guard_and_hot_reload(self):
        """Verify Prisma v67 multi-profile Telegram setup, token collision guard, resolved_token precedence, and hot-reload sync."""
        from src.web.server import SERVER_VERSION
        from src.channels.bot_bridge import BotBridgeManager, ChannelConfig
        from src.tools.self_manage_tools import SelfManageTools
        from src.tools.registry import build_default_registry
        import os

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        # 1. Explicit bot_token must take precedence over stale bot_token_env
        os.environ["TEST_STALE_TG_ENV_V67"] = "111:OLD_ENV_TOKEN"
        try:
            cfg_tok = ChannelConfig(name="tg_prisma", type="telegram", enabled=True, bot_token="222:NEW_REAL_TOKEN", bot_token_env="TEST_STALE_TG_ENV_V67")
            self.assertEqual(cfg_tok.resolved_token(), "222:NEW_REAL_TOKEN")
        finally:
            os.environ.pop("TEST_STALE_TG_ENV_V67", None)

        # 2. Multi-profile channels + duplicate token collision guard
        bridge = BotBridgeManager(channels={
            "tg_prisma": ChannelConfig(name="tg_prisma", type="telegram", enabled=True, bot_token="123456:TOKEN_A", default_role="prisma"),
            "tg_coder": ChannelConfig(name="tg_coder", type="telegram", enabled=True, bot_token="654321:TOKEN_B", default_role="coder"),
        })
        self.assertEqual(bridge.find_token_conflicts("tg_prisma", "123456:TOKEN_A"), [])
        # Trying to reuse TOKEN_A on a 3rd profile must be detected
        conflicts = bridge.find_token_conflicts("tg_arch", "123456:TOKEN_A")
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["channel"], "tg_prisma")

        # 3. manage_channel schema exposes bot_token, mode, public_base_url, diagnose
        reg_src = _read_py_bundle("src/tools/registry.py")
        for req_prop in ('"bot_token"', '"mode"', '"public_base_url"', '"diagnose"', '"start_polling"', '"set_webhook"'):
            self.assertIn(req_prop, reg_src)

        # 4. SelfManageTools.manage_channel auto-binds active profile & blocks duplicate token
        class _DummyOrch:
            active_profile = "coder"
            profiles_dir = PROJECT_ROOT / "profiles"
            bot_bridge = bridge

        smt = SelfManageTools(_DummyOrch(), config_path=None)
        res_dup = smt.manage_channel(action="configure", name="tg_dup", channel_type="telegram", bot_token="123456:TOKEN_A", enabled=True)
        self.assertIn("ERROR:", res_dup)
        self.assertIn("tg_prisma", res_dup)

        # 5. UI has diagnoseBotChannel & deleteBotChannel
        html = _read_web_bundle()
        self.assertIn("diagnoseBotChannel", html)
        self.assertIn("deleteBotChannel", html)


    def test_v68_universal_tunnel_and_reverse_proxy_hub(self):
        """Verify Prisma v68 Built-in + Standalone Tunnel & Reverse Proxy Hub forwards unrelated local apps cleanly."""
        import tempfile, threading, json
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from src.web.server import SERVER_VERSION
        from src.channels.tunnel_manager import TunnelProxyManager
        import tunnel_hub

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")

        # Spin up a tiny mock unrelated local app (e.g. n8n / webhook receiver)
        class _MockApp(BaseHTTPRequestHandler):
            def log_message(self, *a):
                return
            def do_GET(self):
                body = json.dumps({"app": "unrelated-app", "path": self.path}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        upstream = HTTPServer(("127.0.0.1", 0), _MockApp)
        up_port = upstream.server_address[1]
        th = threading.Thread(target=upstream.serve_forever, daemon=True)
        th.start()
        try:
            with tempfile.TemporaryDirectory() as td:
                state_file = Path(td) / "tunnel_hub.json"
                tm = TunnelProxyManager(state_path=state_file, prisma_port=8765)
                ok, _, _ = tm.upsert_route(
                    name="n8n",
                    path_prefix="/proxy/n8n",
                    target_url=f"http://127.0.0.1:{up_port}",
                    strip_prefix=True,
                )
                self.assertTrue(ok)
                # Guard against reserved Prisma prefix
                ok_bad, _, _ = tm.upsert_route(name="bad", path_prefix="/api/chat", target_url=f"http://127.0.0.1:{up_port}")
                self.assertFalse(ok_bad)

                # Longest-prefix route match + strip_prefix + query preservation
                matched = tm.match_route("/proxy/n8n/webhook/test?foo=bar")
                self.assertIsNotNone(matched)
                _, target = matched
                self.assertEqual(target, f"http://127.0.0.1:{up_port}/webhook/test?foo=bar")

                # Live HTTP reverse-proxy forwarding check
                status, _, body = tm.forward_http("GET", target, headers={})
                self.assertEqual(status, 200)
                parsed = json.loads(body.decode("utf-8"))
                self.assertEqual(parsed["app"], "unrelated-app")
                self.assertEqual(parsed["path"], "/webhook/test?foo=bar")

                # Verify standalone hub handler factory & UI hooks exist
                self.assertTrue(callable(tunnel_hub.make_hub_handler))
                html = _read_web_bundle()
                self.assertIn("loadTunnelHub", html)
                self.assertIn("addProxyRoute", html)
                self.assertIn("bindAllTelegramWebhooks", html)
        finally:
            upstream.shutdown()
            upstream.server_close()


    def test_v69_selectable_autostart_and_docs_sync(self):
        """Verify Prisma v69 Selectable Auto-Start manager, OS service rendering, API hooks, and updated docs/blueprint."""
        import tempfile
        from src.web.server import SERVER_VERSION
        from src.autostart_manager import AutostartManager

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        with tempfile.TemporaryDirectory() as td:
            am = AutostartManager(
                state_path=Path(td) / "autostart_config.json",
                project_root=PROJECT_ROOT,
                workspace_root=PROJECT_ROOT,
            )
            self.assertTrue(am.get_flag("auto_start_telegram"))
            self.assertFalse(am.get_flag("auto_start_tunnel"))
            am.update_flags({"auto_start_tunnel": True, "auto_bind_webhooks": True, "auto_start_cron": False})

            am2 = AutostartManager(state_path=Path(td) / "autostart_config.json", project_root=PROJECT_ROOT)
            self.assertTrue(am2.get_flag("auto_start_tunnel"))
            self.assertTrue(am2.get_flag("auto_bind_webhooks"))
            self.assertFalse(am2.get_flag("auto_start_cron"))

            unit_web = am2._render_service_content("prisma_web")
            unit_hub = am2._render_service_content("tunnel_hub")
            self.assertIn("run.py", unit_web)
            self.assertIn("tunnel_hub.py", unit_hub)

        html = _read_web_bundle()
        self.assertIn("loadAutostartConfig", html)
        self.assertIn("toggleOsAutostart", html)
        for doc_name, kw in [
            ("docs/USER_MANUAL.md", "Selectable Auto-Start"),
            ("docs/MASTER_BLUEPRINT.md", "tunnel_hub.py"),
            ("docs/TOOLS_REFERENCE.md", "manage_autostart"),
        ]:
            self.assertIn(kw, (PROJECT_ROOT / doc_name).read_text(encoding="utf-8"))


    def test_v70_tunnel_watchdog_and_docs(self):
        """Verify Prisma v70 Tunnel Auto-Reconnect Watchdog status fields, on_url_change hook, and updated manual/blueprint."""
        import tempfile
        from src.web.server import SERVER_VERSION
        from src.channels.tunnel_manager import TunnelProxyManager

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        with tempfile.TemporaryDirectory() as td:
            tm = TunnelProxyManager(state_path=Path(td) / "tunnel_hub.json", prisma_port=8765)
            st = tm.get_status()
            self.assertIn("watchdog_active", st)
            self.assertIn("restart_count", st)
            self.assertIn("last_restart_at", st)
            self.assertFalse(st["watchdog_active"])
            self.assertEqual(st["restart_count"], 0)
            self.assertTrue(hasattr(tm, "_start_watchdog_locked"))

        srv_txt = _read_server_bundle()
        self.assertIn("_on_tunnel_url_changed", srv_txt)
        self.assertIn("Tunnel Auto-Reconnect Watchdog", (PROJECT_ROOT / "docs/USER_MANUAL.md").read_text(encoding="utf-8"))
        self.assertIn("Prisma-TunnelWatchdog", (PROJECT_ROOT / "docs/MASTER_BLUEPRINT.md").read_text(encoding="utf-8"))
        html = _read_web_bundle()
        self.assertIn(f"const UI_EXPECTED_VERSION = '{SERVER_VERSION}';", html)


    def test_v72_tunnel_bots_skill_and_port_check(self):
        """Verify Prisma v72 dedicated tunnel_proxy_and_bots base skill and manage_tunnel check_ports action."""
        import tempfile, json
        from src.web.server import SERVER_VERSION
        from src.channels.tunnel_manager import TunnelProxyManager
        from src.tools.self_manage_tools import SelfManageTools

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        sk = PROJECT_ROOT / "skills" / "tunnel_proxy_and_bots" / "SKILL.md"
        self.assertTrue(sk.exists())
        sk_txt = sk.read_text(encoding="utf-8")
        for kw in ("manage_tunnel", "manage_channel", "manage_autostart", "check_ports"):
            self.assertIn(kw, sk_txt)

        with tempfile.TemporaryDirectory() as td:
            class _Dummy:
                tunnel_manager = TunnelProxyManager(Path(td) / "tunnel_hub.json", prisma_port=8765)
            smt = SelfManageTools(_Dummy(), config_path=None)
            res = json.loads(smt.manage_tunnel(action="check_ports", ports=[8765, 8000]))
            self.assertTrue(res["ok"])
            self.assertEqual(len(res["ports"]), 2)


    def test_v73_restart_suite_for_telegram_tunnel_and_server(self):
        """Verify Prisma v73 restart actions for Telegram, Tunnel, and Prisma Server across tools, API, UI, and skills."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        reg_src = _read_py_bundle("src/tools/registry.py")
        for kw in ('"restart_polling"', '"restart_all"', '"restart"', '"restart_server"'):
            self.assertIn(kw, reg_src)
        srv_src = _read_server_bundle()
        for ep in ('/api/tunnel/restart', '/api/server/restart', 'schedule_server_restart'):
            self.assertIn(ep, srv_src)
        html = _read_web_bundle()
        for fn in ('restartTelegramBot', 'restartManagedTunnel', 'restartPrismaServer'):
            self.assertIn(fn, html)
        sk_txt = (PROJECT_ROOT / "skills" / "tunnel_proxy_and_bots" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("restart_server", sk_txt)


    def test_v75_telegram_vision_sub_agent_and_rich_chat_markdown(self):
        """Verify Prisma v75 passes Telegram image payloads to sub_agent Vision LLM and renders Tables, Links, Buttons, and OpenGraph Cards in Web Chat."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        srv_txt = _read_server_bundle()
        self.assertIn('sub_mem.add_message(', srv_txt)
        self.assertIn('"images": img_payloads', srv_txt)
        self.assertIn('if path == "/api/link-preview":', srv_txt)

        bb_txt = _read_py_bundle("src/channels/bot_bridge.py")
        self.assertIn('"upload_photo"', bb_txt)

        html = _read_web_bundle()
        for kw in ("md-table-wrap", "md-link", "md-action-btn", "hydrateLinkPreviews", "triggerChatPrompt"):
            self.assertIn(kw, html)


    def test_v77_private_chat_rename_and_web_image_previews(self):
        """Verify Prisma v77 handles 1-on-1 private Telegram chat rename gracefully without setChatTitle crash and renders nested /api/uploads image previews."""
        from src.web.server import SERVER_VERSION
        from src.channels.bot_bridge import BotBridgeManager, ChannelConfig

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        bridge = BotBridgeManager(channels={
            "tg_prisma": ChannelConfig(name="tg_prisma", type="telegram", enabled=True, bot_token="123:ABC", default_role="prisma")
        })
        # Positive chat_id = 1-on-1 private chat -> must succeed cleanly without hitting Telegram setChatTitle!
        res = bridge.telegram_api_action(action="rename_room", bot_name="tg_prisma", chat_id=987654321, title="My Private Workspace")
        self.assertTrue(res["ok"])
        self.assertEqual(res.get("chat_type"), "private")
        self.assertFalse(res.get("telegram_title_updated"))

        srv_txt = _read_server_bundle()
        self.assertIn('r"^/api/uploads/(.+)$"', srv_txt)

        html = _read_web_bundle()
        self.assertIn("workspace_memory\\/uploads\\/", html)


    def test_v79_telegram_bot_profile_api_and_reusable_skill(self):
        """Verify Prisma v79 Telegram Bot Profile actions (setMyName/get_bot_profile) and reusable telegram_bot_profile_manager skill + CLI."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")

        reg_src = _read_py_bundle("src/tools/registry.py")
        for kw in ('"get_bot_profile"', '"set_bot_name"', '"set_bot_description"', '"set_bot_short_description"'):
            self.assertIn(kw, reg_src)

        bb_src = _read_py_bundle("src/channels/bot_bridge.py")
        for ep in ("setMyName", "getMyName", "setMyDescription", "setMyShortDescription"):
            self.assertIn(ep, bb_src)

        sk_md = PROJECT_ROOT / "skills" / "telegram_bot_profile_manager" / "SKILL.md"
        sk_cli = PROJECT_ROOT / "skills" / "telegram_bot_profile_manager" / "scripts" / "tg_profile_cli.py"
        self.assertTrue(sk_md.exists())
        self.assertTrue(sk_cli.exists())
        self.assertIn("set_bot_name", sk_md.read_text(encoding="utf-8"))


    def test_v83_non_recursive_rolling_summary_and_telegram_sqlite_raw_history(self):
        """Verify Prisma v83 prevents recursive re-summarization across repeated compactions and syncs Telegram raw_messages to SQLite."""
        from src.web.server import SERVER_VERSION
        from src.memory.compressor import auto_compact_messages

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        seen_prompts = []
        def _fake_sum(prompt: str) -> str:
            seen_prompts.append(prompt)
            return f"- SummaryBatch#{len(seen_prompts)}: UNIQUE_MARKER_{len(seen_prompts)}"

        # Round 1 compaction
        msgs = [
            {"role": "user", "content": "turn 1 user"},
            {"role": "assistant", "content": "turn 1 assistant"},
            {"role": "user", "content": "turn 2 user"},
            {"role": "assistant", "content": "turn 2 assistant"},
            {"role": "user", "content": "turn 3 user"},
            {"role": "assistant", "content": "turn 3 assistant"},
        ]
        comp1, ok1 = auto_compact_messages(msgs, keep_recent_turns=1, summarize_fn=_fake_sum)
        self.assertTrue(ok1)
        self.assertTrue(comp1[0].get("_is_rolling_summary"))
        self.assertIn("UNIQUE_MARKER_1", comp1[0]["content"])

        # Round 2 compaction after more turns -> summarize_fn must NOT receive UNIQUE_MARKER_1 (no recursive summarization!)
        comp1.extend([
            {"role": "user", "content": "turn 4 user"},
            {"role": "assistant", "content": "turn 4 assistant"},
            {"role": "user", "content": "turn 5 user"},
            {"role": "assistant", "content": "turn 5 assistant"},
        ])
        comp2, ok2 = auto_compact_messages(comp1, keep_recent_turns=1, summarize_fn=_fake_sum)
        self.assertTrue(ok2)
        self.assertEqual(len(seen_prompts), 2)
        self.assertNotIn("UNIQUE_MARKER_1", seen_prompts[1])
        # Both batch summaries preserved cleanly in single rolling summary message
        self.assertIn("UNIQUE_MARKER_1", comp2[0]["content"])
        self.assertIn("UNIQUE_MARKER_2", comp2[0]["content"])

        # Verify Telegram sub_mem saves raw_messages into SQLite in server.py
        srv_txt = _read_server_bundle()
        self.assertIn("raw_messages=sub_mem.raw_messages", srv_txt)


    def test_v87_telegram_no_spam_buttons_and_shell_self_kill_guard(self):
        """v87: Prevent spammy Telegram inline buttons on normal numbered lists & block self-kill shell commands."""
        from src.web.server import SERVER_VERSION
        from src.channels.bot_bridge import extract_telegram_reply_markup
        from src.tools.shell_tools import ShellTools, is_self_kill_command

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")

        # 1. Explanatory numbered plan ending with casual question must NOT emit 'ตัวเลือก 1 / ตัวเลือก 2'
        spam_case = (
            "เดี๋ยวพริสจัดการเข้าไปรื้อโค้ด Telegram Handler ปรับเงื่อนไขใหม่ทันทีครับ:\n"
            "1. ปิดการแปะปุ่มพร่ำเพรื่อ ให้ข้อความสนทนาทั่วไปส่งมาเป็นข้อความล้วนๆ\n"
            "2. จะยอมให้แสดง Inline Keyboard เฉพาะตอนที่จำเป็นเท่านั้น\n\n"
            "ให้พริสลุยแก้โค้ดนี้ให้เลยไหมครับ บอส?"
        )
        self.assertIsNone(extract_telegram_reply_markup(spam_case))

        # 2. Explicit choice prompt MUST still emit inline choice buttons
        explicit_choice = "อยากให้ทำแบบไหนครับ เลือกข้อที่ต้องการได้เลย:\n1. แก้ทันที\n2. ขอดูแผนก่อน"
        kb = extract_telegram_reply_markup(explicit_choice)
        self.assertIsNotNone(kb)
        self.assertEqual(len(kb["inline_keyboard"][0]), 2)

        # 3. Explicit [btn:Label|Prompt] tag works
        kb_btn = extract_telegram_reply_markup("พร้อมแล้วครับ [btn:เริ่มเลย|start] [btn:ยกเลิก|cancel]")
        self.assertIsNotNone(kb_btn)
        self.assertEqual(kb_btn["inline_keyboard"][0][0]["text"], "เริ่มเลย")

        # 4. Self-Kill Protection Guard blocks pkill/killall/taskkill/run.py --restart-server
        for bad_cmd in (
            "python3 run.py --restart-server || pkill -f run.py",
            "pkill -f run.py",
            "killall python3",
            "taskkill /F /IM python.exe",
        ):
            self.assertTrue(is_self_kill_command(bad_cmd), f"Expected self-kill block for: {bad_cmd}")
        self.assertFalse(is_self_kill_command("python3 run.py --test"))

        sh = ShellTools(workspace_root=Path("."), read_only_whitelist=[], confirm_fn=lambda _: True)
        res = sh.run_shell("python3 run.py --restart-server || pkill -f run.py")
        self.assertIn("BLOCKED (Self-Kill Protection)", res)
        self.assertIn("manage_autostart", res)


    def test_v88_tunnel_ngrok_authtoken_conflict_guard_and_route_test(self):
        """v88: ngrok Authtoken UI/storage, fatal ERR_NGROK_334 conflict guard, Content-Encoding strip, and Route Test API."""
        import tempfile
        from src.web.server import SERVER_VERSION
        from src.channels.tunnel_manager import (
            TunnelProxyManager,
            HOP_BY_HOP_HEADERS,
            _is_fatal_tunnel_error,
            _port_matches_addr,
        )

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        self.assertIn("content-encoding", HOP_BY_HOP_HEADERS)
        self.assertTrue(_is_fatal_tunnel_error("ERR_NGROK_334: The endpoint is already online"))
        self.assertTrue(_is_fatal_tunnel_error("ERR_NGROK_4018: authentication failed"))
        self.assertFalse(_is_fatal_tunnel_error("temporary network blip"))
        self.assertTrue(_port_matches_addr("http://localhost:8002", 8002))
        self.assertFalse(_port_matches_addr("http://localhost:8000", 8002))

        with tempfile.TemporaryDirectory() as td:
            mgr = TunnelProxyManager(state_path=Path(td) / "tunnel_state.json", prisma_port=8765)
            st = mgr.update_config({
                "mode": "standalone",
                "provider": "ngrok",
                "ngrok_domain": "demo.ngrok-free.dev",
                "ngrok_authtoken": "2abc_secret_token_xyz",
                "standalone_port": 8002,
            })
            self.assertTrue(st["has_ngrok_authtoken"])
            # Ensure token is persisted on disk and reloaded cleanly
            mgr2 = TunnelProxyManager(state_path=Path(td) / "tunnel_state.json", prisma_port=8765)
            self.assertEqual(mgr2.ngrok_authtoken, "2abc_secret_token_xyz")

        html = _read_web_bundle()
        self.assertIn("tunnelNgrokToken", html)
        self.assertIn("testProxyRoute", html)
        self.assertIn("startManagedTunnel(true)", html)


    def test_v91_settings_modal_tunnel_autostart_mounts_and_updater_chmod(self):
        """v91: Ensure Tunnel Hub & Auto-Start cards mount properly into Settings Modal panes and updater preserves +x on .sh files."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        html = _read_web_bundle()
        self.assertIn('id="tunnelHubCard"', html)
        self.assertIn('id="autostartCard"', html)
        self.assertIn("document.getElementById('tunnelLiveBadge').closest('.card')", html)

        up_src = (root / "src" / "updater.py").read_text(encoding="utf-8")
        self.assertIn('rel.endswith(".sh")', up_src)
        self.assertIn("os.chmod", up_src)


    def test_v94_executive_ui_no_double_borders_tooltips_and_smart_visibility(self):
        """v94: Load prisma-theme.css after inline <style>, remove double borders & left active bar, add hover info tooltips & conditional form visibility."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        html = _read_web_bundle()
        # Ensure prisma-theme.css loads AFTER prisma-base.css so it overrides base styles cleanly
        self.assertIn('<link rel="stylesheet" href="/static/css/prisma-base.css" />\n<link rel="stylesheet" href="/static/css/prisma-theme.css" />', html)
        self.assertIn("window.enhanceFormLabelsWithTooltips", html)
        self.assertIn("window.syncSmartFormVisibility", html)

        css = _read_theme_css()
        self.assertIn(".center-session-pill .ps-trigger", css)
        self.assertIn(".composer-shell textarea", css)
        self.assertIn(".pt-tooltip", css)
        self.assertNotIn("inset 3px 0 0", css)


    def test_v98_mobile_bottom_nav_single_pane_and_toast_html_sanitizer(self) -> None:
        """v98: Mobile bottom nav, single-pane split toggle on <=900px, responsive settings modal, and raw HTML/ngrok toast sanitizer."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn('id="mobileBottomNav"', html)
        self.assertIn("function mobileNavAction(", html)
        self.assertIn("function _cleanApiErrorText(", html)
        self.assertIn("ERR_NGROK_", html)
        self.assertIn("_toastRecentMap", html)
        self.assertIn(".mobile-bottom-nav", css)
        self.assertIn("@media (max-width: 900px)", css)
        self.assertIn(".prisma-split-wrap:not(.map-closed) .prisma-chat-pane", css)
        self.assertIn("overflow-wrap: anywhere", css)
        self.assertIn('SERVER_VERSION = "v1.0.0-alpha"', _read_server_bundle())
        self.assertIn("UI_EXPECTED_VERSION = 'v1.0.0-alpha'", html)


    def test_v110_cross_loop_audit_fixes_prune_threadlocal_skills_and_attachments(self) -> None:
        """v110: Verify (1) _prune_turn_tool_noise works even when mid-run compaction shrinks l1_messages below start_len,
        (2) MemoryTools uses thread-local session_id even inside _execute_tool_with_watchdog daemon thread,
        and (3) save_attachments accepts explicit session_id & ACTIVE_LOADED_SKILLS is injected."""
        from src.agents.base_agent import BaseAgent
        from src.config_loader import AppConfig
        from src.memory.memory_pyramid import MemoryPyramidManager
        from src.tools.memory_tools import MemoryTools
        from src.tools.registry import ToolRegistry

        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
            )
            mem.active_session_meta = {"session_id": "sess_A", "id": "sess_A"}
            mt = MemoryTools(Path(tmp) / "workspace_memory")
            pyr = MemoryPyramidManager(Path(tmp) / "workspace_memory" / "prisma_sessions.db")
            mt.attach_pyramid(pyr, None, get_active_session_fn=lambda: "sess_B", get_active_profile_fn=lambda: "prisma")
            reg = ToolRegistry()
            reg.register(
                name="pin_memory_anchor",
                description="Pin memory anchor",
                parameters={"type": "object", "properties": {"title": {"type": "string"}, "content": {"type": "string"}, "keywords": {"type": "string"}}, "required": ["title", "content"]},
                handler=mt.pin_memory_anchor,
            )
            agent = BaseAgent(role="prisma", config=cfg, llm_client=_V17SimpleFakeLLM([]), memory_manager=mem, tool_registry=reg)
            mem.add_message({"role": "user", "content": "ตรวจโค้ดหน่อย"})
            mem.add_message({"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}]})
            mem.add_message({"role": "tool", "tool_call_id": "c1", "name": "read_file", "content": "raw noise"})

            # (1) Simulate stale start_len=25 (larger than len(l1_messages)==3 after mid-run compaction!)
            agent._prune_turn_tool_noise(start_len=25)
            self.assertEqual(len(mem.l1_messages), 1)
            self.assertEqual(mem.l1_messages[0]["role"], "user")

            # (2) Thread-local MemoryTools isolation THROUGH _execute_tool_with_watchdog daemon thread:
            # global active session is 'sess_B', but agent.memory session is 'sess_A'
            out = agent._execute_tool_with_watchdog(
                "pin_memory_anchor",
                {"title": "Thread Rule", "content": "ต้องบันทึกเข้า sess_A เท่านั้น", "keywords": "isolation"},
            )
            self.assertNotIn("ERROR:", out)
            self.assertEqual(len(pyr.list_anchors("sess_A")), 1)
            self.assertEqual(len(pyr.list_anchors("sess_B")), 0)

            # (3) Verify session_id param in save_attachments & ACTIVE_LOADED_SKILLS in base_agent
            srv_src = _read_server_bundle()
            self.assertIn("def save_attachments(self, attachments: list[dict[str, Any]], session_id: str | None = None)", srv_src)
            ba_src = _read_py_bundle("src/agents/base_agent.py")
            self.assertIn("<ACTIVE_LOADED_SKILLS>", ba_src)


    def test_v112_runtime_flow_token_guard_overflow_recovery_and_isolation(self) -> None:
        """v112: Verify (1) Pre-Flight Hard Token Guard trims oversized payloads before LLM call,
        (2) _chat_with_retry auto-recovers from HTTP 400 context_length_exceeded instead of crashing,
        (3) SQLiteStore enables busy_timeout, and (4) index.html gates background polling on document.hidden."""
        from src.agents.base_agent import BaseAgent
        from src.config_loader import AppConfig
        from src.llm_client import LLMResponse
        from src.memory.compressor import count_messages_tokens
        from src.tools.registry import ToolRegistry

        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig()
            cfg.limits.max_request_tokens = 2500
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
            )
            # (1) Pre-Flight Hard Token Guard trims oversized old tool outputs
            mem.add_message({"role": "user", "content": "เช็คไฟล์ใหญ่หน่อย"})
            mem.add_message({"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}]})
            mem.add_message({"role": "tool", "tool_call_id": "c1", "name": "read_file", "content": "X" * 20000})
            mem.add_message({"role": "user", "content": "สรุปสั้นๆ"})
            msgs, _ = mem.build_messages_for_llm()
            self.assertLessEqual(count_messages_tokens(msgs), 2600)

            # (2) _chat_with_retry auto-recovers from HTTP 400 context_length_exceeded
            class _OverflowThenOKLLM:
                def __init__(self) -> None:
                    self.calls = 0

                def chat(self, model, messages, tools=None):
                    self.calls += 1
                    if self.calls == 1:
                        raise RuntimeError("HTTP 400: maximum context length exceeded (context_length_exceeded)")
                    return LLMResponse(content="กู้คืนจาก Token ล้นและตอบสำเร็จครับ", tool_calls=[])

            fake_llm = _OverflowThenOKLLM()
            agent = BaseAgent(role="prisma", config=cfg, llm_client=fake_llm, memory_manager=mem, tool_registry=ToolRegistry())
            resp = agent._chat_with_retry(messages=msgs, tool_schemas=[], ctrl=None, turn=1)
            self.assertEqual(fake_llm.calls, 2)
            self.assertIn("กู้คืน", resp.content)

            # (3) SQLiteStore busy_timeout + server approval routing + index.html visibility gating
            sq_src = (Path(__file__).resolve().parent.parent / "src" / "memory" / "sqlite_store.py").read_text(encoding="utf-8")
            self.assertIn("PRAGMA busy_timeout=10000;", sq_src)
            srv_src = _read_server_bundle()
            self.assertIn("_resolve_thread_session_id", srv_src)
            idx_src = _read_web_bundle()
            self.assertIn("let _jobsPollBusy = false;", idx_src)
            self.assertIn("if (document.hidden)", idx_src)


    def test_v116_cloudflare_named_tunnel_mode_token_and_ui(self) -> None:
        """v116: Verify cloudflare_named mode, token alias persistence, health_state/provider_label, missing cloudflared guard, and UI controls."""
        from src.channels.tunnel_manager import TunnelProxyManager

        with tempfile.TemporaryDirectory() as tmp:
            tm = TunnelProxyManager(Path(tmp) / "tunnel_hub.json", prisma_port=8765)
            st = tm.update_config(
                {
                    "mode": "builtin",
                    "provider": "cloudflare_named",
                    "token": "eyJhIjoiZHVtbXlfdG9rZW5fMTIzNDU2Nzg5MCJ9",
                    "public_base_url": "https://aor-gateway.duckdns.org/",
                }
            )
            self.assertEqual(st["provider"], "cloudflare_named")
            self.assertEqual(st["provider_label"], "Cloudflare Named Tunnel")
            self.assertEqual(st["public_base_url"], "https://aor-gateway.duckdns.org")
            self.assertTrue(st["has_cloudflared_token"])
            self.assertEqual(st["health_state"], "stopped")
            # Ensure raw token is NOT exposed in get_status() JSON
            self.assertNotIn("eyJhIjoiZHVtbXlfdG9rZW5fMTIzNDU2Nzg5MCJ9", str(st))

            html = _read_web_bundle()
            self.assertIn('value="cloudflare_named"', html)
            self.assertIn('id="tunnelLogsBox"', html)
            self.assertIn("Healthy / Connected", html)


    def test_v119_gemini_openai_proxy_thought_signature_fallback_and_centered_session(self) -> None:
        """v119: Verify OpenAIChatTranslator injects skip_thought_signature_validator for Gemini models when a tool_call lacks thought_signature (eliminating HTTP 400), and topbar session pill is dead-centered."""
        from src.config_loader import ProviderConfig, RoleModelConfig
        from src.translators.openai_chat_translator import OpenAIChatTranslator

        tr = OpenAIChatTranslator(ProviderConfig(name="local_proxy", type="openai_compatible", base_url="http://127.0.0.1:8080/v1beta/openai", api_key="test"))
        mcfg = RoleModelConfig(provider="local_proxy", model="gemini-3.5-flash-lite")
        msgs = [
            {"role": "user", "content": "ค้นโค้ดหน่อย"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "search_code", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "call_1", "name": "search_code", "content": "found 1 hit"},
        ]
        _, _, payload = tr.build_request(mcfg, msgs, tools=None, temperature=0.2)
        tc_sent = payload["messages"][1]["tool_calls"][0]
        self.assertEqual(tc_sent["extra_content"]["google"]["thought_signature"], "skip_thought_signature_validator")

        html = _read_web_bundle()
        self.assertIn(".tb-center { display: flex; align-items: center; justify-content: center;", html)
        self.assertIn("external_cloudflared_running", html)


    def test_v120_decoupled_tunnel_hub_autostart_and_hide_prisma_web(self) -> None:
        """v120: Verify Standalone Tunnel Hub (:8000) is auto-started by default alongside Prisma (:8765), detached across restarts, and supports hide_prisma_web_on_hub (404 on /)."""
        from src.autostart_manager import DEFAULT_AUTOSTART_FLAGS
        from src.channels.tunnel_manager import TunnelProxyManager

        self.assertTrue(DEFAULT_AUTOSTART_FLAGS["auto_start_standalone_hub"])
        with tempfile.TemporaryDirectory() as tmp:
            tm = TunnelProxyManager(Path(tmp) / "tunnel_hub.json", prisma_port=8765)
            st = tm.update_config({"hide_prisma_web_on_hub": True, "standalone_port": 8000})
            self.assertTrue(st["hide_prisma_web_on_hub"])
            tm2 = TunnelProxyManager(Path(tmp) / "tunnel_hub.json", prisma_port=8765)
            self.assertTrue(tm2.hide_prisma_web_on_hub)

        hub_src = (Path(__file__).resolve().parent.parent / "tunnel_hub.py").read_text(encoding="utf-8")
        self.assertIn("manager.hide_prisma_web_on_hub", hub_src)
        srv_src = _read_server_bundle()
        self.assertIn("start_new_session", srv_src)
        html = _read_web_bundle()
        self.assertIn('id="tunnelHidePrismaWeb"', html)


    def test_v121_promise_without_action_guard_in_chat_and_telegram(self) -> None:
        """v121: Verify Promise-Without-Action Guard fires even in chat/Telegram mode and on longer Thai polite promises (e.g. 'ขอเวลาสำรวจสักครู่ครับบอส!'), nudging the LLM to call tools immediately without forcing the user to reply 'ทำเลย'."""
        from src.agents.base_agent import BaseAgent
        from src.config_loader import AppConfig
        from src.llm_client import LLMResponse, ToolCall
        from src.memory.memory_manager import MemoryManager
        from src.tools.registry import ToolRegistry

        calls_seen = []

        class _PromisingThenActingLLM:
            def __init__(self):
                self.n = 0
            def chat(self, model, messages, tools=None, temperature=0.2, **kwargs):
                self.n += 1
                if self.n == 1:
                    return LLMResponse(
                        content="รับทราบครับบอส! ตามกฎเหล็กที่เราเพิ่งตกลงกันไว้ SS จะยังไม่ลงมือแก้โค้ดใดๆ ทั้งสิ้นครับ ตอนนี้ขออนุญาตเข้าไปสำรวจตรวจสอบโค้ดที่โฟลเดอร์ ~/somwang_bot/ เพื่อวิเคราะห์หาปัญหาแล้วสรุปข้อมูลกลับมารายงานให้บอสพิจารณาก่อนทุกประการครับ ขอเวลาสำรวจสักครู่ครับบอส!",
                        tool_calls=[],
                    )
                if self.n == 2:
                    return LLMResponse(
                        content="",
                        tool_calls=[ToolCall(id="tc_scan", name="list_directory", arguments={"path": "somwang_bot"})],
                    )
                return LLMResponse(content="สำรวจเสร็จแล้วครับ พบไฟล์หลัก 2 ไฟล์และสรุปปัญหาเรียบร้อย", tool_calls=[])

        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
            )
            reg = ToolRegistry()
            reg.register(
                name="list_directory",
                description="List files in directory",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
                handler=lambda path="": (calls_seen.append(path) or "gemini_proxy_fb.py\nai_production_bot.py"),
            )
            agent = BaseAgent(role="prisma", config=cfg, llm_client=_PromisingThenActingLLM(), memory_manager=mem, tool_registry=reg)
            reply = agent.run("ลองสำรวจโค้ดบอทเฟสแล้วสรุปปัญหาให้หน่อย ยังไม่ต้องแก้", mode="chat")
            self.assertEqual(calls_seen, ["somwang_bot"])
            self.assertIn("สำรวจเสร็จแล้ว", reply)
            self.assertNotIn("ขอเวลาสำรวจสักครู่", reply)


    def test_v122_claude_code_action_first_anti_preamble_directive(self) -> None:
        """v122: Verify ACTION_FIRST_DIRECTIVE (Claude Code style Anti-Preamble + Read vs Write separation) is injected into system prompt across all profiles & chat/Telegram modes whenever tools are available, alongside v121 Promise Guard safety net."""
        from src.agents.base_agent import ACTION_FIRST_DIRECTIVE, BaseAgent
        from src.config_loader import AppConfig
        from src.llm_client import LLMResponse
        from src.memory.memory_manager import MemoryManager
        from src.tools.registry import ToolRegistry

        captured_system = []

        class _CaptureSystemLLM:
            def chat(self, model, messages, tools=None, temperature=0.2, **kwargs):
                if messages and messages[0].get("role") == "system":
                    captured_system.append(str(messages[0].get("content") or ""))
                return LLMResponse(content="เรียบร้อยครับ", tool_calls=[])

        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
            )
            reg = ToolRegistry()
            reg.register(
                name="list_directory",
                description="List directory",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
                handler=lambda path="": "ok",
            )
            agent = BaseAgent(role="prisma", config=cfg, llm_client=_CaptureSystemLLM(), memory_manager=mem, tool_registry=reg)
            agent.run("เช็กไฟล์ในเครื่องหน่อย", mode="chat")
            self.assertTrue(captured_system)
            self.assertIn("ACTION-FIRST & ANTI-PREAMBLE RULE", captured_system[0])
            self.assertIn("แยกสิทธิ์ Read vs Write ชัดเจน", captured_system[0])
            self.assertIn("ห้ามตอบรับ เกริ่นนำ ขอเวลา", ACTION_FIRST_DIRECTIVE)


    def test_v125_search_code_external_path_and_single_file(self) -> None:
        """v125: Verify search_code supports external directory and single-file paths (e.g. ~/somwang_bot/src/ai_production_bot.py) and clearly reports existing path when no text match is found."""
        from src.config_loader import IndexerConfig
        from src.tools.search_tools import SearchTools

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "workspace"
            ext = root / "external_bot" / "src"
            ws.mkdir(parents=True, exist_ok=True)
            ext.mkdir(parents=True, exist_ok=True)
            target_file = ext / "ai_production_bot.py"
            target_file.write_text('GEMINI_MODEL = "gemini-3.1-flash-lite-preview"\nCHUNK = 1900\n', encoding="utf-8")

            st = SearchTools(ws, ws / "workspace_memory", IndexerConfig())
            # 1) Search external single file
            hit_file = st.search_code("1900", path=str(target_file))
            self.assertIn("CHUNK = 1900", hit_file)
            # 2) Search external directory
            hit_dir = st.search_code("gemini-3.1-flash-lite-preview", file_pattern="*.py", path=str(root / "external_bot"))
            self.assertIn("gemini-3.1-flash-lite-preview", hit_dir)
            # 3) No match on existing file clarifies path exists
            miss = st.search_code("not_there_xyz", path=str(target_file))
            self.assertIn("inside existing path", miss)


    def test_v126_memory_pyramid_path_preservation_and_turn1_work_ledger(self) -> None:
        """v126: Verify (1) MemoryPyramid L1 compression preserves _work_receipt and instructs LLM to retain full file paths/ports, (2) read_file_range records 'inspected' in Work Ledger without downgrading 'modified'/'verified', and (3) Work Ledger is injected into system prompt from turn 1 (supporting 1-turn Telegram chats)."""
        from src.agents.base_agent import BaseAgent
        from src.config_loader import AppConfig
        from src.llm_client import LLMResponse, ToolCall
        from src.memory.memory_manager import MemoryManager
        from src.tools.registry import ToolRegistry

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=root / "workspace_memory",
            )
            mem.active_session_meta = {"session_id": "tg_v126", "channel": "telegram"}

            # 1) Verify _work_receipt is passed into L1 compaction prompt
            seen_prompts = []
            def _cap_sum(p: str) -> str:
                seen_prompts.append(p)
                return '{"episodes": [{"topic": "fb_bot", "decision": "active", "summary": "อ่าน /home/siripongs/somwang_bot/src/ai_production_bot.py แล้ว", "status": "active", "keywords": ["ai_production_bot.py"]}]}'
            mem.pyramid.compact_slice_into_pyramid(
                session_id="tg_v126",
                profile_id="prisma",
                old_messages=[{"role": "assistant", "content": "ตรวจแล้วครับ", "_work_receipt": "read_file_range(/home/siripongs/somwang_bot/src/ai_production_bot.py):OK"}],
                start_msg_idx=1,
                end_msg_idx=1,
                summarize_fn=_cap_sum,
            )
            self.assertTrue(seen_prompts)
            self.assertIn("read_file_range(/home/siripongs/somwang_bot/src/ai_production_bot.py):OK", seen_prompts[0])
            self.assertIn("ต้องคง Path ไฟล์/โฟลเดอร์เต็ม", seen_prompts[0])

            # 2) Verify read_file_range records 'inspected' & turn 1 of next run sees <WORK_LEDGER>
            reg = ToolRegistry()
            reg.register(
                name="read_file_range",
                description="Read file",
                parameters={"type": "object", "properties": {"path": {"type": "string"}}},
                handler=lambda path="": "GEMINI_MODEL = 'gemini-3.1-flash-lite-preview'",
            )
            captured_sys = []
            class _InspectThenNextTurnLLM:
                def __init__(self):
                    self.calls = 0
                def chat(self, model, messages, tools=None, temperature=0.2, **kwargs):
                    self.calls += 1
                    if self.calls == 1:
                        return LLMResponse(content="", tool_calls=[ToolCall(id="r1", name="read_file_range", arguments={"path": "/home/siripongs/somwang_bot/src/ai_production_bot.py"})])
                    if self.calls == 2:
                        return LLMResponse(content="อ่านไฟล์เรียบร้อย", tool_calls=[])
                    if messages and messages[0].get("role") == "system":
                        captured_sys.append(str(messages[0].get("content") or ""))
                    return LLMResponse(content="จำไฟล์ได้ครับ", tool_calls=[])

            llm = _InspectThenNextTurnLLM()
            agent = BaseAgent(role="prisma", config=cfg, llm_client=llm, memory_manager=mem, tool_registry=reg)
            agent.run("อ่านไฟล์บอทเฟสให้หน่อย", mode="chat")
            # Next separate 1-turn Telegram message MUST see <WORK_LEDGER> with the inspected path on turn 1!
            agent.run("ไฟล์นั้นอยู่ไหนนะ", mode="chat")
            self.assertTrue(captured_sys)
            self.assertIn("<WORK_LEDGER>", captured_sys[0])
            self.assertIn("/home/siripongs/somwang_bot/src/ai_production_bot.py", captured_sys[0])


    def test_v128_telegram_approval_routing_proxy_slash_and_multiturn_promise(self) -> None:
        """v128: Verify (1) TunnelProxyManager.match_route does NOT append trailing '/' to target_url that already has a subpath (e.g. /webhook), (2) Telegram approval hook & callback route to bound_sid controller, and (3) Promise-Without-Action Guard also catches turn-2 promises."""
        from src.agents.base_agent import BaseAgent
        from src.config_loader import AppConfig
        from src.channels.tunnel_manager import TunnelProxyManager
        from src.llm_client import LLMResponse, ToolCall
        from src.memory.memory_manager import MemoryManager
        from src.tools.registry import ToolRegistry

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1) Reverse Proxy exact subpath (no unwanted trailing '/')
            tm = TunnelProxyManager(root / "tunnel.json", prisma_port=8765)
            tm.upsert_route("fb", "http://127.0.0.1:8002/webhook", "/proxy/fb", strip_prefix=True)
            matched = tm.match_route("/proxy/fb?hub.mode=subscribe&hub.challenge=12345")
            self.assertIsNotNone(matched)
            _, target_url = matched
            self.assertEqual(target_url, "http://127.0.0.1:8002/webhook?hub.mode=subscribe&hub.challenge=12345")

            # Root target (no subpath) still gets '/'
            tm.upsert_route("n8n", "http://127.0.0.1:5678", "/proxy/n8n", strip_prefix=True)
            _, root_target = tm.match_route("/proxy/n8n")
            self.assertEqual(root_target, "http://127.0.0.1:5678/")

            # 2) Multi-turn Promise Guard catches turn-2 promise after turn-1 tool call
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=root / "workspace_memory",
            )
            reg = ToolRegistry()
            reg.register(name="list_directory", description="List dir", parameters={"type": "object", "properties": {"path": {"type": "string"}}}, handler=lambda path=".": "a.py")
            reg.register(name="read_file_range", description="Read", parameters={"type": "object", "properties": {"path": {"type": "string"}}}, handler=lambda path="": "VERIFY_TOKEN='ok'")

            class _Turn2PromisingLLM:
                def __init__(self):
                    self.n = 0
                def chat(self, model, messages, tools=None, temperature=0.2, **kwargs):
                    self.n += 1
                    if self.n == 1:
                        return LLMResponse(content="", tool_calls=[ToolCall(id="c1", name="list_directory", arguments={"path": "."})])
                    if self.n == 2:
                        return LLMResponse(content="เดี๋ยว SS ลุยใช้ read_file_range อ่านไฟล์ให้ทันทีครับบอส!", tool_calls=[])
                    if self.n == 3:
                        return LLMResponse(content="", tool_calls=[ToolCall(id="c2", name="read_file_range", arguments={"path": "a.py"})])
                    return LLMResponse(content="อ่านได้ VERIFY_TOKEN='ok' แล้วครับ", tool_calls=[])

            agent = BaseAgent(role="prisma", config=cfg, llm_client=_Turn2PromisingLLM(), memory_manager=mem, tool_registry=reg)
            reply = agent.run("เช็กไฟล์แล้วอ่านให้หน่อย", mode="chat")
            self.assertIn("VERIFY_TOKEN='ok'", reply)

        bb_src = _read_py_bundle("src/channels/bot_bridge.py")
        self.assertIn("ctrl_keys = [k for k in (bound_sid, bot_name) if k]", bb_src)


    def test_v156_mobile_chat_input_5line_autoresize_and_draft_save(self):
        """v156: Verify #chatInput auto-expands up to 5 lines (128px) on mobile and saves per-room drafts before any session switch."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn("function autoResizeChatInput()", html)
        self.assertIn("function saveActiveRoomDraft()", html)
        self.assertIn("max-height: 128px !important;", css)


    def test_v194_inline_bubble_header_profile_avatars(self):
        """v194: Verify inline 24px circular profile avatars render inside .msg-head (left for bot, mirrored right for user) without wasting outer horizontal width."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn("msg-head-av-bot", html)
        self.assertIn("msg-head-av-user", html)
        self.assertIn("msg-head-user", html)
        self.assertIn(".msg-head-av {", css)
        self.assertIn(".msg-head.msg-head-user", css)


    def test_v188_composer_alignment_scroll_down_btn_fullwidth_model_and_fresh_profiles(self):
        """v188: Verify 36px aligned #chatInput, floating #btnChatScrollDown + scrollChatToBottom, full-width #quickModel, and fresh /api/profiles sync in #swapRole."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn('id="btnChatScrollDown"', html)
        self.assertIn("function scrollChatToBottom(", html)
        self.assertIn('id="quickModel" list="modelCatalogList" type="text" style="width:100%;margin-bottom:8px"', html)
        self.assertIn("const pData = await api('/api/profiles');", html)
        self.assertIn(".chat-scroll-down-btn", css)
        self.assertIn("line-height: 22px !important;", css)


    def test_v185_kebab_longpress_inline_fuzzy_search_and_ai_polish(self):
        """v185: Verify high-z kebab menu + mobile long-press, inline sidebar search, universal fuzzy search, settings search, and /api/chat/polish 3-option AI polish."""
        html = _read_web_bundle()
        srv = _read_server_bundle()
        self.assertIn('if path == "/api/chat/polish":', srv)
        for marker in [
            "z-index: 10050 !important",
            "prismaFuzzyScore",
            "_levenshteinBounded",
            "onSettingsFuzzySearch",
            'id="smSearchInput"',
            'id="btnPolishPrompt"',
            'id="prismaPolishModal"',
            "openPrismaPolishModal",
            "applyPolishedPrompt",
            "sb-inline-search",
        ]:
            self.assertIn(marker, html, f"Missing v185 marker: {marker}")
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")

