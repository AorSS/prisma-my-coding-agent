from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestPhase2And3MultiAgent(unittest.TestCase):
    """Phase 2 & 3 DoD: Auto-Compact at 70%, Permission Matrix, Delegation, Blackboard."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "app.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
        self.cfg = load_config(PROJECT_ROOT / "config.yaml")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_level1_truncation_and_level2_auto_compact(self) -> None:
        long_output = "\n".join(f"line {i}" for i in range(1, 201))
        truncated = truncate_tool_output(long_output, max_lines=100)
        self.assertIn("... [TRUNCATED 100 LINES] ...", truncated)

        self.cfg.limits.max_context_tokens = 250
        self.cfg.limits.compact_threshold_ratio = 0.70
        self.cfg.limits.keep_recent_turns = 2

        fake_llm = FakeLLMClient([])
        mm = MemoryManager(
            role="coder",
            config=self.cfg,
            profiles_dir=PROJECT_ROOT / "profiles",
            workspace_memory_dir=self.ws / "workspace_memory",
            summarize_fn=lambda p: fake_llm.summarize("compressor", p),
        )
        for i in range(6):
            mm.add_message({"role": "user", "content": f"Message {i} " + ("x" * 180)})
        _, did_compact = mm.build_messages_for_llm()
        self.assertTrue(did_compact)
        self.assertEqual(fake_llm.summary_calls, 1)

    def test_multi_agent_delegation_and_permission_enforcement(self) -> None:
        events: list[tuple[str, str]] = []
        script = [
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="c1",
                        name="delegate_task",
                        arguments={"agent_role": "architect", "instruction": "Inspect app.py"},
                    )
                ]
            ),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="a1",
                        name="patch_file",
                        arguments={"path": "app.py", "search_block": "a - b", "replace_block": "a + b"},
                    ),
                    ToolCall(
                        id="a2",
                        name="update_blackboard",
                        arguments={"filename": "current_spec.md", "content": "# Spec\nFix add()"},
                    ),
                ]
            ),
            LLMResponse(content="Spec written."),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="c2",
                        name="create_roadmap",
                        arguments={"content": "# Roadmap\nFix add bug", "project_goal": "Fix add()"},
                    ),
                    ToolCall(
                        id="c3",
                        name="add_tasks",
                        arguments={"tasks": [{"id": "T-01", "phase": "Phase 1", "title": "Fix add()", "depends_on": []}]},
                    ),
                ]
            ),
            LLMResponse(
                tool_calls=[
                    ToolCall(id="c4", name="update_task", arguments={"task_id": "T-01", "status": "in_progress"}),
                    ToolCall(id="c5", name="delegate_task", arguments={"agent_role": "coder", "instruction": "Patch app.py"}),
                ]
            ),
            LLMResponse(
                tool_calls=[
                    ToolCall(
                        id="k1",
                        name="patch_file",
                        arguments={"path": "app.py", "search_block": "return a - b", "replace_block": "return a + b"},
                    )
                ]
            ),
            LLMResponse(content="Patched app.py."),
            LLMResponse(
                tool_calls=[
                    ToolCall(id="c6", name="update_task", arguments={"task_id": "T-01", "status": "in_review"}),
                    ToolCall(id="c7", name="update_task", arguments={"task_id": "T-01", "status": "done", "notes": "Verified"}),
                ]
            ),
            LLMResponse(content="All tasks completed."),
        ]

        orch = Orchestrator(
            config=self.cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            skills_dir=PROJECT_ROOT / "skills",
            llm_client=FakeLLMClient(script),
            on_event=lambda et, msg: events.append((et, msg)),
            approve_plan_fn=lambda roadmap, plan: True,
        )
        self.assertEqual(orch.handle_user_message("Fix add() in app.py"), "All tasks completed.")
        self.assertIn("return a + b", (self.ws / "app.py").read_text(encoding="utf-8"))
        self.assertTrue(any("PERMISSION_DENIED" in msg for et, msg in events if et == "tool_result"))


class TestSkillsAndSessions(unittest.TestCase):
    """Verify Transparent Skill System (Progressive Disclosure) and Persistent Session Manager."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        self.cfg = load_config(PROJECT_ROOT / "config.yaml")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_skill_discovery_toggle_create_and_progressive_index(self) -> None:
        skills_dir = self.ws / "skills"
        sm = SkillManager(skills_dir)

        res = sm.create_skill("api_design", "REST API design rules", allowed_roles=["architect", "coder"])
        self.assertTrue(res.startswith("OK:"))

        # Progressive index shows skill to coder, hides from qa_reviewer
        self.assertIn("api_design", sm.build_index_prompt("coder"))
        self.assertEqual(sm.build_index_prompt("qa_reviewer"), "")

        # Loading skill checks role permissions
        self.assertTrue(sm.load_skill("api_design", role="qa_reviewer").startswith("PERMISSION_DENIED:"))
        self.assertIn("# Skill: api_design", sm.load_skill("api_design", role="coder"))

        # Disable & re-enable
        self.assertTrue(sm.set_enabled("api_design", False).startswith("OK:"))
        self.assertTrue(sm.load_skill("api_design", role="coder").startswith("ERROR:"))
        self.assertTrue(sm.set_enabled("api_design", True).startswith("OK:"))
        self.assertIn("# Skill: api_design", sm.load_skill("api_design", role="coder"))

    def test_session_persistence_auto_save_and_resume(self) -> None:
        orch = Orchestrator(
            config=self.cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            skills_dir=PROJECT_ROOT / "skills",
            llm_client=FakeLLMClient([LLMResponse(content="Hello from session 1!")]),
        )
        sess1_id = orch.get_active_session_id()
        reply = orch.handle_user_message("Remember alpha-42")
        self.assertEqual(reply, "Hello from session 1!")
        self.assertGreaterEqual(len(orch.memory.l1_messages), 2)

        # Create session 2 -> L1 is cleared
        sess2 = orch.new_session("Feature B")
        self.assertNotEqual(sess2["id"], sess1_id)
        self.assertEqual(orch.memory.l1_messages, [])

        # Resume session 1 -> L1 messages restored cleanly
        restored = orch.resume_session(sess1_id)
        self.assertEqual(restored["id"], sess1_id)
        self.assertTrue(any("alpha-42" in str(m.get("content", "")) for m in orch.memory.l1_messages))
        self.assertGreaterEqual(len(orch.list_sessions()), 2)


class TestV19VirtualRAMKnowledgeGraphAndSilentAutonomy(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "mod.py").write_text("X = 1\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_l2_virtual_ram_stage_and_hard_flush(self) -> None:
        from src.memory.virtual_ram import VirtualRAMManager

        vram = VirtualRAMManager(self.ws / "workspace_memory")
        self.assertTrue(vram.init_subtask_ram("T-01").startswith("OK:"))
        self.assertTrue(vram.write_scratchpad("Hypothesis: check edge case", "analysis").startswith("OK:"))
        self.assertIn("check edge case", vram.read_scratchpad())
        self.assertTrue(vram.hard_flush("T-01").startswith("OK:"))
        self.assertIn("is empty", vram.read_scratchpad())

    def test_l3_knowledge_graph_idempotency(self) -> None:
        from src.memory.knowledge_graph import KnowledgeGraphManager

        kg = KnowledgeGraphManager(self.ws / "workspace_memory")
        r1 = kg.upsert_node("AuthModule", "decision", "Use JWT RS256", source_message_id="msg_101")
        self.assertTrue(r1.startswith("OK:"))
        # Re-processing same message_id or same content must be idempotent!
        r2 = kg.upsert_node("AuthModule", "decision", "Use JWT RS256", source_message_id="msg_101")
        self.assertTrue(r2.startswith("SKIPPED_IDEMPOTENT:"))
        r3 = kg.upsert_node("AuthModule", "decision", "Different text", source_message_id="msg_101")
        self.assertTrue(r3.startswith("SKIPPED_IDEMPOTENT:"))
        self.assertEqual(len(kg.query("AuthModule")), 1)
        self.assertIn("AuthModule", kg.render_prompt_summary())

    def test_silent_autonomy_cascade_blocks_dependent_and_completes_independent_task(self) -> None:
        cfg = load_config(PROJECT_ROOT / "config.yaml")

        class SilentAutonomyLLM:
            def chat(self, model, messages, tools=None, temperature=0.1):
                joined = str(messages[-1].get("content", "")) if messages else ""
                if "T-FAIL" in joined and "VERDICT" in joined:
                    return LLMResponse(content="AssertionError: broken\nVERDICT: FAIL")
                if "T-INDEP" in joined and "VERDICT" in joined:
                    return LLMResponse(content="All tests green\nVERDICT: PASS")
                return LLMResponse(content="Patch applied cleanly")

            def summarize(self, model, prompt):
                return "summary"

        orch = Orchestrator(
            config=cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            llm_client=SilentAutonomyLLM(),
        )
        orch.todo_engine.add_tasks([
            {"id": "T-FAIL", "title": "Failing task", "depends_on": []},
            {"id": "T-DEP", "title": "Dependent on T-FAIL", "depends_on": ["T-FAIL"]},
            {"id": "T-INDEP", "title": "Independent task", "depends_on": []},
        ])
        res = orch.run_todo_loop(auto_approve=True, parallel=False)
        self.assertEqual(res["status"], "BLOCKED")
        self.assertIn("T-INDEP", res["completed_tasks"])
        status_map = {t["id"]: t["status"] for t in orch.get_todo_data()["tasks"]}
        self.assertEqual(status_map["T-FAIL"], "blocked")
        self.assertEqual(status_map["T-DEP"], "blocked")
        self.assertEqual(status_map["T-INDEP"], "done")
        # Both blocker and task_summary must be indexed in L3 Knowledge Graph
        self.assertTrue(any(n["kind"] == "blocker" for n in orch.knowledge_graph.query()))
        self.assertTrue(any(n["kind"] == "task_summary" for n in orch.knowledge_graph.query()))

    def test_web_v19_knowledge_graph_and_vram_endpoints(self) -> None:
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
            llm_client=_V17SimpleFakeLLM([LLMResponse(content="ok")]),
        )
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with httpx.Client(timeout=10.0) as client:
                r1 = client.post(f"{base}/api/knowledge-graph", json={"entity": "DBLayer", "kind": "module", "content": "Uses SQLite WAL", "source_message_id": "m_1"}).json()
                self.assertTrue(r1["message"].startswith("OK:"))
                r2 = client.get(f"{base}/api/knowledge-graph?q=DBLayer").json()
                self.assertEqual(len(r2["nodes"]), 1)
                r3 = client.post(f"{base}/api/virtual-ram/flush", json={}).json()
                self.assertTrue(r3["message"].startswith("OK:"))
        finally:
            server.shutdown()
            server.server_close()


class TestV22UniversalTranslatorsDiffAndTokenCompression(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_all_ten_translators_build_parse_and_detect(self) -> None:
        from src.config_loader import ProviderConfig, RoleModelConfig
        from src.translators import (
            AzureOpenAITranslator,
            CohereTranslator,
            DeepSeekTranslator,
            LegacyPromptTranslator,
            MistralTranslator,
            detect_protocol_from_model,
            list_translators,
        )

        protos = {t["protocol"] for t in list_translators()}
        self.assertGreaterEqual(len(protos), 10)
        self.assertEqual(detect_protocol_from_model("deepseek-reasoner"), "deepseek")
        self.assertEqual(detect_protocol_from_model("codestral-latest"), "mistral")
        self.assertEqual(detect_protocol_from_model("command-r-plus"), "cohere")
        self.assertEqual(detect_protocol_from_model("llama-2-13b-chat"), "legacy_prompt")

        # Mistral 9-char alphanumeric tool_call_id normalization
        mtr = MistralTranslator(ProviderConfig(name="m", type="mistral", base_url="https://api.mistral.ai/v1", api_key="k"))
        _, _, m_payload = mtr.build_request(
            RoleModelConfig(provider="m", model="codestral-latest"),
            [
                {"role": "user", "content": "hi"},
                {"role": "assistant", "content": "", "tool_calls": [{"id": "very_long_call_id_12345", "type": "function", "function": {"name": "search_code", "arguments": "{}"}}]},
                {"role": "tool", "tool_call_id": "very_long_call_id_12345", "content": "ok"},
            ],
            None,
            0.1,
        )
        norm_id = m_payload["messages"][1]["tool_calls"][0]["id"]
        self.assertEqual(len(norm_id), 9)
        self.assertTrue(norm_id.isalnum())
        self.assertEqual(m_payload["messages"][2]["tool_call_id"], norm_id)

        # DeepSeek R1 strips temperature & <think>
        dtr = DeepSeekTranslator(ProviderConfig(name="d", type="deepseek", base_url="https://api.deepseek.com/v1", api_key="k"))
        _, _, d_payload = dtr.build_request(RoleModelConfig(provider="d", model="deepseek-reasoner"), [{"role": "user", "content": "hi"}], None, 0.2)
        self.assertNotIn("temperature", d_payload)
        parsed = dtr.parse_response({"choices": [{"message": {"content": "<think>internal</think>Final answer"}, "finish_reason": "stop"}]})
        self.assertEqual(parsed.content, "Final answer")

        # Cohere v2 build & parse
        ctr = CohereTranslator(ProviderConfig(name="c", type="cohere", base_url="https://api.cohere.com/v2", api_key="k"))
        url, _, _ = ctr.build_request(RoleModelConfig(provider="c", model="command-a"), [{"role": "user", "content": "hi"}], None, 0.1)
        self.assertTrue(url.endswith("/chat"))
        c_resp = ctr.parse_response({"message": {"content": [{"type": "text", "text": "cohere ok"}]}})
        self.assertEqual(c_resp.content, "cohere ok")

        # Azure OpenAI URL + api-key header
        atr = AzureOpenAITranslator(ProviderConfig(name="a", type="azure_openai", base_url="https://myres.openai.azure.com", api_key="azkey"))
        az_url, az_hdrs, _ = atr.build_request(RoleModelConfig(provider="a", model="gpt-4o"), [{"role": "user", "content": "hi"}], None, 0.1)
        self.assertIn("/openai/deployments/gpt-4o/chat/completions", az_url)
        self.assertEqual(az_hdrs["api-key"], "azkey")

        # LegacyPromptTranslator injects tool docs and parses fallback JSON
        ltr = LegacyPromptTranslator(ProviderConfig(name="l", type="legacy_prompt", base_url="http://127.0.0.1:1234/v1"))
        _, _, l_payload = ltr.build_request(
            RoleModelConfig(provider="l", model="llama-2-7b"),
            [{"role": "user", "content": "find"}],
            [{"type": "function", "function": {"name": "search_code", "description": "search", "parameters": {"type": "object", "properties": {}}}}],
            0.1,
        )
        self.assertNotIn("tools", l_payload)
        self.assertIn("search_code", l_payload["messages"][0]["content"])

    def test_two_stage_auto_compression_and_max_request_tokens_budget(self) -> None:
        cfg = load_config(PROJECT_ROOT / "config.yaml")
        cfg.limits.max_context_tokens = 4000
        cfg.limits.max_request_tokens = 1200
        cfg.limits.compact_threshold_ratio = 0.50
        cfg.limits.keep_recent_turns = 2

        orch = Orchestrator(
            config=cfg,
            workspace_root=self.ws,
            profiles_dir=PROJECT_ROOT / "profiles",
            llm_client=_V17SimpleFakeLLM([LLMResponse(content="## Compressed Context Summary\n- Short summary")]),
        )
        # Fill L1 with bulky conversation turns exceeding 50% of 1200
        for i in range(6):
            orch.memory.add_message({"role": "user", "content": f"Turn {i}: " + ("verbose code context " * 40)})
            orch.memory.add_message({"role": "assistant", "content": f"Reply {i}: " + ("detailed output " * 40)})

        before = orch.memory.get_token_usage()["current_tokens"]
        did = orch.memory.maybe_auto_compact(force=False)
        after = orch.memory.get_token_usage()["current_tokens"]
        self.assertTrue(did)
        self.assertLess(after, before)
        self.assertGreaterEqual(orch.memory.compression_stats["total_compressions"], 1)

    def test_inline_diff_attached_to_patch_tool_trace_and_web_token_config(self) -> None:
        import threading
        import httpx
        from src.web.server import create_server

        cfg_copy = self.ws / "config.yaml"
        cfg_copy.write_text((PROJECT_ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")

        class PatchLLM:
            def __init__(self) -> None:
                self.n = 0
            def chat(self, model, messages, tools=None, temperature=0.1):
                self.n += 1
                if self.n == 1:
                    return LLMResponse(tool_calls=[ToolCall(id="p1", name="patch_file", arguments={"path": "calc.py", "search_block": "return a - b", "replace_block": "return a + b"})])
                return LLMResponse(content="Fixed add()")
            def summarize(self, model, prompt):
                return "sum"

        server, ctx = create_server(self.ws, cfg_copy, host="127.0.0.1", port=0, llm_client=PatchLLM())
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with httpx.Client(timeout=10.0) as client:
                # 1. Run patch_file and verify unified diff is attached to tool_traces
                r_chat = client.post(f"{base}/api/chat", json={"message": "fix calc.py"}).json()
                self.assertEqual(len(r_chat["tool_traces"]), 1)
                self.assertIn("-    return a - b", r_chat["tool_traces"][0]["diff"])
                self.assertIn("+    return a + b", r_chat["tool_traces"][0]["diff"])

                # 2. Update token limits & auto-compression % live via /api/config/tokens
                r_tok = client.post(
                    f"{base}/api/config/tokens",
                    json={"max_request_tokens": 18000, "max_context_tokens": 36000, "compact_threshold_pct": 65, "keep_recent_turns": 3},
                ).json()
                self.assertTrue(r_tok["ok"])
                self.assertEqual(r_tok["token_usage"]["max_request_tokens"], 18000)
                self.assertEqual(r_tok["token_usage"]["threshold_pct"], 65)
        finally:
            server.shutdown()
            server.server_close()


class TestV34FullSelfAdminImportWebAndModes(unittest.TestCase):
    """Verify v34 full Web-UI parity self-management, memory, skill CRUD, file import, web search parser, and flow modes."""

    def test_full_self_admin_config_memory_profile_skill_and_import(self) -> None:
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as ext:
            root = Path(td)
            cfg_file = root / "config.yaml"
            cfg_file.write_text(Path("config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "orchestrator.md").write_text("# Orchestrator\n", encoding="utf-8")
            (profiles_dir / "friend_bot.md").write_text("# Friend Bot\n", encoding="utf-8")
            skills_dir = root / "skills"
            skills_dir.mkdir()

            ext_file = Path(ext) / "sample_data.txt"
            ext_file.write_text("hello from outside\n", encoding="utf-8")

            orch = Orchestrator(
                config=load_config(cfg_file),
                workspace_root=root,
                profiles_dir=profiles_dir,
                skills_dir=skills_dir,
                config_path=cfg_file,
                llm_client=FakeLLMClient([]),
            )

            # 1. Self-config (flow + timeout + provider)
            r_flow = orch.registry.execute("orchestrator", "manage_config", {"action": "set_flow", "mode": "plan", "depth": "high", "timeout_seconds": 240})
            self.assertIn("OK:", r_flow)
            self.assertEqual(orch.config.flow.mode, "plan")
            self.assertEqual(orch.config.flow.depth, "high")
            self.assertEqual(orch.config.flow.request_timeout_seconds, 240)

            # 2. Self-memory (write -> read -> search -> status)
            r_mw = orch.registry.execute("orchestrator", "manage_memory", {"action": "write", "target": "project_rules.md", "content": "Always answer in Thai."})
            self.assertIn("OK:", r_mw)
            r_mr = orch.registry.execute("orchestrator", "manage_memory", {"action": "read", "target": "project_rules.md"})
            self.assertIn("Always answer in Thai", r_mr)
            r_ms = orch.registry.execute("orchestrator", "manage_memory", {"action": "search", "query": "thai"})
            self.assertIn("project_rules.md", r_ms)

            # 3. Edit friend profile & auto-improve
            r_pf = orch.registry.execute("orchestrator", "manage_profile", {"action": "update", "role": "friend_bot", "content": "# Updated Friend\nBe extra helpful."})
            self.assertIn("OK:", r_pf)
            self.assertIn("Be extra helpful", (profiles_dir / "friend_bot.md").read_text(encoding="utf-8"))

            # 4. Full Skill CRUD (create -> read -> update -> delete)
            self.assertIn("OK:", orch.registry.execute("orchestrator", "manage_skill", {"action": "create", "name": "my_skill", "description": "desc", "instructions": "step 1"}))
            self.assertIn("step 1", orch.registry.execute("orchestrator", "manage_skill", {"action": "read", "name": "my_skill"}))
            self.assertIn("OK:", orch.registry.execute("orchestrator", "manage_skill", {"action": "update", "name": "my_skill", "description": "desc2", "instructions": "step 2"}))
            self.assertIn("step 2", orch.registry.execute("orchestrator", "manage_skill", {"action": "read", "name": "my_skill"}))
            self.assertIn("OK:", orch.registry.execute("orchestrator", "manage_skill", {"action": "delete", "name": "my_skill"}))

            # 5. Import external file into workspace
            r_imp = orch.registry.execute("orchestrator", "import_file", {"source": str(ext_file), "destination": "imported/data.txt"})
            self.assertIn("OK:", r_imp)
            self.assertEqual((root / "imported/data.txt").read_text(encoding="utf-8"), "hello from outside\n")

            # 6. Verify all self-admin + web_search tools are exposed in default core scope
            core_names = {s["function"]["name"] for s in orch.registry.get_schemas_for_role("orchestrator", tool_scope="core")}
            for must_have in ("manage_config", "manage_memory", "manage_profile", "manage_skill", "list_sessions_history", "import_file", "web_search", "web_fetch"):
                self.assertIn(must_have, core_names)


class TestV37FourPillarSelfEvolution(unittest.TestCase):
    """Verify v37 4-pillar post-answer background self-evolution (user_profile, memory+KG, profile rule, auto-skill)."""

    def test_four_pillar_post_answer_self_evolution_updates_all_layers(self) -> None:
        import json as _json
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_file = root / "config.yaml"
            cfg_file.write_text(Path("config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "orchestrator.md").write_text("# Orchestrator\n", encoding="utf-8")
            skills_dir = root / "skills"
            skills_dir.mkdir()

            orch = Orchestrator(
                config=load_config(cfg_file),
                workspace_root=root,
                profiles_dir=profiles_dir,
                skills_dir=skills_dir,
                config_path=cfg_file,
                llm_client=FakeLLMClient([]),
            )
            # Inject mock compressor returning structured 4-pillar JSON reflection
            orch._summarize_fn = lambda _p: _json.dumps(
                {
                    "user_preference": "ชอบคำตอบกระชับเป็นภาษาไทยและรันเทสต์ยืนยันเสมอ",
                    "memory_lesson": "ใช้ Google News RSS เพื่อดึงข่าวไทยปี 2026 ที่สดใหม่",
                    "profile_rule": "ให้ตรวจสอบวันที่ปัจจุบันก่อนค้นข้อมูลข่าวทุกครั้ง",
                    "knowledge_fact": {"entity": "WebSearch", "content": "รองรับ Google News RSS + DDG + Bing"},
                    "new_skill": {
                        "name": "thai_news_lookup",
                        "description": "ค้นข่าวไทยล่าสุดแบบระบุวันที่",
                        "instructions": "1. เรียก web_search พร้อมระบุปีปัจจุบัน 2. สรุปพร้อมแหล่งอ้างอิง",
                    },
                },
                ensure_ascii=False,
            )

            traces = [
                {"name": "web_search", "status": "ok"},
                {"name": "web_fetch", "status": "ok"},
            ]
            res = orch.run_post_answer_self_evolution("หาข่าวล่าสุดให้หน่อย", "สรุปข่าวล่าสุดเรียบร้อยครับ", traces)
            self.assertEqual(res["status"], "ok")
            self.assertTrue((orch.memory_dir / "user_profile.md").exists())
            self.assertIn("ชอบคำตอบกระชับ", (orch.memory_dir / "user_profile.md").read_text(encoding="utf-8"))
            self.assertIn("user_profile.md", orch.memory.load_system_prompt())
            self.assertIn("ตรวจสอบวันที่ปัจจุบัน", (profiles_dir / "orchestrator.md").read_text(encoding="utf-8"))
            self.assertTrue((skills_dir / "thai_news_lookup" / "SKILL.md").exists())
            self.assertTrue(len(orch.knowledge_graph.query(query="WebSearch")) >= 1)


class TestV48CoreAndPerProfileConfigSkillsEvolutionIsolation(unittest.TestCase):
    def test_per_profile_config_skills_and_independent_self_evolution(self) -> None:
        import json
        import shutil
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg_copy = ws / "config.yaml"
            shutil.copy(PROJECT_ROOT / "config.yaml", cfg_copy)
            prof_dir = ws / "profiles"
            prof_dir.mkdir()
            (prof_dir / "orchestrator.md").write_text("# Main Core Agent\n", encoding="utf-8")

            class _DummyLLM:
                def chat(self, model, messages, tools=None, temperature=0.1):
                    return LLMResponse(content="ok")
                def summarize(self, model, prompt):
                    return "sum"

            orch = Orchestrator(
                config=load_config(cfg_copy),
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=ws / "skills",
                config_path=cfg_copy,
                llm_client=_DummyLLM(),
            )
            # Create 2 completely independent profiles: alpha & beta
            orch.create_profile("alpha", "# Alpha Bot\nสายเขียนโค้ด")
            orch.create_profile("beta", "# Beta Bot\nสายวิเคราะห์ข่าว")

            # 1. Per-Profile Config Isolation (agents/<pid>/config.yaml)
            orch.save_profile_config_override(
                "alpha",
                {
                    "models": {"orchestrator": {"provider": "local_proxy", "model": "claude-sonnet-4-5"}},
                    "limits": {"max_request_tokens": 12000, "auto_self_improve": True},
                    "security": {"auto_approve_shell": True},
                },
            )
            orch.save_profile_config_override(
                "beta",
                {
                    "models": {"orchestrator": {"provider": "local_proxy", "model": "gemini-3.5-flash-lite"}},
                    "limits": {"max_request_tokens": 8000, "auto_self_improve": False},
                    "security": {"auto_approve_shell": False},
                },
            )

            cfg_alpha = orch.get_profile_config("alpha")
            cfg_beta = orch.get_profile_config("beta")
            cfg_core = orch.get_profile_config("orchestrator")

            self.assertEqual(cfg_alpha.models.for_role("alpha").model, "claude-sonnet-4-5")
            self.assertEqual(cfg_alpha.limits.max_request_tokens, 12000)
            self.assertTrue(cfg_alpha.security.auto_approve_shell)

            self.assertEqual(cfg_beta.models.for_role("beta").model, "gemini-3.5-flash-lite")
            self.assertEqual(cfg_beta.limits.max_request_tokens, 8000)
            self.assertFalse(cfg_beta.security.auto_approve_shell)

            # Core config remains untouched!
            self.assertEqual(cfg_core.limits.max_request_tokens, 16000)

            # 2. Per-Profile Isolated Skills (agents/<pid>/skills/)
            sm_alpha = orch.get_profile_skill_manager("alpha")
            sm_beta = orch.get_profile_skill_manager("beta")
            sm_alpha.create_skill("alpha_secret_skill", "Alpha only workflow", "Step 1: Alpha")
            sm_beta.create_skill("beta_news_skill", "Beta only workflow", "Step 1: Beta")

            alpha_names = [s.name for s in sm_alpha.discover(role="alpha")]
            beta_names = [s.name for s in sm_beta.discover(role="beta")]
            self.assertEqual(alpha_names, ["alpha_secret_skill"])
            self.assertEqual(beta_names, ["beta_news_skill"])
            self.assertNotIn("beta_news_skill", sm_alpha.build_index_prompt("alpha"))
            self.assertNotIn("alpha_secret_skill", sm_beta.build_index_prompt("beta"))

            # 3. Independent Post-Answer Self-Evolution per profile
            orch._summarize_fn = lambda _p: json.dumps({
                "user_preference": "Alpha ชอบตอบแบบสั้นมาก",
                "memory_lesson": "Alpha เรียนรู้วิธีรัน pytest เร็ว",
                "profile_rule": "Alpha ต้องตรวจ syntax เสมอ",
                "new_skill": {"name": "alpha_auto_skill", "description": "Auto skill for alpha", "instructions": "Run tests first"},
            })

            # Beta has auto_self_improve=False -> must be skipped!
            res_beta = orch.run_post_answer_self_evolution("q", "a", [{"name": "web_search", "status": "ok"}, {"name": "web_fetch", "status": "ok"}], profile_id="beta")
            self.assertEqual(res_beta["status"], "disabled")
            self.assertEqual([s.name for s in sm_beta.discover(role="beta")], ["beta_news_skill"])

            # Alpha has auto_self_improve=True -> updates ONLY Alpha's isolated folder + Alpha's isolated skills!
            res_alpha = orch.run_post_answer_self_evolution("q", "a", [{"name": "read_file_range", "status": "ok"}, {"name": "patch_file", "status": "ok"}], profile_id="alpha")
            self.assertEqual(res_alpha["status"], "ok")
            self.assertTrue((orch.memory_dir / "agents" / "alpha" / "skills" / "alpha_auto_skill" / "SKILL.md").exists())
            self.assertFalse((orch.memory_dir / "agents" / "beta" / "skills" / "alpha_auto_skill" / "SKILL.md").exists())
            self.assertIn("Alpha ชอบตอบแบบสั้นมาก", (orch.memory_dir / "agents" / "alpha" / "user_profile.md").read_text(encoding="utf-8"))
            self.assertFalse((orch.memory_dir / "agents" / "beta" / "user_profile.md").exists())

            # 4. Reset profile config returns cleanly to Core defaults
            orch.reset_profile_config("alpha")
            self.assertEqual(orch.get_profile_config("alpha").limits.max_request_tokens, 16000)


class TestMemoryAndPyramid(unittest.TestCase):
    def test_v76_three_mode_self_evolution_and_smart_updater_fix(self):
        """Verify Prisma v76 3-Mode Self-Evolution (off/prompt/background), Skill Composability awareness, and Smart Updater + Stale Banner Restart."""
        from src.web.server import SERVER_VERSION
        from src.config_loader import LimitsConfig
        from src.updater import UPDATABLE_ROOT_FILES

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        lim = LimitsConfig()
        self.assertEqual(lim.self_evolution_mode, "prompt")
        self.assertEqual(lim.self_evolution_interval, 3)
        self.assertEqual(lim.group_room_evolution, "speaker_only")

        for req_f in ("tunnel_hub.py", "start_mac_linux.sh", "start_windows.bat"):
            self.assertIn(req_f, UPDATABLE_ROOT_FILES)

        mm_txt = _read_py_bundle("src/memory/memory_manager.py")
        self.assertIn("SKILL ARCHITECTURE & COMPOSABILITY", mm_txt)
        self.assertIn("SELF-EVOLUTION MODE: PROMPT", mm_txt)

        html = _read_web_bundle()
        self.assertIn("saveSelfEvolutionSettings", html)
        self.assertIn("evoModeSelect", html)
        self.assertIn("รีสตาร์ทเซิร์ฟเวอร์ทันที", html)


    def test_v81_global_update_scope_and_memory_auto_recall_rag(self):
        """Verify Prisma v81 moves System Update to Global Core settings and auto-recalls cross-session Knowledge Graph & past sessions."""
        import tempfile, json
        from src.web.server import SERVER_VERSION
        from src.config_loader import AppConfig
        from src.memory.memory_manager import MemoryManager

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        # 1. Verify Global Core bar exists and update tab was removed from profile-scoped seg-tabs
        html = _read_web_bundle()
        self.assertIn('id="globalCoreSystemBar"', html)
        self.assertIn("openGlobalSystemUpdateTab", html)
        self.assertNotIn("switchCfgSubtab('update'", html)

        # 2. Verify MemoryManager proactive Auto-Recall RAG injects relevant Knowledge Graph & past session facts
        with tempfile.TemporaryDirectory() as td:
            mem_dir = Path(td)
            (mem_dir / "knowledge_graph.md").write_text(
                "## PaymentGateway\nWe use Stripe Webhook v3 on port 5678 with HMAC-SHA256.\n\n"
                "## UnrelatedTopic\nGardening tips for orchids and sunlight.\n",
                encoding="utf-8",
            )
            sdir = mem_dir / "sessions"
            sdir.mkdir(parents=True, exist_ok=True)
            (sdir / "sess_old.json").write_text(
                json.dumps({
                    "id": "sess_old",
                    "title": "Stripe Webhook Debugging",
                    "summary": "Fixed Stripe HMAC signature mismatch on port 5678",
                    "profile_id": "prisma",
                    "l1_messages": [],
                }),
                encoding="utf-8",
            )
            mm = MemoryManager(
                role="prisma",
                config=AppConfig(),
                profiles_dir=PROJECT_ROOT / "profiles",
                workspace_memory_dir=mem_dir,
            )
            mm.add_message({"role": "user", "content": "ช่วยเช็กเรื่อง Stripe Webhook กับ port 5678 หน่อยครับ"})
            sys_prompt = mm.load_system_prompt()
            self.assertIn("AUTO-RECALL MEMORY RAG", sys_prompt)
            self.assertIn("Stripe", sys_prompt)
            self.assertIn("5678", sys_prompt)


    def test_v97_session_switch_never_loses_reply_and_running_sessions_indicator(self):
        """v97: Isolated per-session Web execution prevents lost replies on session switch, exposes running_sessions, and removes emojis from Ctrl+K."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        srv_src = _read_server_bundle()
        self.assertIn("def list_running_sessions(self)", srv_src)
        self.assertIn('"running_sessions": ctx.list_running_sessions()', srv_src)
        self.assertIn("session_id=target_sess_id", srv_src)

        html = _read_web_bundle()
        self.assertIn('id="runningJobsWrap"', html)
        self.assertIn("function updateRunningSessionsUI(", html)
        self.assertIn("ri-puzzle-line", html)
        self.assertNotIn("🧩 เปิด Skills Studio", html)
        self.assertNotIn("🌗 สลับธีม", html)


    def test_v100_compaction_injects_summary_into_system_and_preserves_dialog(self) -> None:
        """v100: Rolling summary is injected into SYSTEM prompt (<PRIOR_CONVERSATION_SUMMARY>), never as a colliding user turn, and preserves conversation topics."""
        from src.config_loader import AppConfig
        from src.memory.compressor import COMPACT_PROMPT_TEMPLATE, auto_compact_messages
        self.assertIn("## Compressed Context Summary", COMPACT_PROMPT_TEMPLATE)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = AppConfig()
            cfg.limits.keep_recent_turns = 2
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=tmp_path / "workspace_memory",
                summarize_fn=lambda _p: "## Compressed Context Summary\n- **Conversation Topic & Context:** กำลังคุยเรื่องโดเมนและ DNS ของ Cloudflare Tunnel\n- **Files Inspected:** tunnel_hub.py",
            )
            mem.add_message({"role": "user", "content": "ช่วยเช็ค tunnel_hub.py หน่อย"})
            mem.add_message({"role": "assistant", "content": "ตรวจสอบ tunnel_hub.py และ Root 404 เรียบร้อยแล้ว"})
            mem.add_message({"role": "user", "content": "เรื่องโดเมน Cloudflare Tunnel ทำงานยังไง"})
            mem.add_message({"role": "assistant", "content": "ต้องมีชื่อโดเมนและชี้ DNS เข้า Cloudflare Tunnel ครับ"})
            mem.add_message({"role": "user", "content": "อ๋อเข้าใจแล้วเรามีชื่ออย่างเดียวมันต้องทำ dns ด้วยใช่ไหม"})

            did = mem.maybe_auto_compact(force=True)
            self.assertTrue(did)
            llm_msgs, _ = mem.build_messages_for_llm()
            # Rolling summary MUST be inside system message, NOT a user message!
            self.assertEqual(llm_msgs[0]["role"], "system")
            self.assertIn("<PRIOR_CONVERSATION_SUMMARY>", llm_msgs[0]["content"])
            self.assertIn("Conversation Topic & Context:", llm_msgs[0]["content"])
            for m in llm_msgs[1:]:
                self.assertFalse(str(m.get("content") or "").lstrip().startswith("## Compressed Context Summary"))
            # Latest user question MUST remain intact as the final user turn
            self.assertEqual(llm_msgs[-1]["role"], "user")
            self.assertIn("dns", llm_msgs[-1]["content"].lower())


    def test_v102_ai_curated_memory_pyramid_and_l0_18_messages(self) -> None:
        """v102: L0 default raised to 18 messages + AI-driven semantic curation (close_episode, merge_to_l2, update_l3, mark_status)."""
        from src.config_loader import LimitsConfig
        from src.memory.memory_pyramid import L0_DEFAULT_KEEP, MemoryPyramidManager

        self.assertEqual(L0_DEFAULT_KEEP, 18)
        self.assertEqual(LimitsConfig().keep_recent_turns, 20)

        with tempfile.TemporaryDirectory() as tmp:
            pyr = MemoryPyramidManager(Path(tmp) / "prisma_sessions.db")
            sid = "sess_ai_curate"
            ep1 = pyr.ai_close_episode(sid, "prisma", "ตั้งค่า DNS และ Cloudflare Named Tunnel สำเร็จ", ["dns", "cloudflare"], status="active", start_msg_idx=1, end_msg_idx=8, anchor="ใช้ Cloudflare Named Tunnel เป็นหลัก")
            ep2 = pyr.ai_close_episode(sid, "prisma", "ปรับแต่งหน้าต่างตั้งค่ามือถือให้เต็มจอ", ["mobile", "settings"], status="done", start_msg_idx=9, end_msg_idx=16)
            ep3 = pyr.ai_close_episode(sid, "prisma", "ผูกโดเมน /prisma กับพอร์ต 8765 เรียบร้อย", ["dns", "8765"], status="done", start_msg_idx=17, end_msg_idx=22)

            # AI marks ep1 as done and selectively merges ONLY ep1 + ep3 (the two DNS/Tunnel episodes) into L2, leaving ep2 (mobile UI) untouched in L1!
            self.assertTrue(pyr.ai_mark_status(ep1["id"], "done"))
            ch = pyr.ai_merge_to_l2(sid, "prisma", [ep1["id"], ep3["id"]], "บทสรุประบบ Tunnel & DNS พอร์ต 8765", ["dns", "cloudflare", "8765"])
            self.assertEqual(ch["level"], 2)
            active_l1_ids = [n["id"] for n in pyr.list_active_nodes(sid, level=1)]
            self.assertEqual(active_l1_ids, [ep2["id"]])

            # AI updates L3 overview
            ov = pyr.ai_update_l3(sid, "prisma", "โปรเจกต์ Prisma ตั้งค่าระบบ Tunnel/DNS และปรับ UI มือถือเรียบร้อย", ["prisma", "dns"], archive_l2_ids=[ch["id"]])
            self.assertEqual(ov["level"], 3)
            self.assertEqual(len(pyr.list_active_nodes(sid, level=3)), 1)
            self.assertEqual(len(pyr.list_active_nodes(sid, level=2)), 0)
            self.assertGreaterEqual(len(pyr.list_anchors(sid)), 1)


    def test_v103_hysteresis_and_min_batch_prevents_turn_by_turn_compaction(self) -> None:
        """v103: Min-batch (>=6) skips tiny 1-msg compactions between 70%-89%, while emergency (>=90%) compacts a full chunk cleanly."""
        from src.config_loader import AppConfig

        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig()
            cfg.limits.keep_recent_turns = 18
            cfg.limits.compact_threshold_ratio = 0.70
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
                summarize_fn=lambda _p: '{"episodes":[{"summary":"สรุปก้อนใหญ่","status":"done","keywords":["batch"],"anchor":""}]}',
            )
            mem.active_session_meta = {"session_id": "sess_hyst_test"}
            # Add 19 messages (only 1 msg above keep_n=18)
            for i in range(19):
                role = "user" if i % 2 == 0 else "assistant"
                mem.add_message({"role": role, "content": f"msg {i}: " + ("abc " * 40)})

            # Set budget so current tokens sit right at ~78% (above 70% threshold, below 90% emergency)
            cur = mem.get_token_usage()["current_tokens"]
            cfg.limits.max_context_tokens = int(cur / 0.78)
            cfg.limits.max_request_tokens = int(cur / 0.78)
            # Should NOT compact just 1 message!
            did_small = mem.maybe_auto_compact(force=False)
            self.assertFalse(did_small)
            self.assertEqual(len(mem.l1_messages), 19)

            # Now simulate emergency (>=92% of budget) -> Hysteresis compacts a big chunk in 1 shot!
            cfg.limits.max_context_tokens = int(cur / 0.94)
            cfg.limits.max_request_tokens = int(cur / 0.94)
            did_emerg = mem.maybe_auto_compact(force=False)
            self.assertTrue(did_emerg)
            self.assertLess(len(mem.l1_messages), 19)
            self.assertGreaterEqual(len(mem.pyramid.list_active_nodes("sess_hyst_test", level=1)), 1)


    def test_v104_strict_recency_precedence_and_anchor_supersede(self) -> None:
        """v104: Strict Recency Precedence in prompt + same-title Anchor automatically supersedes old conflicting anchor."""
        from src.memory.memory_pyramid import MemoryPyramidManager

        with tempfile.TemporaryDirectory() as tmp:
            pyr = MemoryPyramidManager(Path(tmp) / "prisma_sessions.db")
            sid = "sess_recency_test"
            a1 = pyr.pin_anchor(sid, "prisma", "Tunnel Provider", "ใช้ ngrok พอร์ต 8000", ["ngrok", "8000"])
            a2 = pyr.pin_anchor(sid, "prisma", "Tunnel Provider", "เปลี่ยนมาใช้ Cloudflare Named Tunnel พอร์ต 8765", ["cloudflare", "8765"])
            active_ancs = pyr.list_anchors(sid)
            self.assertEqual(len(active_ancs), 1)
            self.assertEqual(active_ancs[0]["id"], a2["id"])
            self.assertIn("Cloudflare", active_ancs[0]["content"])

            pyr.ai_close_episode(sid, "prisma", "เดิมคุยเรื่อง ngrok", ["ngrok"], status="done", start_msg_idx=1, end_msg_idx=6)
            block = pyr.render_prompt_memory_block(sid, latest_user_query="cloudflare")
            self.assertIn("STRICT_RECENCY_PRECEDENCE", block)
            self.assertIn("unpin_memory_anchor", block)


    def test_v108_structured_work_ledger_verified_files_and_failed_attempts(self) -> None:
        """v108: Zero-LLM Structured Work Ledger tracks modified/verified files & failed attempts cleanly across long runs."""
        from src.memory.memory_pyramid import MemoryPyramidManager

        with tempfile.TemporaryDirectory() as tmp:
            pyr = MemoryPyramidManager(Path(tmp) / "prisma_sessions.db")
            sid = "sess_ledger_v108"
            pyr.record_work_file(sid, "src/web/server.py", status="modified", note="step 10")
            pyr.record_work_file(sid, "src/web/server.py", status="modified", note="step 11")
            pyr.record_failed_attempt(sid, "run_shell:pytest -k broken", "ImportError: missing module foo")
            verified_cnt = pyr.mark_recent_files_verified(sid, note="112 tests OK")
            self.assertEqual(verified_cnt, 1)

            q = pyr.query_work_ledger(sid)
            self.assertEqual(q["files"][0]["status"], "verified")
            self.assertEqual(q["files"][0]["count"], 2)
            self.assertEqual(len(q["failed"]), 1)

            block = pyr.render_work_ledger_block(sid)
            self.assertIn("<WORK_LEDGER>", block)
            self.assertIn("src/web/server.py [VERIFIED]", block)
            self.assertIn("ImportError: missing module foo", block)


    def test_v109_wal_concurrency_and_fail_open_guards_never_halt_delivery(self) -> None:
        """v109: SQLite WAL mode enabled + fail-open guards ensure memory/ledger errors NEVER halt agent execution or frontend delivery."""
        from src.config_loader import AppConfig
        from src.memory.memory_pyramid import MemoryPyramidManager

        with tempfile.TemporaryDirectory() as tmp:
            pyr = MemoryPyramidManager(Path(tmp) / "prisma_sessions.db")
            conn = pyr._connect()
            try:
                mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
            finally:
                conn.close()
            self.assertEqual(str(mode).lower(), "wal")

            # Simulate broken pyramid.render_prompt_memory_block -> build_messages_for_llm MUST still succeed (fail-open)!
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
            )
            mem.active_session_meta = {"session_id": "sess_failopen"}
            mem.add_message({"role": "user", "content": "ทดสอบไม่ค้าง"})
            mem.pyramid.render_prompt_memory_block = lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("simulated db error"))
            msgs, _ = mem.build_messages_for_llm()
            self.assertEqual(msgs[-1]["content"], "ทดสอบไม่ค้าง")


    def test_v118_gemini_leaked_text_tool_call_auto_recovery(self) -> None:
        """v118: Verify Gemini leaked `call:default_api:update_memory{...}` text is auto-parsed into a real ToolCall and executed seamlessly without dumping raw syntax to chat."""
        from src.agents.base_agent import BaseAgent, _extract_leaked_text_tool_calls
        from src.config_loader import AppConfig
        from src.llm_client import LLMResponse
        from src.tools.registry import ToolRegistry

        leaked_text = (
            "call:default_api:update_memory{append:true,"
            "content:- [2026-11-28] ปรับปรุงเส้นทางหน้าแรกของ Prisma (src/web/server.py) ให้คืนค่า 404,"
            "filename:session_summary.md}"
        )
        calls, cleaned, saw = _extract_leaked_text_tool_calls(leaked_text, {"update_memory"})
        self.assertTrue(saw)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].name, "update_memory")
        self.assertIs(calls[0].arguments.get("append"), True)
        self.assertEqual(calls[0].arguments.get("filename"), "session_summary.md")
        self.assertIn("404", str(calls[0].arguments.get("content")))
        self.assertEqual(cleaned, "")

        # End-to-end BaseAgent.run() recovery: Turn 1 leaks raw call:default_api -> executes tool -> Turn 2 replies cleanly!
        executed_args: list[dict] = []

        class _LeakingThenCleanLLM:
            def __init__(self) -> None:
                self.n = 0

            def chat(self, model, messages, tools=None):
                self.n += 1
                if self.n == 1:
                    return LLMResponse(content=leaked_text, tool_calls=[])
                return LLMResponse(content="บันทึกความจำและดำเนินการเสร็จเรียบร้อยครับบอส!", tool_calls=[])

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
                name="update_memory",
                description="Update memory file",
                parameters={"type": "object", "properties": {"filename": {"type": "string"}, "content": {"type": "string"}, "append": {"type": "boolean"}}},
                handler=lambda filename="", content="", append=True: (executed_args.append({"filename": filename, "content": content, "append": append}) or "OK"),
            )
            agent = BaseAgent(role="prisma", config=cfg, llm_client=_LeakingThenCleanLLM(), memory_manager=mem, tool_registry=reg)
            reply = agent.run("ทำเลยดิ")
            self.assertEqual(len(executed_args), 1)
            self.assertEqual(executed_args[0]["filename"], "session_summary.md")
            self.assertNotIn("call:default_api:", reply)
            self.assertIn("เสร็จเรียบร้อย", reply)


    def test_v123_skill_importer_and_smart_self_evolution(self) -> None:
        """v123: Verify (1) SkillManager.import_external_skill auto-adapts Claude Code tool names (Read/Edit/Bash) + copies scripts/, (2) /api/skills/import & manage_skill(action='import_skill') work, and (3) multi-step tool runs (>=3 traces) trigger post-answer self-evolution & skill creation even in default prompt mode and even if earlier steps hit an error."""
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import AppConfig
        from src.skills.skill_manager import SkillManager

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ext_dir = root / "claude_skill"
            (ext_dir / "scripts").mkdir(parents=True, exist_ok=True)
            (ext_dir / "scripts" / "helper.py").write_text("print('ok')\n", encoding="utf-8")
            (ext_dir / "SKILL.md").write_text(
                "---\nname: claude-auditor\ndescription: Audit code using Claude Code tools\n---\n\n"
                "1. Call `Read` to inspect files.\n2. Use `Edit` to patch bugs.\n3. Run `Bash` to test.\n",
                encoding="utf-8",
            )
            sm = SkillManager(root / "prisma_skills")
            res = sm.import_external_skill(str(ext_dir), adapt_tools=True)
            self.assertTrue(res["ok"])
            self.assertEqual(res["name"], "claude-auditor")
            self.assertIn("scripts", res["copied_extras"])
            self.assertIn("read_file_range", res["adapted_tools"])
            self.assertIn("patch_file", res["adapted_tools"])
            self.assertIn("run_shell", res["adapted_tools"])
            imported_md = (root / "prisma_skills" / "claude-auditor" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("`read_file_range`", imported_md)
            self.assertIn("`patch_file`", imported_md)
            self.assertIn("`run_shell`", imported_md)
            self.assertTrue((root / "prisma_skills" / "claude-auditor" / "scripts" / "helper.py").exists())

            # Test smart self-evolution in default prompt mode with 3 tool traces (including 1 recovered error)
            cfg = AppConfig()
            self.assertEqual(cfg.limits.self_evolution_mode, "prompt")
            ws = root / "ws"
            ws.mkdir(parents=True, exist_ok=True)
            reflect_called = []

            def _mock_reflect(prompt: str) -> str:
                reflect_called.append(prompt)
                return json.dumps({
                    "user_preference": "",
                    "memory_lesson": "ตรวจสอบพอร์ตก่อนสตาร์ทบริการเสมอ",
                    "profile_rule": "",
                    "knowledge_fact": None,
                    "new_skill": {
                        "name": "fb_webhook_check",
                        "description": "ตรวจสอบสถานะ Facebook Webhook และ Tunnel",
                        "instructions": "1. ตรวจพอร์ต 8000\n2. ทดสอบ GET /proxy/fb",
                    },
                }, ensure_ascii=False)

            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                skills_dir=root / "skills",
            )
            orch._summarize_fn = _mock_reflect
            # Wrap summarize_fn in a named function (not <lambda>) to verify real prompt-mode multi-step gate!
            traces = [
                {"name": "list_directory", "status": "error"},
                {"name": "read_file_range", "status": "ok"},
                {"name": "run_shell", "status": "ok"},
            ]
            evo_res = orch.run_post_answer_self_evolution("ช่วยตรวจบอทเฟสให้หน่อย", "ตรวจเสร็จและแก้ไขเรียบร้อยแล้วครับ", traces)
            self.assertTrue(reflect_called)
            self.assertTrue(any(u.startswith("skill:fb_webhook_check") for u in evo_res["updated"]))

        srv_src = _read_server_bundle()
        self.assertIn("/api/skills/import", srv_src)
        html_src = _read_web_bundle()
        self.assertIn("importExternalSkill", html_src)


    def test_v124_selective_self_evolution_and_self_correction(self) -> None:
        """v124: Verify (1) trivial read-only turns skip reflection to save tokens, (2) substantial runs trigger reflection & can update/delete stale auto-evolved skills and replace wrong profile rules, and (3) 60s cooldown prevents rapid spam."""
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import AppConfig

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            ws.mkdir(parents=True, exist_ok=True)
            prof_dir = root / "profiles"
            prof_dir.mkdir(parents=True, exist_ok=True)
            (prof_dir / "prisma.md").write_text("# Prisma\n\n## Auto-Improved Rules\n- ใช้พอร์ต 9999 เสมอ\n", encoding="utf-8")

            cfg = AppConfig()
            reflect_calls = []

            def _smart_reflect(prompt: str) -> str:
                reflect_calls.append(prompt)
                return json.dumps({
                    "user_preference": "",
                    "memory_lesson": "",
                    "profile_rule": {"action": "replace", "old_rule": "พอร์ต 9999", "rule": "ใช้พอร์ต 8000 สำหรับ Tunnel Hub เสมอ"},
                    "knowledge_fact": None,
                    "new_skill": {
                        "action": "update",
                        "name": "fb_webhook_check",
                        "description": "ตรวจสอบสถานะ Facebook Webhook (แก้ไขพอร์ตแล้ว)",
                        "instructions": "1. ตรวจพอร์ต 8000\n2. ทดสอบ GET /proxy/fb",
                    },
                }, ensure_ascii=False)

            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=root / "skills",
            )
            orch._summarize_fn = _smart_reflect

            # Pre-seed an older auto_evolved skill
            sm = orch.get_profile_skill_manager("prisma")
            (sm.skills_dir / "fb_webhook_check").mkdir(parents=True, exist_ok=True)
            (sm.skills_dir / "fb_webhook_check" / "SKILL.md").write_text(
                "---\nname: fb_webhook_check\ndescription: old\nenabled: true\ntags:\n- auto_evolved\n---\n\nold port 9999\n",
                encoding="utf-8",
            )

            # 1) Trivial 3 read-only calls -> MUST NOT call reflection (saves tokens!)
            ro_traces = [
                {"name": "list_directory", "status": "ok"},
                {"name": "read_file_range", "status": "ok"},
                {"name": "search_code", "status": "ok"},
            ]
            orch.run_post_answer_self_evolution("ดูไฟล์หน่อย", "ดูแล้วครับ", ro_traces, profile_id="prisma")
            self.assertEqual(len(reflect_calls), 0)

            # 2) Substantial work (patch_file + run_shell) -> calls reflection, updates skill & replaces wrong rule
            sub_traces = [
                {"name": "read_file_range", "status": "ok"},
                {"name": "patch_file", "status": "ok"},
                {"name": "run_shell", "status": "ok"},
            ]
            res = orch.run_post_answer_self_evolution("แก้พอร์ตเป็น 8000", "แก้แล้วครับ", sub_traces, profile_id="prisma")
            self.assertEqual(len(reflect_calls), 1)
            self.assertIn("skill_updated:fb_webhook_check", res["updated"])
            self.assertIn("ใช้พอร์ต 8000", (prof_dir / "prisma.md").read_text(encoding="utf-8"))
            self.assertNotIn("พอร์ต 9999", (prof_dir / "prisma.md").read_text(encoding="utf-8"))

            # 3) Immediate second call within 60s cooldown -> skipped!
            orch.run_post_answer_self_evolution("แก้อีกรอบ", "แก้แล้ว", sub_traces, profile_id="prisma")
            self.assertEqual(len(reflect_calls), 1)


    def test_v127_structured_compaction_and_zero_gemini_25(self) -> None:
        """v127: Verify (1) COMPACT_PROMPT_TEMPLATE & L1/L3 pyramid prompts enforce the 5-category Structured Compaction Schema (Requests, Completed, Exact Facts/Paths/Ports/URLs, Dead Ends, Next Steps/Constraints), and (2) zero 'gemini-2.5' references remain anywhere in src/ while gemini-3.5-flash-lite & gemini-3.1-flash-lite-preview are supported."""
        from src.memory.compressor import COMPACT_PROMPT_TEMPLATE
        from src.memory.memory_pyramid import L1_SUMMARY_PROMPT, L3_OVERVIEW_PROMPT
        from src.translators.model_catalog import MODEL_CATALOG

        self.assertIn("Exact Facts, Paths, Ports & URLs (Verbatim)", COMPACT_PROMPT_TEMPLATE)
        self.assertIn("Dead Ends & Failed Attempts", COMPACT_PROMPT_TEMPLATE)
        self.assertIn("ความจริงห้ามเพี้ยน: Path เต็ม/Port/URL/Model", L1_SUMMARY_PROMPT)
        self.assertIn("Path/Port/URL สำคัญที่ใช้งานจริง", L3_OVERVIEW_PROMPT)

        cat_names = {m["model"] for m in MODEL_CATALOG}
        self.assertIn("gemini-3.5-flash-lite", cat_names)
        self.assertIn("gemini-3.1-flash-lite-preview", cat_names)

        src_dir = Path(__file__).resolve().parent.parent / "src"
        for pyf in src_dir.rglob("*"):
            if pyf.is_file() and pyf.suffix in (".py", ".html", ".js"):
                content = pyf.read_text(encoding="utf-8", errors="replace").lower()
                self.assertNotIn("gemini-2.5", content, f"Found forbidden gemini-2.5 in {pyf}")


    def test_v129_raw_messages_shrink_guard_and_stable_session_order(self) -> None:
        import time
        """v129: Verify (1) SessionManager.save_session never lets a stale/desynced RAM buffer shrink raw_messages in SQLite (merging any new message cleanly), and (2) saving an unchanged session does not bump updated_at (preventing sidebar jumping)."""
        from src.memory.session_manager import SessionManager

        with tempfile.TemporaryDirectory() as tmp:
            sm = SessionManager(Path(tmp) / "workspace_memory")
            s = sm.create_session(title="Room A", profile_id="prisma", channel="web")
            sid = s["id"]
            full_msgs = [{"role": "user", "content": f"msg {i}"} for i in range(10)]
            sm.save_session(l1_messages=full_msgs, raw_messages=full_msgs, session_id=sid)
            loaded1 = sm.load_session(sid, activate=False)
            self.assertEqual(len(loaded1["raw_messages"]), 10)

            # Simulate stale RAM buffer with only 1 new message ("อ้าวหาย")
            sm.save_session(
                l1_messages=[{"role": "user", "content": "อ้าวหาย"}],
                raw_messages=[{"role": "user", "content": "อ้าวหาย"}],
                session_id=sid,
            )
            loaded2 = sm.load_session(sid, activate=False)
            self.assertEqual(len(loaded2["raw_messages"]), 11)
            self.assertEqual(loaded2["raw_messages"][0]["content"], "msg 0")
            self.assertEqual(loaded2["raw_messages"][-1]["content"], "อ้าวหาย")

            # Saving same unchanged session must NOT bump updated_at
            ts_after_growth = loaded2["updated_at"]
            time.sleep(0.02)
            sm.save_session(l1_messages=loaded2["l1_messages"], raw_messages=loaded2["raw_messages"], session_id=sid)
            loaded3 = sm.load_session(sid, activate=False)
            self.assertEqual(loaded3["updated_at"], ts_after_growth)


    def test_v130_self_evolution_uses_profile_llm_client(self) -> None:
        """v130: Verify run_post_answer_self_evolution uses get_profile_summarize_fn(target_pid) instead of stale global _summarize when running in production."""
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import AppConfig

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ws = root / "ws"
            ws.mkdir(parents=True, exist_ok=True)
            cfg = AppConfig()
            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                skills_dir=root / "skills",
            )
            called_profiles = []
            def _fake_prof_sum(prompt: str) -> str:
                called_profiles.append("prisma")
                return json.dumps({
                    "user_preference": "",
                    "memory_lesson": "ใช้โปรไฟล์โมเดลของ @prisma เสมอ",
                    "profile_rule": None,
                    "knowledge_fact": None,
                    "new_skill": None,
                }, ensure_ascii=False)
            orch.get_profile_summarize_fn = lambda pid=None: _fake_prof_sum
            traces = [
                {"name": "read_file_range", "status": "ok"},
                {"name": "patch_file", "status": "ok"},
                {"name": "run_shell", "status": "ok"},
            ]
            res = orch.run_post_answer_self_evolution("แก้ไฟล์ให้หน่อย", "แก้เรียบร้อยแล้ว", traces, profile_id="prisma")
            self.assertEqual(called_profiles, ["prisma"])
            self.assertTrue(any(u.startswith("memory:") for u in res["updated"]))


    def test_v131_inspector_memory_tab_and_drawer_raw_logs(self) -> None:
        """v131: Verify switchDrawer includes 'memory' (fixing blank white Inspector Memory tab) and #drawer-logs exposes raw execution/audit logs directly."""
        html = _read_web_bundle()
        self.assertIn("['memory', 'queue', 'ckpt', 'logs'].forEach", html)
        self.assertIn('id="drawerRawLogPre"', html)
        self.assertIn("async function loadDrawerRawLogs()", html)
        self.assertIn("function openFullSystemLogs()", html)


    def test_v142_openapi_spec_and_interactive_docs(self):
        """v142 (Core API Phase 2): Verify OpenAPI 3.1 spec, path param integrity, Flutter/Dart Docs Explorer, and public access."""
        import json
        import re
        import threading
        import urllib.request
        from src.web.server import create_server, SERVER_VERSION
        from src.web.openapi_spec import build_openapi_spec, render_docs_html

        spec_direct = build_openapi_spec(server_version=SERVER_VERSION, base_url="http://127.0.0.1:8765")
        self.assertEqual(spec_direct["openapi"], "3.1.0")
        self.assertEqual(spec_direct["info"]["version"], SERVER_VERSION)
        self.assertIn("BearerAuth", spec_direct["components"]["securitySchemes"])
        self.assertIn("ApiKeyHeader", spec_direct["components"]["securitySchemes"])
        self.assertIn("ChatRequest", spec_direct["components"]["schemas"])
        self.assertIn("VoiceSessionCredentials", spec_direct["components"]["schemas"])
        self.assertGreaterEqual(len(spec_direct["paths"]), 55)

        # Every {param} in every path must have a matching required path parameter for Dart/Flutter codegen validity
        for p_str, methods_map in spec_direct["paths"].items():
            placeholders = set(re.findall(r"\{([a-zA-Z0-9_]+)\}", p_str))
            for meth, op in methods_map.items():
                defined = {
                    pr["name"]
                    for pr in (op.get("parameters") or [])
                    if pr.get("in") == "path" and pr.get("required") is True
                }
                self.assertEqual(
                    placeholders,
                    defined,
                    f"Path parameter mismatch for {meth.upper()} {p_str}: expected {placeholders}, got {defined}",
                )

        # Live server verification (even with require_auth_all=True, /openapi.json and /docs stay public)
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            cfg_p = Path(tmp) / "config.yaml"
            cfg_p.write_text("default_provider: gemini_native\n", encoding="utf-8")
            server, ctx = create_server(ws, cfg_p, host="127.0.0.1", port=0, api_only=True)
            ctx.core_api.update_config({"require_auth_all": True})
            port = server.server_address[1]
            th = threading.Thread(target=server.serve_forever, daemon=True)
            th.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/openapi.json", timeout=5) as r:
                    self.assertEqual(r.status, 200)
                    body = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(body["openapi"], "3.1.0")
                    self.assertIn("/api/v1/chat", body["paths"])
                    self.assertIn("/api/v1/profiles/{profile_id}/voice-session", body["paths"])
                    self.assertIn("/api/v1/voice/jobs", body["paths"])

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/docs", timeout=5) as r2:
                    self.assertEqual(r2.status, 200)
                    html = r2.read().decode("utf-8")
                    self.assertIn("Prisma Core API Explorer", html)
                    self.assertIn("/api/v1/openapi.json", html)
                    self.assertIn("Copy Flutter/Dart", html)

                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=5) as r3:
                    hdata = json.loads(r3.read().decode("utf-8"))
                    self.assertEqual(hdata["openapi"], "/api/v1/openapi.json")
                    self.assertEqual(hdata["docs"], "/api/v1/docs")
            finally:
                server.shutdown()
                ctx.shutdown()
                server.server_close()


    def test_v145_mobile_topbar_and_composer_no_overlap(self):
        """v145: Verify mobile CSS prevents topbar session pill and composer bar buttons from overlapping on narrow screens."""
        css = _read_theme_css()
        html = _read_web_bundle()
        self.assertIn(".center-session-pill .ps-wrap", css)
        self.assertIn(".composer-bar > .row", css)
        self.assertIn("overflow-x: auto !important", css)
        self.assertIn("window.innerWidth <= 560", html)


    def test_v151_rich_self_evolution_tool_digest_and_skill_learning(self):
        """v151: Verify Self-Evolution feeds concrete tool_digest (commands/outputs) to reflection LLM and encourages skill creation on complex workflows."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = load_config(root)
            captured_prompts = []

            def _mock_reflect(prompt: str) -> str:
                captured_prompts.append(prompt)
                return json.dumps({
                    "user_preference": "Linux Desktop path has Thai characters",
                    "memory_lesson": "Build Flutter APK in /tmp/prisma_mobile_build to avoid Gradle VFS non-ASCII path crash",
                    "knowledge_fact": {"entity": "Flutter Android Build", "content": "Requires kotlin.incremental=false and ASCII path"},
                    "new_skill": {
                        "action": "create",
                        "name": "flutter_apk_release_fix",
                        "description": "Build Flutter release APK cleanly in /tmp",
                        "instructions": "1. Copy to /tmp\n2. Add kotlin.incremental=false\n3. flutter build apk --release",
                    },
                })

            (root / 'profiles').mkdir(exist_ok=True)
            orch = Orchestrator(cfg, root, root / 'profiles')
            orch._summarize_fn = _mock_reflect
            traces = [
                {"name": "run_shell", "status": "error", "arguments": {"command": "flutter build apk --release"}, "output": "Changes are not tracked, unable determine incremental changes."},
                {"name": "run_shell", "status": "ok", "arguments": {"command": "cp -r mobile_flutter /tmp/prisma_mobile_build"}, "output": "copied"},
                {"name": "run_shell", "status": "ok", "arguments": {"command": "flutter create --platforms=android ."}, "output": "All done!"},
                {"name": "run_shell", "status": "ok", "arguments": {"command": "flutter build apk --release"}, "output": "Built app-release.apk (21.4MB)"},
            ]
            res = orch.run_post_answer_self_evolution(
                "ช่วย build APK ให้หน่อย",
                "Build ผ่านเรียบร้อยที่ /tmp/prisma_mobile_build/build/app/outputs/flutter-apk/app-release.apk",
                traces,
                profile_id="prisma",
            )
            self.assertEqual(len(captured_prompts), 1)
            self.assertIn("Changes are not tracked", captured_prompts[0])
            self.assertIn("cp -r mobile_flutter /tmp/prisma_mobile_build", captured_prompts[0])
            self.assertIn("ควรสร้างหรืออัปเดต `new_skill`", captured_prompts[0])
            self.assertTrue(any(x.startswith("skill:flutter_apk_release_fix") for x in res["updated"]))
            self.assertTrue(any(x.startswith("kg:Flutter Android Build") for x in res["updated"]))


    def test_v157_token_threshold_driven_in_loop_compression(self):
        """v157: Verify in-loop Work Scratchpad Rollup strictly follows user's configured threshold_tokens (not every 8 turns) and updates compression_stats telemetry."""
        ba_src = _read_py_bundle("src/agents/base_agent.py")
        self.assertIn("_hit_threshold = _before_tk >= _thr_tk", ba_src)
        self.assertIn("work_loop_threshold", ba_src)
        self.assertNotIn("turn % 8 == 0", ba_src)


    def test_v184_seven_point_mobile_ui_and_custom_dialogs(self):
        """v184: Verify mobile notification bounds, top profile dropdown, collapsible sidebar search, 3-dot session menu, custom modal dialogs, and 1-row live bar."""
        html = _read_web_bundle()
        for marker in [
            "toggleTopProfilePop",
            'id="topProfilePop"',
            "toggleSessSearch",
            'id="btnSessSearchToggle"',
            "openSessKebabMenu",
            'id="sessItemMenuPop"',
            "prismaDialogConfirm",
            "prismaDialogPrompt",
            'id="prismaCustomDialogOverlay"',
            "live-exec-row",
        ]:
            self.assertIn(marker, html, f"Missing v184 UI marker: {marker}")
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")


    def test_v186_dialogs_kebab_polish_in_real_dom_and_compact_mobile_settings_header(self):
        """v186: Verify custom dialog, kebab menu, AI polish modal, and noti banner live in real HTML DOM (after last </script>) and mobile .sm-header is 1 compact row."""
        from src.web.template_engine import render_html_template
        html = render_html_template(Path("src/web/static/index.html"))
        css = _read_theme_css()
        last_script_end = html.rfind("</script>")
        self.assertGreater(last_script_end, 0)
        tail_dom = html[last_script_end:]
        for dom_id in ("prismaCustomDialogOverlay", "sessItemMenuPop", "prismaPolishModal", "prismaNotiBanner"):
            self.assertIn(f'id="{dom_id}"', tail_dom, f"{dom_id} must be in real HTML DOM after last </script>")
        bundle = _read_web_bundle()
        self.assertIn("if (!ov) return Promise.resolve(false);", bundle)
        self.assertIn("z-index: 10100 !important", bundle)
        self.assertIn("display: contents !important", css)

