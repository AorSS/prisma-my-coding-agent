from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestDeterministicTodoLoop(unittest.TestCase):
    """Verify deterministic run_todo_loop(): self-healing retry, multi-task, and blocked stop."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "calc.py").write_text("def mul(a, b):\n    return a + b\n", encoding="utf-8")
        self.cfg = load_config(PROJECT_ROOT / "config.yaml")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_qa_verdict_parser(self) -> None:
        self.assertTrue(parse_qa_verdict("All 5 tests green.\nVERDICT: PASS"))
        self.assertFalse(parse_qa_verdict("AssertionError in test_mul.\nVERDICT: FAIL"))

    def test_deterministic_loop_self_heals_and_completes_all_tasks(self) -> None:
        script = [
            LLMResponse(content="First attempt on calc.py"),
            LLMResponse(content="Unit test failed.\nVERDICT: FAIL"),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="p1",
                        name="patch_file",
                        arguments={"path": "calc.py", "search_block": "return a + b", "replace_block": "return a * b"},
                    )
                ]
            ),
            LLMResponse(content="Fixed mul()."),
            LLMResponse(content="Verified.\nVERDICT: PASS"),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="c1",
                        name="create_file",
                        arguments={"path": "test_calc.py", "content": "from calc import mul\nassert mul(2, 3) == 6\n"},
                    )
                ]
            ),
            LLMResponse(content="Created test_calc.py."),
            LLMResponse(content="test_calc.py passed.\nVERDICT: PASS"),
        ]
        orch = Orchestrator(
            config=self.cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            skills_dir=PROJECT_ROOT / "skills",
            llm_client=FakeLLMClient(script),
            approve_plan_fn=lambda r, p: True,
        )
        orch.todo_engine.create_roadmap("# Roadmap\nFix mul", project_goal="Fix calc.py")
        orch.todo_engine.add_tasks(
            [
                {"id": "T-01", "phase": "Phase 1", "title": "Fix mul()", "depends_on": []},
                {"id": "T-02", "phase": "Phase 1", "title": "Add test_calc.py", "depends_on": ["T-01"]},
            ]
        )
        result = orch.run_todo_loop(auto_approve=True)
        self.assertEqual(result["status"], "ALL_DONE")
        self.assertEqual(result["completed_tasks"], ["T-01", "T-02"])

    def test_deterministic_loop_stops_on_blocked_after_3_failures(self) -> None:
        script = [
            LLMResponse(content="Try 1"),
            LLMResponse(content="Broken\nVERDICT: FAIL"),
            LLMResponse(content="Try 2"),
            LLMResponse(content="Broken\nVERDICT: FAIL"),
            LLMResponse(content="Try 3"),
            LLMResponse(content="Broken\nVERDICT: FAIL"),
        ]
        orch = Orchestrator(
            config=self.cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            skills_dir=PROJECT_ROOT / "skills",
            llm_client=FakeLLMClient(script),
        )
        orch.todo_engine.add_tasks([{"id": "T-99", "phase": "Phase 1", "title": "Hard bug", "depends_on": []}])
        result = orch.run_todo_loop(auto_approve=True)
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(result["blocked_task"], "T-99")


class TestV17ArchitectureOverhaul(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "app.py").write_text("def greet(name):\n    return f'hi {name}'\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_modular_translators_registry_and_detection(self) -> None:
        from src.translators import detect_protocol_from_model, list_translators, normalize_canonical_messages

        trs = list_translators()
        protocols = {t["protocol"] for t in trs}
        self.assertTrue({"gemini", "openai_compatible", "openai_responses", "anthropic", "ollama"}.issubset(protocols))
        self.assertEqual(detect_protocol_from_model("gemini-3.5-flash-lite"), "gemini")
        self.assertEqual(detect_protocol_from_model("claude-sonnet-4"), "anthropic")
        self.assertEqual(detect_protocol_from_model("o3-mini"), "openai_responses")
        self.assertEqual(detect_protocol_from_model("qwen2.5-coder:7b"), "ollama")

        cleaned = normalize_canonical_messages([
            {"role": "assistant", "content": "ok", "_tool_traces": [{"name": "x"}], "attachments": [{"name": "a"}]}
        ])
        self.assertNotIn("_tool_traces", cleaned[0])
        self.assertNotIn("attachments", cleaned[0])

    def test_native_react_loop_tool_traces_and_midrun_steering_holds_final(self) -> None:
        from src.agents.execution_controller import ExecutionController

        cfg = load_config(PROJECT_ROOT / "config.yaml")
        ctrl = ExecutionController("test_steer")

        class SteeringScriptedLLM:
            def __init__(self) -> None:
                self.calls = 0

            def chat(self, model, messages, tools=None, temperature=0.1):
                self.calls += 1
                if self.calls == 1:
                    # Direct native tool call by orchestrator (no forced sub-agent)
                    return LLMResponse(
                        tool_calls=[ToolCall(id="t1", name="read_file_range", arguments={"path": "app.py", "start_line": 1, "end_line": 2})]
                    )
                if self.calls == 2:
                    # User injects steering right as model is about to produce final answer!
                    ctrl.inject_steer("ช่วยแปลเป็นภาษาไทยด้วย")
                    return LLMResponse(content="Draft English answer")
                # Call 3 must see the injected steering message!
                last_user = [m["content"] for m in messages if m.get("role") == "user"][-1]
                assert "ช่วยแปลเป็นภาษาไทยด้วย" in last_user
                return LLMResponse(content="คำตอบสุดท้ายภาษาไทยที่รวมคำสั่งแทรกแล้ว")

            def summarize(self, model, prompt):
                return "summary"

        orch = Orchestrator(
            config=cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            llm_client=SteeringScriptedLLM(),
            confirm_shell_fn=lambda c: True,
        )
        reply = orch.handle_user_message("อ่าน app.py ให้หน่อย", controller=ctrl)
        self.assertEqual(reply, "คำตอบสุดท้ายภาษาไทยที่รวมคำสั่งแทรกแล้ว")
        self.assertTrue(orch.agent.last_run_was_steered)
        self.assertEqual(len(orch.agent.last_tool_traces), 1)
        self.assertEqual(orch.agent.last_tool_traces[0]["name"], "read_file_range")
        # Verify _tool_traces persisted on assistant message for UI cards
        last_msg = orch.memory.l1_messages[-1]
        self.assertEqual(last_msg["role"], "assistant")
        self.assertEqual(len(last_msg.get("_tool_traces", [])), 1)

    def test_isolated_profiles_cross_session_recall_and_self_improvement(self) -> None:
        cfg = load_config(PROJECT_ROOT / "config.yaml")
        prof_dir = self.ws / "profiles"
        prof_dir.mkdir(parents=True, exist_ok=True)
        for f in (PROJECT_ROOT / "profiles").glob("*.md"):
            (prof_dir / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")

        fake_llm = _V17SimpleFakeLLM([LLMResponse(content="ok1"), LLMResponse(content="ok2")])
        orch = Orchestrator(
            config=cfg,
            workspace_root=self.ws,
            profiles_dir=prof_dir,
            llm_client=fake_llm,
        )
        orch.handle_user_message("โปรเจกต์นี้ใช้ FastAPI กับ PostgreSQL นะ")
        first_sess_id = orch.get_active_session_id()

        # Create & switch to a brand-new isolated profile
        orch.create_profile("frontend_pro", "# Profile: Frontend Pro\nExpert in React & CSS")
        sess_fe = orch.switch_profile("frontend_pro")
        self.assertEqual(orch.active_profile, "frontend_pro")
        self.assertNotEqual(sess_fe["id"], first_sess_id)
        self.assertEqual(len(orch.memory.l1_messages), 0)  # Truly isolated context!

        # Cross-session search recalls the other profile's session!
        search_out = orch.self_manage_tools.search_sessions_history("PostgreSQL")
        self.assertIn(first_sess_id, search_out)
        transcript = orch.self_manage_tools.read_session_history(first_sess_id)
        self.assertIn("FastAPI", transcript)

        # Auto self-improvement lesson persists into lessons_learned.md and loads in system prompt
        res_lesson = orch.record_lesson("Always run ruff before commit", category="workflow", scope="global")
        self.assertTrue(res_lesson.startswith("OK:"))
        self.assertIn("Always run ruff before commit", orch.memory.load_system_prompt())

    def test_web_v17_execution_profiles_and_session_endpoints(self) -> None:
        import threading
        import httpx
        from src.web.server import create_server
        cfg_copy = self.ws / "config.yaml"
        cfg_copy.write_text((PROJECT_ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
        server, ctx = create_server(
            workspace_root=self.ws,
            config_path=cfg_copy,
            host="127.0.0.1",
            port=0,
            llm_client=_V17SimpleFakeLLM([LLMResponse(content="v17 ready")]),
        )
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with httpx.Client(timeout=10.0) as client:
                # Translators endpoint
                r_tr = client.get(f"{base}/api/translators").json()
                self.assertGreaterEqual(len(r_tr["translators"]), 5)

                # Execution pause/resume/steer endpoints
                r_st = client.post(f"{base}/api/execution/steer", json={"text": "เพิ่ม unit test ด้วย"}).json()
                self.assertTrue(r_st["ok"])
                steer_id = r_st["item"]["id"]
                self.assertEqual(len(r_st["execution"]["steering_queue"]), 1)
                r_del = client.delete(f"{base}/api/execution/steer/{steer_id}").json()
                self.assertTrue(r_del["deleted"])

                # Session rename, pin, export
                sess_id = client.get(f"{base}/api/sessions").json()["active_session_id"]
                r_ren = client.patch(f"{base}/api/sessions/{sess_id}", json={"title": "Renamed Sprint"}).json()
                self.assertEqual(r_ren["session"]["title"], "Renamed Sprint")
                r_pin = client.patch(f"{base}/api/sessions/{sess_id}", json={"toggle_pin": True}).json()
                self.assertTrue(r_pin["session"]["pinned"])
                r_exp = client.get(f"{base}/api/sessions/{sess_id}/export")
                self.assertEqual(r_exp.status_code, 200)
                self.assertIn("Renamed Sprint", r_exp.text)
        finally:
            server.shutdown()
            server.server_close()


class TestV20UltraLeanPerformanceEdition(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "a.py").write_text("VAL = 10\n", encoding="utf-8")
        (self.ws / "untouched.py").write_text("KEEP = True\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_bm25_multilingual_thai_and_english_ranking(self) -> None:
        from src.memory.bm25 import rank_bm25

        docs = [
            {"id": "d1", "text": "การตั้งค่าฐานข้อมูล PostgreSQL และ connection pool"},
            {"id": "d2", "text": "ระบบล็อกอิน JWT token และการตรวจสอบสิทธิ์ผู้ใช้"},
            {"id": "d3", "text": "Frontend CSS grid layout"},
        ]
        ranked = rank_bm25("ล็อกอิน JWT", docs, text_fn=lambda d: d["text"], limit=2)
        self.assertGreaterEqual(len(ranked), 1)
        self.assertEqual(ranked[0][1]["id"], "d2")

    def test_copy_on_write_checkpoint_only_backs_up_mutated_files(self) -> None:
        from src.tools.checkpoint_tools import CheckpointManager
        from src.tools.fs_tools import FileSystemTools

        mgr = CheckpointManager(self.ws, self.ws / "workspace_memory")
        fs = FileSystemTools(self.ws, on_before_write=mgr.record_pre_mutation)

        msg = mgr.create_checkpoint(label="CoW Test", cow=True)
        self.assertIn("Copy-on-Write", msg)
        # 0 files copied upfront!
        self.assertEqual(mgr.list_checkpoints()[0]["file_count"], 0)

        # Mutate a.py and create brand new file new.py
        self.assertTrue(fs.patch_file("a.py", "VAL = 10", "VAL = 999").startswith("OK:"))
        self.assertTrue(fs.create_file("new.py", "X = 1\n").startswith("OK:"))
        # Only 2 touched files tracked (untouched.py was never copied!)
        self.assertEqual(mgr.list_checkpoints()[0]["file_count"], 2)

        rb = mgr.rollback_checkpoint()
        self.assertTrue(rb.startswith("OK:"))
        self.assertEqual((self.ws / "a.py").read_text(encoding="utf-8"), "VAL = 10\n")
        self.assertFalse((self.ws / "new.py").exists())
        self.assertTrue((self.ws / "untouched.py").exists())

    def test_repeat_call_loop_guard_and_lazy_system_prompt(self) -> None:
        cfg = load_config(PROJECT_ROOT / "config.yaml")

        class RepeatLLM:
            def __init__(self) -> None:
                self.calls = 0

            def chat(self, model, messages, tools=None, temperature=0.1):
                self.calls += 1
                if self.calls in (1, 2):
                    return LLMResponse(tool_calls=[ToolCall(id=f"c{self.calls}", name="read_file_range", arguments={"path": "a.py", "start_line": 1, "end_line": 1})])
                # Turn 3 must receive the LOOP_GUARD warning!
                tool_msgs = [m["content"] for m in messages if m.get("role") == "tool"]
                assert any("[LOOP_GUARD]" in tm for tm in tool_msgs)
                return LLMResponse(content="Recovered after loop guard")

            def summarize(self, model, prompt):
                return "summary"

        orch = Orchestrator(
            config=cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            llm_client=RepeatLLM(),
        )
        # Write a huge repo_map.md to verify Lazy System Prompt saves tokens in chat mode
        (orch.memory_dir / "repo_map.md").write_text("# Huge Map\n" + ("def fn(): pass\n" * 400), encoding="utf-8")
        orch.memory.lean_mode = True
        lean_len = len(orch.memory.load_system_prompt())
        orch.memory.lean_mode = False
        full_len = len(orch.memory.load_system_prompt())
        self.assertLess(lean_len * 2, full_len)

        reply = orch.handle_user_message("อ่าน a.py")
        self.assertEqual(reply, "Recovered after loop guard")

    def test_interactive_shell_approval_and_auto_approve(self) -> None:
        import threading
        from src.agents.execution_controller import ExecutionController

        ctrl = ExecutionController("sess_appr")
        result_box: list[bool] = []

        def worker():
            result_box.append(ctrl.request_shell_approval("npm run build", timeout=5.0))

        t = threading.Thread(target=worker)
        t.start()
        # Wait briefly until pending_approval is set
        for _ in range(50):
            if ctrl.snapshot()["pending_approval"]:
                break
            import time
            time.sleep(0.02)
        self.assertIsNotNone(ctrl.snapshot()["pending_approval"])
        ctrl.resolve_approval(True)
        t.join(timeout=2.0)
        self.assertEqual(result_box, [True])

        # Auto-approve mode approves immediately without blocking
        ctrl.set_auto_approve_shell(True)
        self.assertTrue(ctrl.request_shell_approval("pytest -q", timeout=1.0))


class TestV40UnlimitedProgressLoop(unittest.TestCase):
    """Verify v40 unlimited progress-driven loop (>25 steps works smoothly) AND smart A->B->A->B cycle detection stops stuck loops."""

    def test_unlimited_loop_completes_26_distinct_steps(self) -> None:
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        from src.llm_client import LLMResponse, ToolCall

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_file = root / "config.yaml"
            cfg_file.write_text("limits:\n  max_agent_turns: 0\n", encoding="utf-8")
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "orchestrator.md").write_text("# Orchestrator\n", encoding="utf-8")

            # 26 distinct progress steps + 1 final answer = 27 turns (> old 20-turn cap!)
            responses = [
                LLMResponse(
                    content="",
                    tool_calls=[ToolCall(id=f"c_{i}", name="find_files", arguments={"pattern": f"step_{i}"})],
                )
                for i in range(1, 27)
            ]
            responses.append(LLMResponse(content="ทำงานครบทั้ง 26 ขั้นตอนเรียบร้อยแล้วครับ!"))

            orch = Orchestrator(
                config=load_config(cfg_file),
                workspace_root=root,
                profiles_dir=profiles_dir,
                config_path=cfg_file,
                llm_client=FakeLLMClient(responses),
            )
            reply = orch.handle_user_message("ทำงาน 26 ขั้นตอนให้ครบ")
            self.assertIn("26 ขั้นตอน", reply)
            self.assertEqual(len(orch.agent.last_tool_traces), 26)

    def test_cycle_detector_stops_ab_ab_ab_infinite_loop(self) -> None:
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        from src.llm_client import LLMResponse, ToolCall

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_file = root / "config.yaml"
            cfg_file.write_text("limits:\n  max_agent_turns: 0\n", encoding="utf-8")
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "orchestrator.md").write_text("# Orchestrator\n", encoding="utf-8")

            # Repeating A -> B -> A -> B -> A -> B cycle, followed by forced summary
            responses = []
            for i in range(3):
                responses.append(LLMResponse(content="", tool_calls=[ToolCall(id=f"a_{i}", name="find_files", arguments={"pattern": "aaa"})]))
                responses.append(LLMResponse(content="", tool_calls=[ToolCall(id=f"b_{i}", name="find_files", arguments={"pattern": "bbb"})]))
            responses.append(LLMResponse(content="หยุดลูปและสรุปผลให้เรียบร้อยครับ"))

            orch = Orchestrator(
                config=load_config(cfg_file),
                workspace_root=root,
                profiles_dir=profiles_dir,
                config_path=cfg_file,
                llm_client=FakeLLMClient(responses),
            )
            reply = orch.handle_user_message("ทดสอบกันลูป")
            self.assertIn("หยุดลูป", reply)
            self.assertEqual(len(orch.agent.last_tool_traces), 6)


class TestV50ThreeFlowsAndNaturalSafeCoalescing(unittest.TestCase):
    def test_three_unlimited_flows_and_natural_safe_coalescing(self) -> None:
        from src.agents.base_agent import BaseAgent, normalize_flow_mode
        from src.agents.execution_controller import ExecutionController
        from src.config_loader import load_config
        from src.memory.memory_manager import MemoryManager
        from src.tools.registry import ToolRegistry

        self.assertEqual(normalize_flow_mode("chat"), "chat")
        self.assertEqual(normalize_flow_mode("coding"), "coding")
        self.assertEqual(normalize_flow_mode("plan"), "plan")

        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            mem = MemoryManager("orchestrator", cfg, PROJECT_ROOT / "profiles", Path(tmp) / "mem")
            reg = ToolRegistry()
            ctrl = ExecutionController("test_v50")

            # Seed stale steering item before run -> start_run() MUST wipe it (zero ghost steering!)
            ctrl.inject_steer("stale_old_item")
            self.assertTrue(ctrl.has_steering())

            seen_systems: list[str] = []
            call_count = [0]

            tc_self = self
            class _CoalesceLLM:
                def chat(self, model, messages, tools=None, temperature=0.1):
                    call_count[0] += 1
                    seen_systems.append(messages[0]["content"])
                    if call_count[0] == 1:
                        # Simulate user typing a natural follow-up while LLM is thinking on turn 1!
                        ctrl.inject_steer("อ้อ ขอเพิ่มตัวอย่างโค้ดด้วยนะ")
                        return LLMResponse(content="คำตอบร่างเก่าที่ยังไม่ควรส่งออก")
                    # Turn 2 sees BOTH user messages cleanly and produces one unified final reply!
                    user_texts = [m["content"] for m in messages if m.get("role") == "user"]
                    tc_self.assertIn("อ้อ ขอเพิ่มตัวอย่างโค้ดด้วยนะ", user_texts)
                    return LLMResponse(content="คำตอบรวมสมบูรณ์พร้อมตัวอย่างโค้ดครับ")

                def summarize(self, model, prompt):
                    return "sum"

            agent = BaseAgent("orchestrator", cfg, _CoalesceLLM(), mem, reg, controller=ctrl)
            reply = agent.run("ช่วยอธิบาย Python decorator หน่อย", controller=ctrl, mode="coding")
            self.assertEqual(reply, "คำตอบรวมสมบูรณ์พร้อมตัวอย่างโค้ดครับ")
            self.assertEqual(call_count[0], 2)
            self.assertTrue(any("ACTIVE FLOW: CODING" in s for s in seen_systems))
            # Stale draft reply must NOT appear in saved l1_messages!
            saved_asst = [m["content"] for m in mem.l1_messages if m.get("role") == "assistant"]
            self.assertEqual(saved_asst, ["คำตอบรวมสมบูรณ์พร้อมตัวอย่างโค้ดครับ"])
            # Follow-up message saved cleanly without robotic prefix!
            saved_users = [m["content"] for m in mem.l1_messages if m.get("role") == "user"]
            self.assertEqual(saved_users, ["ช่วยอธิบาย Python decorator หน่อย", "อ้อ ขอเพิ่มตัวอย่างโค้ดด้วยนะ"])

    def test_telegram_silent_coalescing_and_default_chat_flow(self) -> None:
        from src.agents.execution_controller import ExecutionController
        from src.channels.bot_bridge import BotBridgeManager, ChannelConfig

        ctrl = ExecutionController("ch_telegram")
        seen_modes: list[str] = []

        def fake_chat(text, role, atts, channel="telegram", mode="chat", on_progress_event=None):
            seen_modes.append(mode)
            return {"reply": "ok"}

        bridge = BotBridgeManager(
            channels={"telegram": ChannelConfig(name="telegram", type="telegram", enabled=True, bot_token="TEST")},
            chat_callback=fake_chat,
            controller_getter=lambda ch: ctrl,
        )
        # Normal message uses default 'chat' flow
        r1 = bridge.handle_telegram_webhook({"message": {"message_id": 1, "chat": {"id": 55}, "text": "หวัดดี"}}, send_reply=False)
        self.assertTrue(r1["ok"])
        self.assertEqual(seen_modes, ["chat"])

        # Busy chat silently coalesces follow-up without robotic "รับข้อความแทรกกลางคันแล้วครับ" reply
        bridge._active_runs["telegram:55"] = True
        r2 = bridge.handle_telegram_webhook({"message": {"message_id": 2, "chat": {"id": 55}, "text": "ขอสั้นๆ นะ"}}, send_reply=False)
        bridge._active_runs["telegram:55"] = False
        self.assertTrue(r2["silent_coalesced"])
        self.assertEqual(r2["reply"], "")
        self.assertFalse(r2["sent"])
        self.assertTrue(ctrl.has_steering())


class TestFoundationAndAgents(unittest.TestCase):
    def test_v141_core_api_v1_cors_auth_and_headless(self) -> None:
        """v141 (Core API Phase 1): Verify /api/v1/* path normalization, Bearer/X-API-Key auth, CORS headers, key creation/revocation, and --api-only headless mode."""
        import urllib.request
        import urllib.error
        from src.web.server import create_server

        with tempfile.TemporaryDirectory() as td:
            cfg_p = Path(td) / "config.yaml"
            cfg_p.write_text("default_provider: gemini_native\n", encoding="utf-8")
            server, ctx = create_server(td, cfg_p, host="127.0.0.1", port=0, api_only=True)
            port = server.server_address[1]
            import threading
            th = threading.Thread(target=server.serve_forever, daemon=True)
            th.start()
            try:
                base = f"http://127.0.0.1:{port}"
                # 1. Headless root returns JSON service info
                with urllib.request.urlopen(f"{base}/") as r:
                    root_j = json.loads(r.read().decode("utf-8"))
                    self.assertTrue(root_j["headless"])
                    self.assertEqual(root_j["api_version"], "v1")
                    self.assertEqual(r.headers.get("X-Prisma-API-Version"), "v1")

                # 2. Public /api/v1/health works with CORS headers
                req_h = urllib.request.Request(f"{base}/api/v1/health", headers={"Origin": "capacitor://localhost"})
                with urllib.request.urlopen(req_h) as r:
                    hj = json.loads(r.read().decode("utf-8"))
                    self.assertTrue(hj["ok"])
                    self.assertEqual(hj["service"], "prisma-core-api")
                    self.assertEqual(r.headers.get("Access-Control-Allow-Origin"), "capacitor://localhost")

                # 3. Create app key & enable require_auth_all -> verify 401 without key and 200 with Bearer key
                created = ctx.core_api.create_key("Flutter Mobile App")
                app_key = created["key"]
                ctx.core_api.update_config({"require_auth_all": True})

                with self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(f"{base}/api/v1/core/config")
                self.assertEqual(cm.exception.code, 401)

                req_auth = urllib.request.Request(
                    f"{base}/api/v1/core/config",
                    headers={"Authorization": f"Bearer {app_key}"},
                )
                with urllib.request.urlopen(req_auth) as r:
                    cj = json.loads(r.read().decode("utf-8"))
                    self.assertTrue(cj["ok"])
                    self.assertTrue(cj["core_api"]["require_auth_all"])

                # 4. Revoke key -> 401 again
                self.assertTrue(ctx.core_api.revoke_key(created["id"]))
                with self.assertRaises(urllib.error.HTTPError) as cm2:
                    urllib.request.urlopen(req_auth)
                self.assertEqual(cm2.exception.code, 401)
            finally:
                server.shutdown()
                ctx.shutdown()
                server.server_close()


    def test_v152_scratchpad_rollup_preserves_args_and_tail_errors(self):
        """v152: Verify _rollup_work_scratchpad preserves exact tool command args and tail error text (never chopping off Gradle/Python errors) plus Dead Ends prompt."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = load_config(root)
            captured = []

            def _mock_sum(p: str) -> str:
                captured.append(p)
                return "Dead Ends: flutter build apk failed with Changes are not tracked"

            (root / "profiles").mkdir(exist_ok=True)
            orch = Orchestrator(cfg, root, root / "profiles")
            mem = orch.memory
            mem.summarize_fn = _mock_sum
            mem.add_message({"role": "user", "content": "build apk"})
            long_gradle_out = ("A" * 400) + "\nExecution failed for task ':app:compileReleaseKotlin'.\n> Changes are not tracked, unable determine incremental changes."
            for i in range(8):
                mem.add_message({
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [{
                        "id": f"c{i}",
                        "type": "function",
                        "function": {"name": "run_shell", "arguments": json.dumps({"command": f"flutter build apk --release #{i}"})},
                    }],
                })
                mem.add_message({
                    "role": "tool",
                    "tool_call_id": f"c{i}",
                    "name": "run_shell",
                    "content": long_gradle_out,
                })
            card, did = orch.agent._rollup_work_scratchpad("", keep_recent_tool_msgs=4)
            self.assertTrue(did)
            self.assertEqual(len(captured), 1)
            self.assertIn("command=flutter build apk --release #0", captured[0])
            self.assertIn("Changes are not tracked", captured[0])
            self.assertIn("Dead Ends", captured[0])
            self.assertIn("Changes are not tracked", card)

