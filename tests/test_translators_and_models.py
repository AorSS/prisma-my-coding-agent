from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestPhase4CLICommands(unittest.TestCase):
    """Phase 4 DoD: Rich diff panel, token bar, and all slash commands."""

    def test_slash_commands_and_ui_renderers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "demo.py").write_text("def hello():\n    return 'hi'\n", encoding="utf-8")
            cfg = load_config(PROJECT_ROOT / "config.yaml")
            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=PROJECT_ROOT / "profiles",
                skills_dir=PROJECT_ROOT / "skills",
                llm_client=FakeLLMClient([]),
            )
            buf = io.StringIO()
            console = Console(file=buf, force_terminal=False, width=100)

            self.assertTrue(handle_slash_command("/map", orch, console))
            self.assertTrue(handle_slash_command("/roadmap", orch, console))
            self.assertTrue(handle_slash_command("/todo", orch, console))
            self.assertTrue(handle_slash_command("/run", orch, console))
            self.assertTrue(handle_slash_command("/skills", orch, console))
            self.assertTrue(handle_slash_command("/skill use git_commit_convention", orch, console))
            self.assertTrue(handle_slash_command("/sessions", orch, console))
            self.assertTrue(handle_slash_command("/session new Sprint 1", orch, console))
            self.assertTrue(handle_slash_command("/compact", orch, console))
            render_diff_panel(console, "demo.py", "--- a/demo.py\n+++ b/demo.py\n-old\n+new\n")
            render_token_status_bar(console, orch.get_token_usage(), orch.get_active_session_id())
            self.assertFalse(handle_slash_command("/exit", orch, console))

            output = buf.getvalue()
            self.assertIn("Repository Mind-Map", output)
            self.assertIn("Transparent Skills", output)
            self.assertIn("Saved Sessions", output)
            self.assertIn("Diff: demo.py", output)
            self.assertIn("Tokens:", output)

    def test_shell_tool_whitelist_and_confirmation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shell = ShellTools(
                workspace_root=tmp,
                read_only_whitelist=["git status", "pytest"],
                confirm_fn=lambda cmd: False,
            )
            self.assertTrue(shell.is_whitelisted("pytest -q"))
            self.assertFalse(shell.is_whitelisted("pytest && rm -rf /"))
            self.assertTrue(shell.run_shell("rm -rf something").startswith("DENIED:"))


class TestV26Latest2026ModelsAndFormats(unittest.TestCase):
    def test_fourteen_translators_and_2026_model_detection(self) -> None:
        from src.translators import detect_protocol_from_model, list_translators

        protos = {t["protocol"] for t in list_translators()}
        self.assertGreaterEqual(len(protos), 14)
        self.assertEqual(detect_protocol_from_model("gemini-4-hydrogen"), "gemini")
        self.assertEqual(detect_protocol_from_model("gpt-6.2-astra"), "openai_responses")
        self.assertEqual(detect_protocol_from_model("claude-sonnet-5-5"), "anthropic")
        self.assertEqual(detect_protocol_from_model("grok-4.7"), "xai_grok")
        self.assertEqual(detect_protocol_from_model("kimi-k3"), "moonshot_kimi")
        self.assertEqual(detect_protocol_from_model("glm-5.3"), "zhipu_glm")
        self.assertEqual(detect_protocol_from_model("qwen3.5-397b-a17b"), "qwen")

    def test_anthropic_2026_10_21_and_gpt62_responses_breaking_changes(self) -> None:
        from src.config_loader import ProviderConfig, RoleModelConfig
        from src.translators import AnthropicTranslator, OpenAIResponsesTranslator, XAIGrokTranslator

        # Claude 5.5 must use anthropic-version: 2026-10-21 and OMIT temperature (avoids HTTP 400!)
        atr = AnthropicTranslator(ProviderConfig(name="a", type="anthropic", base_url="https://api.anthropic.com/v1", api_key="k"))
        _, hdrs, payload = atr.build_request(RoleModelConfig(provider="a", model="claude-sonnet-5-5"), [{"role": "user", "content": "hi"}], None, 0.2)
        self.assertEqual(hdrs["anthropic-version"], "2026-10-21")
        self.assertNotIn("temperature", payload)

        # GPT-6.2 Astra must OMIT temperature and preserve encrypted reasoning items
        otr = OpenAIResponsesTranslator(ProviderConfig(name="o", type="openai_responses", base_url="https://api.openai.com/v1", api_key="k"))
        parsed = otr.parse_response({
            "output": [
                {"type": "reasoning", "id": "rs_1", "encrypted_content": "ENC_XYZ"},
                {"type": "function_call", "call_id": "fc_1", "name": "search_code", "arguments": '{"query":"a"}'},
            ]
        })
        self.assertEqual(len(parsed.raw_openai_output_items), 2)
        _, _, o_payload = otr.build_request(
            RoleModelConfig(provider="o", model="gpt-6.2-astra"),
            [{"role": "user", "content": "hi"}, parsed.to_assistant_message(), {"role": "tool", "tool_call_id": "fc_1", "content": "ok"}],
            None,
            0.2,
        )
        self.assertNotIn("temperature", o_payload)
        self.assertTrue(any(it.get("type") == "reasoning" and it.get("encrypted_content") == "ENC_XYZ" for it in o_payload["input"]))

        # xAI Grok 4.7 targets /responses
        gtr = XAIGrokTranslator(ProviderConfig(name="x", type="xai_grok", base_url="https://api.x.ai/v1", api_key="k"))
        g_url, _, _ = gtr.build_request(RoleModelConfig(provider="x", model="grok-4.7"), [{"role": "user", "content": "hi"}], None, 0.1)
        self.assertTrue(g_url.endswith("/responses"))


class TestV27AllTierModelCatalog(unittest.TestCase):
    def test_catalog_covers_legacy_midtier_and_2026_models_and_api(self) -> None:
        import threading
        import httpx
        from src.translators.model_catalog import MODEL_CATALOG
        from src.web.server import create_server

        names = {m["model"] for m in MODEL_CATALOG}
        # Must cover ALL tiers: legacy, mid-tier, previous-gen, 2026 frontier, local
        for expected in ("gpt-4o", "gpt-4.1-mini", "o3", "gpt-5", "gpt-6.2-astra", "claude-3-5-sonnet-20241022", "claude-sonnet-4-5", "claude-sonnet-5-5", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-4-hydrogen", "deepseek-chat", "deepseek-v4", "grok-3", "grok-4.7", "qwen2.5-coder:7b", "qwen3:8b"):
            self.assertIn(expected, names)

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
                    r = client.get(f"http://127.0.0.1:{port}/api/models/catalog").json()
                    self.assertGreaterEqual(len(r["models"]), 50)
            finally:
                server.shutdown()
                server.server_close()


class TestV28HotReloadSecurityAndApproval(unittest.TestCase):
    """Verify v28 fixes: config max_request_tokens sync, HotReloadWatcher, file discovery, and 3-way Allow/Deny approval."""

    def test_config_loader_parses_max_request_tokens_and_security(self) -> None:
        from src.config_loader import load_config
        with tempfile.TemporaryDirectory() as td:
            cfg_file = Path(td) / "config.yaml"
            cfg_file.write_text(
                "limits:\n"
                "  max_context_tokens: 64000\n"
                "  max_request_tokens: 48000\n"
                "  compact_threshold_ratio: 0.85\n"
                "  auto_self_improve: false\n"
                "security:\n"
                "  allow_external_read: true\n"
                "  allow_external_write: false\n"
                "  auto_approve_shell: true\n",
                encoding="utf-8",
            )
            cfg = load_config(cfg_file)
            self.assertEqual(cfg.limits.max_request_tokens, 48000)
            self.assertEqual(cfg.limits.max_context_tokens, 64000)
            self.assertAlmostEqual(cfg.limits.compact_threshold_ratio, 0.85)
            self.assertFalse(cfg.limits.auto_self_improve)
            self.assertTrue(cfg.security.allow_external_read)
            self.assertFalse(cfg.security.allow_external_write)
            self.assertTrue(cfg.security.auto_approve_shell)
            self.assertIn("ls", cfg.shell.read_only_whitelist)
            self.assertIn("find", cfg.shell.read_only_whitelist)

    def test_fs_discovery_and_external_path_gating(self) -> None:
        from src.tools.fs_tools import FileSystemTools
        with tempfile.TemporaryDirectory() as ws, tempfile.TemporaryDirectory() as ext:
            (Path(ws) / "sub").mkdir()
            (Path(ws) / "sub" / "hello_world.py").write_text("print('hi')\n", encoding="utf-8")
            ext_file = Path(ext) / "outside.txt"
            ext_file.write_text("external content\n", encoding="utf-8")

            approvals: list[tuple[str, str]] = []
            def fake_confirm(kind: str, target: str) -> bool:
                approvals.append((kind, target))
                return False

            fs = FileSystemTools(ws, allow_external_read=True, allow_external_write=False, confirm_external_fn=fake_confirm)
            listing = fs.list_directory(".", recursive=True)
            self.assertIn("hello_world.py", listing)
            found = fs.find_files("hello")
            self.assertIn("sub/hello_world.py", found)
            # External read allowed without refusal
            ext_read = fs.read_file_range(str(ext_file), 1, 10)
            self.assertIn("external content", ext_read)
            # External write triggers interactive approval gate
            ext_write = fs.create_file(str(Path(ext) / "new_ext.txt"), "nope")
            self.assertIn("Access denied", ext_write)
            self.assertEqual(len(approvals), 1)
            self.assertEqual(approvals[0][0], "external_write")

    def test_hot_reload_watcher_and_in_place_reload(self) -> None:
        import time
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        from src.hot_reload import HotReloadWatcher

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg_file = root / "config.yaml"
            cfg_file.write_text("limits:\n  max_request_tokens: 20000\n  compact_threshold_ratio: 0.70\n", encoding="utf-8")
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "orchestrator.md").write_text("# Orchestrator\n", encoding="utf-8")

            orch = Orchestrator(
                config=load_config(cfg_file),
                workspace_root=root,
                profiles_dir=profiles_dir,
                config_path=cfg_file,
                llm_client=FakeLLMClient([]),
            )
            self.assertEqual(orch.config.limits.max_request_tokens, 20000)

            reloaded = []
            watcher = HotReloadWatcher(
                config_path=cfg_file,
                on_config_change=lambda: reloaded.append(orch.reload_config_in_place(cfg_file).limits.max_request_tokens),
            )
            time.sleep(0.05)
            cfg_file.write_text("limits:\n  max_request_tokens: 55000\n  compact_threshold_ratio: 0.80\n", encoding="utf-8")
            changed = watcher.check_once()
            self.assertIn("config", changed)
            self.assertEqual(reloaded, [55000])
            self.assertEqual(orch.config.limits.max_request_tokens, 55000)
            self.assertAlmostEqual(orch.config.limits.compact_threshold_ratio, 0.80)

    def test_execution_controller_three_way_approval(self) -> None:
        import threading
        from src.agents.execution_controller import ExecutionController

        ctrl = ExecutionController(session_id="s_test")
        res_box = {}
        def worker():
            res_box["r1"] = ctrl.request_approval("shell", "echo hello", timeout=5.0)
            res_box["r2"] = ctrl.request_approval("shell", "echo second", timeout=5.0)

        t = threading.Thread(target=worker)
        t.start()
        import time
        for _ in range(50):
            if ctrl.pending_approval is not None:
                break
            time.sleep(0.02)
        self.assertIsNotNone(ctrl.pending_approval)
        self.assertEqual(ctrl.pending_approval["kind"], "shell")
        ctrl.resolve_approval(approved=True, allow_always=True)
        t.join(timeout=5.0)
        self.assertTrue(res_box.get("r1"))
        self.assertTrue(res_box.get("r2"))
        self.assertTrue(ctrl.auto_approve_shell)


class TestV43UniversalTranslatorHardening(unittest.TestCase):
    """Verify v43 universal hardening across all 14 translators (empty schemas, reasoning no-temp, empty tool outputs)."""

    def test_all_translators_handle_empty_schema_and_reasoning_no_temp(self) -> None:
        from src.config_loader import ProviderConfig, RoleModelConfig
        from src.translators import TRANSLATOR_REGISTRY
        from src.translators.base import normalize_canonical_messages

        # 1. Empty tool output & empty assistant messages normalized cleanly
        norm = normalize_canonical_messages([
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": ""},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "ping", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "c1", "name": "ping", "content": ""},
        ])
        self.assertEqual(len(norm), 3)
        self.assertEqual(norm[-1]["content"], "(empty output)")

        # 2. OpenAI-compat strips temperature on reasoning models (o3, gpt-5, deepseek-r1) & sets content: None with tool_calls
        oai = TRANSLATOR_REGISTRY["openai_compatible"](ProviderConfig(name="p", type="openai_compatible", base_url="http://127.0.0.1:8080/v1", api_key="k"))
        _, _, p_o3 = oai.build_request(
            RoleModelConfig(provider="p", model="o3-mini"),
            norm,
            [{"type": "function", "function": {"name": "status", "description": "s", "parameters": {"type": "object", "properties": {}}}}],
            0.2,
        )
        self.assertNotIn("temperature", p_o3)
        self.assertIsNone(p_o3["messages"][1]["content"])
        self.assertTrue(bool(p_o3["tools"][0]["function"]["parameters"]["properties"]))

        # 3. Every single one of the 14 translators builds cleanly with empty-param tools
        empty_tool = [{"type": "function", "function": {"name": "status", "description": "s", "parameters": {"type": "object", "properties": {}}}}]
        for proto, cls in TRANSLATOR_REGISTRY.items():
            tr = cls(ProviderConfig(name=proto, type=proto, base_url="http://127.0.0.1:8080/v1", api_key="k"))
            url, headers, payload = tr.build_request(RoleModelConfig(provider=proto, model="test-model"), norm, empty_tool, 0.1)
            self.assertTrue(url.startswith("http"))
            self.assertIsInstance(payload, dict)
            tr.close()

