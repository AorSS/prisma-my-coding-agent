from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestV21AuditHardening(unittest.TestCase):
    def test_web_search_config_parsed_into_app_config(self) -> None:
        cfg = load_config(PROJECT_ROOT / "config.yaml")
        self.assertTrue(hasattr(cfg, "web_search"))
        self.assertEqual(cfg.web_search.provider, "duckduckgo")
        self.assertEqual(cfg.web_search.timeout_seconds, 20)

    def test_orphan_tool_message_guard_prevents_http_400_after_compaction(self) -> None:
        from src.translators import normalize_canonical_messages

        # Simulates L1 slice starting with a dangling tool response after aggressive compaction
        broken_history = [
            {"role": "system", "content": "sys"},
            {"role": "tool", "tool_call_id": "orphan_1", "name": "search_code", "content": "old result"},
            {"role": "user", "content": "next question"},
        ]
        cleaned = normalize_canonical_messages(broken_history)
        self.assertEqual(cleaned[1]["role"], "user")
        self.assertIn("Previous Tool Output", cleaned[1]["content"])

    def test_ollama_multi_turn_tool_calls_and_gemini_call_id_name_resolution(self) -> None:
        from src.config_loader import ProviderConfig, RoleModelConfig
        from src.translators import GeminiNativeTranslator, OllamaTranslator

        msgs = [
            {"role": "user", "content": "find auth"},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"id": "call_99", "type": "function", "function": {"name": "search_code", "arguments": '{"query": "auth"}'}}],
            },
            # Tool message with NO 'name' field (common in OpenAI history)
            {"role": "tool", "tool_call_id": "call_99", "content": "auth.py:10"},
        ]
        # Gemini must resolve functionResponse.name == 'search_code' via call_id map!
        gtr = GeminiNativeTranslator(ProviderConfig(name="g", type="gemini", base_url="http://127.0.0.1/v1beta", api_key="k"))
        _, _, g_payload = gtr.build_request(RoleModelConfig(provider="g", model="gemini-3.5-flash-lite"), msgs, None, 0.1)
        fr_name = g_payload["contents"][-1]["parts"][0]["functionResponse"]["name"]
        self.assertEqual(fr_name, "search_code")

        # Ollama must preserve assistant tool_calls with parsed dict arguments!
        otr = OllamaTranslator(ProviderConfig(name="o", type="ollama", base_url="http://127.0.0.1:11434"))
        _, _, o_payload = otr.build_request(RoleModelConfig(provider="o", model="qwen2.5-coder:7b"), msgs, None, 0.1)
        self.assertEqual(o_payload["messages"][1]["tool_calls"][0]["function"]["name"], "search_code")
        self.assertEqual(o_payload["messages"][1]["tool_calls"][0]["function"]["arguments"], {"query": "auth"})


class TestV23CleanHistoryPruningAndSystemLogs(unittest.TestCase):
    def test_completed_turn_prunes_intermediate_tool_noise_but_preserves_code_reply(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "demo.py").write_text("x = 1\n", encoding="utf-8")
            cfg = load_config(PROJECT_ROOT / "config.yaml")

            class ToolThenCodeLLM:
                def __init__(self) -> None:
                    self.calls = 0
                    self.seen_on_turn2 = []

                def chat(self, model, messages, tools=None, temperature=0.1):
                    self.calls += 1
                    if self.calls == 1:
                        return LLMResponse(tool_calls=[ToolCall(id="t1", name="read_file_range", arguments={"path": "demo.py", "start_line": 1, "end_line": 1})])
                    if self.calls == 2:
                        return LLMResponse(content="นี่คือโค้ดที่ให้ Copy:\n```python\nx = 42\n```")
                    # Turn 2 (follow-up question): must NOT receive old role='tool' noise, MUST still receive the code reply!
                    self.seen_on_turn2 = list(messages)
                    return LLMResponse(content="จำได้ครับ ผมส่งโค้ด x = 42 ไปให้แล้ว")

                def summarize(self, model, prompt):
                    return "summary"

            fake = ToolThenCodeLLM()
            orch = Orchestrator(cfg, ws, PROJECT_ROOT / "profiles", llm_client=fake)
            r1 = orch.handle_user_message("อ่าน demo.py แล้วส่งโค้ดใหม่ให้หน่อย")
            self.assertIn("x = 42", r1)
            # Intermediate role='tool' messages must be pruned from L1 after turn finishes!
            self.assertFalse(any(m.get("role") == "tool" for m in orch.memory.l1_messages))
            # Tool trace card metadata still preserved for UI!
            self.assertEqual(len(orch.memory.l1_messages[-1].get("_tool_traces", [])), 1)

            # Follow-up turn receives clean user + assistant(code) history with ZERO old tool noise!
            r2 = orch.handle_user_message("เมื่อกี้ส่งโค้ดอะไรมาให้")
            self.assertIn("42", r2)
            self.assertFalse(any(m.get("role") == "tool" for m in fake.seen_on_turn2))
            self.assertTrue(any("x = 42" in str(m.get("content", "")) for m in fake.seen_on_turn2))

    def test_web_logs_full_endpoint(self) -> None:
        import threading
        import httpx
        from src.web.server import create_server

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            cfg_copy = ws / "config.yaml"
            cfg_copy.write_text((PROJECT_ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            server, _ = create_server(ws, cfg_copy, host="127.0.0.1", port=0, llm_client=_V17SimpleFakeLLM([LLMResponse(content="ok")]))
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                with httpx.Client(timeout=10.0) as client:
                    data = client.get(f"http://127.0.0.1:{port}/api/logs/full").json()
                    self.assertIn("audit", data)
                    self.assertIn("execution", data)
                    self.assertIn("verification", data)
            finally:
                server.shutdown()
                server.server_close()


class TestV25AuditHardeningAndExecutionLog(unittest.TestCase):
    def test_shell_tool_persists_output_into_layer6_execution_log(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            orch = Orchestrator(cfg, ws, PROJECT_ROOT / "profiles", confirm_shell_fn=lambda c: True)
            out = orch.shell_tools.run_shell("python3 -c \"print('hello_layer6')\"")
            self.assertIn("hello_layer6", out)
            exec_log = orch.structured_logs.read_recent_execution()
            self.assertIn("hello_layer6", exec_log)


class TestV49FullCodebaseAuditRegressions(unittest.TestCase):
    def test_startup_profile_sync_manage_skill_isolation_and_rename_cron_sync(self) -> None:
        import shutil
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg_copy = ws / "config.yaml"
            shutil.copy(PROJECT_ROOT / "config.yaml", cfg_copy)
            prof_dir = ws / "profiles"
            prof_dir.mkdir()
            (prof_dir / "orchestrator.md").write_text("# Core\n", encoding="utf-8")

            class _DummyLLM:
                def chat(self, model, messages, tools=None, temperature=0.1):
                    return LLMResponse(content="ok")
                def summarize(self, model, prompt):
                    return "sum"

            orch1 = Orchestrator(
                config=load_config(cfg_copy),
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=ws / "skills",
                config_path=cfg_copy,
                llm_client=_DummyLLM(),
            )
            orch1.create_profile("trader", "# Trader Bot\n")
            orch1.switch_profile("trader")
            orch1.save_profile_config_override("trader", {"limits": {"max_request_tokens": 9500}})
            # manage_skill on active custom profile MUST write to agents/trader/skills/ (NOT core skills/)
            res_sk = orch1.self_manage_tools.manage_skill("create", name="chart_check", description="Check chart", instructions="Step 1")
            self.assertIn("OK:", res_sk)
            self.assertTrue((orch1.memory_dir / "agents" / "trader" / "skills" / "chart_check" / "SKILL.md").exists())
            self.assertFalse((ws / "skills" / "chart_check" / "SKILL.md").exists())

            # Create cron job on trader, then rename trader -> quant_bot -> cron profile_id must update!
            orch1.cron_manager.create_job("trader", "Market Open", "Check market", "daily", "09:30")
            orch1.rename_profile("trader", "quant_bot")
            q_jobs = orch1.cron_manager.list_jobs("quant_bot")
            self.assertEqual(len(q_jobs), 1)
            self.assertEqual(q_jobs[0]["profile_id"], "quant_bot")
            orch1.save_session()

            # Simulate server restart -> Orchestrator.__init__ MUST auto-sync quant_bot's isolated config & skills!
            orch2 = Orchestrator(
                config=load_config(cfg_copy),
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=ws / "skills",
                config_path=cfg_copy,
                llm_client=_DummyLLM(),
            )
            self.assertEqual(orch2.active_profile, "quant_bot")
            self.assertEqual(orch2.config.limits.max_request_tokens, 9500)
            self.assertIn("chart_check", [s.name for s in orch2.memory.skill_manager.discover(role="quant_bot")])


class TestSecurityAndHardening(unittest.TestCase):
    def test_v78_persistent_image_preview_during_streaming_and_sync_save(self):
        """Verify Prisma v78 renders user image thumbnails immediately upon sending and persists attachments synchronously before async execution."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        srv_txt = _read_server_bundle()
        self.assertIn("img_payloads_sync", srv_txt)
        self.assertIn("clean_atts_sync", srv_txt)
        html = _read_web_bundle()
        self.assertIn("optThumbsHtml", html)
        self.assertIn('data-optimistic-user="1"', html)


    def test_v107_work_scratchpad_rollup_keeps_long_runs_flat_and_preserves_logs(self) -> None:
        """v107: Long background tool loop physically collapses old tool_call/tool pairs into <WORK_SCRATCHPAD> while preserving 100% of tool traces."""
        from src.agents.base_agent import BaseAgent
        from src.config_loader import AppConfig
        from src.tools.registry import ToolRegistry

        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
                summarize_fn=lambda _p: "ไฟล์ที่ตรวจแล้ว: a.py, b.py | ผลเทสต์: ผ่าน | ขั้นถัดไป: สรุปงาน",
            )
            reg = ToolRegistry()
            agent = BaseAgent(
                role="prisma",
                config=cfg,
                llm_client=_V17SimpleFakeLLM([]),
                memory_manager=mem,
                tool_registry=reg,
            )
            mem.add_message({"role": "user", "content": "รันงานหลังบ้าน 15 สเต็ป"})
            # Simulate 10 completed tool call/result pairs in current run
            for i in range(10):
                cid = f"call_{i}"
                mem.add_message({"role": "assistant", "content": "", "tool_calls": [{"id": cid, "type": "function", "function": {"name": f"step_tool_{i}", "arguments": "{}"}}]})
                mem.add_message({"role": "tool", "tool_call_id": cid, "name": f"step_tool_{i}", "content": f"output of step {i} " * 20})
                agent.last_tool_traces.append({"name": f"step_tool_{i}", "status": "ok", "output": f"full raw output {i}"})

            before_len = len(mem.l1_messages)
            card, did = agent._rollup_work_scratchpad("", keep_recent_tool_msgs=8)
            self.assertTrue(did)
            self.assertIn("a.py", card)
            # Old tool pairs physically removed from l1_messages (stays compact!)
            self.assertLess(len(mem.l1_messages), before_len)
            # 100% of raw tool traces still preserved intact!
            self.assertEqual(len(agent.last_tool_traces), 10)
            self.assertEqual(mem.l1_messages[0]["role"], "user")


    def test_v117_deferred_finish_prevents_missing_reply_race_condition(self) -> None:
        """v117: Verify BaseAgent.run(defer_finish=True) defers ctrl.finish_run until after execute_chat persists reply to SQLite, and index.html guards refreshState with monotonic _refreshSeq."""
        from src.agents.base_agent import BaseAgent
        from src.agents.execution_controller import ExecutionController
        from src.config_loader import AppConfig
        from src.llm_client import LLMResponse
        from src.tools.registry import ToolRegistry

        class _QuickLLM:
            def chat(self, model, messages, tools=None):
                return LLMResponse(content="คำตอบเสร็จแล้วครับ", tool_calls=[])

        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig()
            mem = MemoryManager(
                role="prisma",
                config=cfg,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                workspace_memory_dir=Path(tmp) / "workspace_memory",
            )
            ctrl = ExecutionController()
            agent = BaseAgent(role="prisma", config=cfg, llm_client=_QuickLLM(), memory_manager=mem, tool_registry=ToolRegistry())
            out = agent.run("ทดสอบ", controller=ctrl, defer_finish=True)
            self.assertIn("คำตอบเสร็จแล้ว", out)
            # Controller MUST still be running (not idle yet) so caller can save_session BEFORE finishing!
            self.assertNotEqual(ctrl.state, "idle")
            ctrl.finish_run("idle", "เสร็จสิ้น")
            self.assertEqual(ctrl.state, "idle")

            srv_src = _read_server_bundle()
            self.assertIn("defer_finish=True", srv_src)
            html = _read_web_bundle()
            self.assertIn("if (mySeq < _appliedRefreshSeq) return;", html)


    def test_v197_standard_repo_structure_ci_and_security_headers(self):
        """v197: Verify standard repo metadata (.gitignore, pyproject.toml, config.example.yaml, CHANGELOG.md, CONTRIBUTING.md, Dockerfile, CI workflow) and security header middleware."""
        from src.web.middleware import SECURITY_HEADERS, apply_standard_security_headers
        for rel in (".gitignore", "pyproject.toml", "config.example.yaml", "CHANGELOG.md", "docs/CONTRIBUTING.md", "deploy/Dockerfile", ".dockerignore", ".github/workflows/ci.yml"):
            self.assertTrue(Path(rel).is_file(), f"Missing standard file: {rel}")
        gi = Path(".gitignore").read_text(encoding="utf-8")
        self.assertIn("config.yaml", gi)
        self.assertIn("workspace_memory/", gi)
        hdrs = {}
        apply_standard_security_headers(lambda k, v: hdrs.__setitem__(k, v))
        self.assertEqual(hdrs, SECURITY_HEADERS)


    def test_v196_cloud_auto_updater_gdrive_and_github_ready(self):
        """v196: Verify CloudAutoUpdater parses Google Drive embedded folder HTML, compares versions, normalizes GitHub repos, and exposes /api/system/auto-update endpoints + UI card."""
        from src.cloud_updater import CloudAutoUpdater, parse_version_num, extract_gdrive_folder_id, normalize_github_repo
        self.assertEqual(parse_version_num("prisma-v196-cloud-auto-updater.zip"), 196)
        self.assertEqual(extract_gdrive_folder_id("https://drive.google.com/drive/folders/1so45BF_3DovBf_hiXDW6E2IHZePbotlQ?usp=sharing"), "1so45BF_3DovBf_hiXDW6E2IHZePbotlQ")
        self.assertEqual(normalize_github_repo("https://github.com/myuser/my-coding-agent.git"), "myuser/my-coding-agent")

        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "src").mkdir()
            cu = CloudAutoUpdater(project_root=td, current_version_fn=lambda: "v195")
            sample_html = '<div class="flip-entry" id="entry-1ABCdefGHIjkLMN"><div class="flip-entry-title">prisma-v196-test.zip</div></div><div class="flip-entry" id="entry-2OLDdefGHIjkLMN"><div class="flip-entry-title">prisma-v190-old.zip</div></div>'
            parsed = cu._parse_gdrive_embedded_html(sample_html)
            self.assertEqual(len(parsed), 2)
            self.assertEqual(parsed[0]["id"], "1ABCdefGHIjkLMN")
            cu.update_config({"source": "github", "github_repo": "myuser/my-coding-agent", "auto_apply": False})
            st = cu.get_status()
            self.assertEqual(st["config"]["source"], "github")
            self.assertEqual(st["config"]["github_repo"], "myuser/my-coding-agent")

        srv = _read_server_bundle()
        html = _read_web_bundle()
        self.assertIn("/api/system/auto-update", srv)
        self.assertIn('id="cloudAutoUpdateCard"', html)
        self.assertIn("applyCloudAutoUpdate", html)

