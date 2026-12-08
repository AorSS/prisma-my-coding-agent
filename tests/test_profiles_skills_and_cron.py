from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestV47PerProfileAICronJobsAndDocs(unittest.TestCase):
    def test_cron_expression_matcher_and_per_profile_ai_brain_execution(self) -> None:
        from datetime import datetime
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        from src.scheduler.cron_manager import cron_matches

        # 1. Standard 5-field cron matcher
        dt_mon_800 = datetime(2026, 11, 23, 8, 0)  # Monday 08:00
        dt_sun_800 = datetime(2026, 11, 22, 8, 0)  # Sunday 08:00
        self.assertTrue(cron_matches("0 8 * * 1-5", dt_mon_800))
        self.assertFalse(cron_matches("0 8 * * 1-5", dt_sun_800))
        self.assertTrue(cron_matches("*/15 * * * *", datetime(2026, 11, 23, 8, 30)))
        self.assertFalse(cron_matches("*/15 * * * *", datetime(2026, 11, 23, 8, 31)))

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            prof_dir = ws / "profiles"
            prof_dir.mkdir()
            (prof_dir / "orchestrator.md").write_text("# Main Agent\n", encoding="utf-8")
            cfg = load_config(PROJECT_ROOT / "config.yaml")

            seen_sys_prompts: list[str] = []

            class _CronBrainLLM:
                def chat(self, model, messages, tools=None, temperature=0.1):
                    seen_sys_prompts.append(messages[0]["content"] if messages else "")
                    return LLMResponse(content="รายงานอัตโนมัติจากสมอง AI เสร็จเรียบร้อยครับ")
                def summarize(self, model, prompt):
                    return "sum"

            orch = Orchestrator(
                config=cfg,
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=PROJECT_ROOT / "skills",
                llm_client=_CronBrainLLM(),
            )
            orch.create_profile("news_bot", "# News Analyst\nสรุปข่าวเทคโนโลยีรายวัน")

            # Create strictly isolated cron job for news_bot via manage_cron AI tool
            create_msg = orch.cron_manager.manage_cron_tool(
                action="create",
                profile_id="news_bot",
                name="Morning AI Digest",
                prompt="สรุปข่าว AI เช้านี้ 3 ข้อ",
                schedule_type="daily",
                schedule_value="08:00",
                weekdays="mon,tue,wed,thu,fri",
            )
            self.assertIn("OK:", create_msg)
            # Isolated per-profile storage!
            self.assertEqual(len(orch.cron_manager.list_jobs("news_bot")), 1)
            self.assertEqual(len(orch.cron_manager.list_jobs("orchestrator")), 0)

            job = orch.cron_manager.list_jobs("news_bot")[0]
            self.assertTrue(orch.cron_manager.is_due(job, now=dt_mon_800))
            self.assertFalse(orch.cron_manager.is_due(job, now=dt_sun_800))

            # Execute the AI brain immediately for news_bot
            run_res = orch.cron_manager.run_job_now("news_bot", job["id"])
            self.assertTrue(run_res["ok"])
            self.assertIn("รายงานอัตโนมัติจากสมอง AI", run_res["reply"])
            self.assertTrue(any("News Analyst" in s for s in seen_sys_prompts))
            self.assertEqual(len(orch.cron_manager.read_recent_runs("news_bot")), 1)
            self.assertTrue((orch.memory_dir / "agents" / "news_bot" / "cron_runs.jsonl").exists())

            # Verify all v47 documentation files exist and are updated
            for doc_name in ("README.md", "docs/MASTER_BLUEPRINT.md", "docs/USER_MANUAL.md", "docs/TOOLS_REFERENCE.md"):
                doc_p = PROJECT_ROOT / doc_name
                self.assertTrue(doc_p.exists(), f"Missing {doc_name}")
                self.assertIn("v1.0.0-alpha", doc_p.read_text(encoding="utf-8"))


class TestV51CoreBasedEqualProfilesSavedModelsAndSelectiveClone(unittest.TestCase):
    def test_equal_profiles_saved_models_base_private_skills_and_selective_clone(self) -> None:
        import shutil
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg_copy = ws / "config.yaml"
            shutil.copy(PROJECT_ROOT / "config.yaml", cfg_copy)
            prof_dir = ws / "profiles"
            prof_dir.mkdir()
            (prof_dir / "orchestrator.md").write_text("# Main\n", encoding="utf-8")
            base_sk = ws / "skills"
            (base_sk / "base_helper").mkdir(parents=True)
            (base_sk / "base_helper" / "SKILL.md").write_text(
                "---\nname: base_helper\ndescription: Core base skill\nenabled: true\n---\n\n# Base\n",
                encoding="utf-8",
            )

            class _DummyLLM:
                def chat(self, model, messages, tools=None, temperature=0.1):
                    return LLMResponse(content="ok")
                def summarize(self, model, prompt):
                    return "sum"

            orch = Orchestrator(
                config=load_config(cfg_copy),
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=base_sk,
                config_path=cfg_copy,
                llm_client=_DummyLLM(),
            )
            # 1. Core LOCAL HOST ACCESS notice present in system prompt
            self.assertIn("LOCAL HOST ACCESS", orch.memory.load_system_prompt())

            # 2. Cannot delete the last remaining profile
            self.assertIn("ERROR:", orch.delete_profile("orchestrator"))

            # 3. Create 2 profiles & save 2 distinct per-model configs on profile A
            orch.create_profile("pro_a", "# Pro A\n")
            orch.create_profile("pro_b", "# Pro B\n")
            orch.record_user_preference("SECRET_PRO_A_ONLY", profile_id="pro_a")

            orch.save_profile_model_preset("pro_a", {
                "provider": "local_proxy", "model": "gemini-3.5-flash-lite",
                "base_url": "http://127.0.0.1:8080/v1", "max_request_tokens": 15000,
            }, activate=True)
            orch.save_profile_model_preset("pro_a", {
                "provider": "ollama", "model": "qwen2.5-coder:7b",
                "base_url": "http://127.0.0.1:11434", "max_request_tokens": 10000,
            }, activate=False)

            saved_a = orch.list_profile_saved_models("pro_a")
            self.assertEqual(len(saved_a), 2)
            # Switch active model on pro_a -> token limit & model switch immediately!
            orch.activate_profile_model_preset("pro_a", "ollama:qwen2.5-coder:7b")
            self.assertEqual(orch.get_profile_config("pro_a").limits.max_request_tokens, 10000)
            self.assertEqual(orch.get_profile_config("pro_a").models.for_role("pro_a").model, "qwen2.5-coder:7b")

            # 4. 2-Layer Skills: Base skill disabled ONLY on pro_a + private skill created on pro_a
            sm_a = orch.get_profile_skill_manager("pro_a")
            sm_b = orch.get_profile_skill_manager("pro_b")
            sm_a.create_skill("a_private_sk", "A private skill", "Secret workflow")
            sm_a.set_enabled("base_helper", False)

            a_all = {s.name: s for s in sm_a.discover(role="pro_a", include_disabled=True)}
            b_all = {s.name: s for s in sm_b.discover(role="pro_b", include_disabled=True)}
            self.assertEqual(a_all["base_helper"].owner, "base")
            self.assertFalse(a_all["base_helper"].enabled)
            self.assertTrue(b_all["base_helper"].enabled)  # unaffected!
            self.assertEqual(a_all["a_private_sk"].owner, "pro_a")
            self.assertNotIn("a_private_sk", b_all)

            # 5. Selective Clone (default: config + saved_models + base_skill_states, NO private skills, NO memory!)
            cl = orch.clone_profile_settings("pro_a", "pro_b", include_config=True, include_base_skill_states=True, include_private_skills=False)
            self.assertTrue(cl["ok"])
            self.assertEqual(len(orch.list_profile_saved_models("pro_b")), 2)
            self.assertEqual(orch.get_profile_config("pro_b").limits.max_request_tokens, 10000)
            b_after = {s.name: s for s in sm_b.discover(role="pro_b", include_disabled=True)}
            self.assertFalse(b_after["base_helper"].enabled)  # loaded as disabled matching source!
            self.assertNotIn("a_private_sk", b_after)         # private skill NOT cloned by default!
            self.assertFalse((orch.memory_dir / "agents" / "pro_b" / "user_profile.md").exists())

            # 6. Copy single skill cross-profile
            cp_msg = orch.copy_skill_from_profile("pro_a", "a_private_sk", "pro_b")
            self.assertTrue(cp_msg.startswith("OK:"))
            self.assertIn("a_private_sk", [s.name for s in sm_b.discover(role="pro_b", include_disabled=True)])

            # 7. Equal First-Class Profiles: orchestrator can now be deleted when other profiles exist!
            del_msg = orch.delete_profile("orchestrator")
            self.assertTrue(del_msg.startswith("OK:"))
            self.assertNotIn("orchestrator", [p["name"] for p in orch.list_profiles()])


class TestProfilesSkillsAndCron(unittest.TestCase):
    def test_copy_skill_same_profile_guard_and_startup_missing_profile_fallback(self) -> None:
        import shutil
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            cfg_copy = ws / "config.yaml"
            shutil.copy(PROJECT_ROOT / "config.yaml", cfg_copy)
            prof_dir = ws / "profiles"
            prof_dir.mkdir()
            (prof_dir / "main_ai.md").write_text("# Main AI\n", encoding="utf-8")
            (prof_dir / "temp_ai.md").write_text("# Temp AI\n", encoding="utf-8")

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
            orch.switch_profile("temp_ai")
            orch.get_profile_skill_manager("temp_ai").create_skill("safe_sk", "desc", "body")
            # Copying onto the exact same profile MUST return ERROR and NOT delete the skill!
            msg = orch.copy_skill_from_profile("temp_ai", "safe_sk", "temp_ai")
            self.assertTrue(msg.startswith("ERROR:"))
            self.assertTrue((orch.memory_dir / "agents" / "temp_ai" / "skills" / "safe_sk" / "SKILL.md").exists())
            orch.save_session()

            # Simulate temp_ai.md deleted externally on disk -> restart must fall back cleanly to main_ai!
            (prof_dir / "temp_ai.md").unlink()
            orch2 = Orchestrator(
                config=load_config(cfg_copy),
                workspace_root=ws,
                profiles_dir=prof_dir,
                skills_dir=ws / "skills",
                config_path=cfg_copy,
                llm_client=_DummyLLM(),
            )
            self.assertEqual(orch2.active_profile, "main_ai")


    def test_v54_smart_ui_easy_settings_skills_studio_messenger_dock_and_tui(self):
        """Verify Prisma v54 Easy Settings, Balanced Skills Studio, True Light/Dark Theme, Messenger Dock, Ctrl+K, and Smart TUI."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        html = _read_web_bundle()
        for token in (
            "setSettingsMode",
            "selectEasyProvider",
            "skills-studio-grid",
            "skills-editor-textarea",
            "openCmdPalette",
            "applyResolvedTheme",
        ):
            self.assertIn(token, html)
        tui_src = (PROJECT_ROOT / "src" / "tui.py").read_text(encoding="utf-8")
        self.assertIn("◈ Prisma TUI — Multi-Agent AI Core (v168)", tui_src)
        self.assertIn("PRISMA_SLASH_COMMANDS", tui_src)
        self.assertIn("#slash-palette", tui_src)


    def test_v99_settings_mobile_fullscreen_symmetry_and_remixicons(self) -> None:
        """v99: Full-screen mobile Settings modal (.sm-dialog), symmetrical Profiles/Auto-Start/MCP grids, and uniform RemixIcons."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn('class="prof-picker-stack"', html)
        self.assertIn('class="prof-action-row"', html)
        self.assertIn('class="os-boot-grid"', html)
        self.assertIn('ri-computer-line', html)
        self.assertNotIn('🖥️', html)
        self.assertIn('ri-sparkling-2-line', html)
        self.assertIn('.sm-dialog', css)
        self.assertIn('.grid-2:has(> .card)', css)
        self.assertIn('.os-boot-item', css)
        self.assertIn('SERVER_VERSION = "v1.0.0-alpha"', _read_server_bundle())
        self.assertIn("UI_EXPECTED_VERSION = 'v1.0.0-alpha'", html)


    def test_v150_output_failure_loop_breaker_and_flutter_skill(self):
        """v150: Verify output-level repeated failure signature detector, loop-breaker wiring, and flutter_android_build skill."""
        from src.agents.base_agent import (
            ACTION_FIRST_DIRECTIVE,
            _extract_output_error_signature,
        )

        self.assertIn("ห้ามวนลูปซ้ำเดิม", ACTION_FIRST_DIRECTIVE)
        log1 = """
FAILURE: Build failed with an exception.
* What went wrong:
Execution failed for task ':app:compileReleaseKotlin'.
> Changes are not tracked, unable determine incremental changes.
BUILD FAILED in 3s
Gradle task assembleRelease failed with exit code 1
"""
        log2 = """
FAILURE: Build failed with an exception.
* What went wrong:
Execution failed for task ':app:compileReleaseKotlin'.
> Changes are not tracked, unable determine incremental changes.
BUILD FAILED in 5s
Gradle task assembleRelease failed with exit code 1
"""
        sig1 = _extract_output_error_signature("run_shell", log1, status="ok")
        sig2 = _extract_output_error_signature("run_shell", log2, status="ok")
        self.assertTrue(sig1)
        self.assertEqual(sig1, sig2)
        self.assertIn("compilereleasekotlin", sig1)
        self.assertEqual(_extract_output_error_signature("run_shell", "Built build/app/outputs/flutter-apk/app-release.apk (21.4MB).", status="ok"), "")

        ba_src = _read_py_bundle("src/agents/base_agent.py")
        self.assertIn("STRATEGY PIVOT", ba_src)
        self.assertIn("LOOP BREAKER", ba_src)
        self.assertIn("failure_sig_counts", ba_src)

        sk_path = Path(__file__).resolve().parent.parent / "skills" / "flutter_android_build" / "SKILL.md"
        self.assertTrue(sk_path.is_file())
        sk_txt = sk_path.read_text(encoding="utf-8")
        self.assertIn("kotlin.incremental=false", sk_txt)
        self.assertIn("android.permission.INTERNET", sk_txt)
        self.assertIn("/tmp/prisma_mobile_build", sk_txt)


    def test_v189_settings_menu_above_scope_and_avatar_modal_zindex(self):
        """v189: Verify #smScopeMount lives inside #smContentArea (below Settings menu tabs) and .prisma-modal-backdrop z-index sits above Settings modal so Avatar upload works."""
        html = _read_web_bundle()
        css = _read_theme_css()
        self.assertIn("z-index: 10020 !important", html)
        self.assertGreater(html.find('id="smScopeMount"'), html.find('class="sm-sidebar"'))
        self.assertIn(".sm-scope-bar-mount", css)

