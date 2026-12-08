"""Phase 1 Remote Desktop Control & Computer Use test suite."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from src.agents.execution_controller import ExecutionController
from src.memory.manager_parts.llm_message_builder import _prune_desktop_frame_images
from src.tools.desktop_os_adapter import DesktopOSAdapter, compute_frame_diff, ensure_desktop_site_packages, norm_to_px, px_to_norm
from src.tools.desktop_tools import (
    DesktopTools,
    pop_pending_desktop_frame,
    register_desktop_tools,
    set_desktop_ctrl,
)
from src.tools.registry import ToolRegistry


class _MockAdapter:
    def __init__(self, static_thumb: bytes | None = None) -> None:
        self.calls: list[tuple[str, Any]] = []
        self.static_thumb = static_thumb
        self._frame_seq = 0
        self.active_window = "VS Code"

    def doctor(self) -> dict:
        return {
            "available": True,
            "os": "linux",
            "display_server": "x11",
            "logical_size": [1920, 1080],
            "physical_size": [1920, 1080],
            "scale_factor": 1.0,
            "cursor_norm": [500, 500],
            "active_window": self.active_window,
            "missing_deps": [],
            "remediation": [],
        }

    def get_active_window_title(self) -> str:
        return self.active_window

    def capture_screen(self, **kwargs):
        self._frame_seq += 1
        thumb = self.static_thumb if self.static_thumb is not None else bytes([self._frame_seq % 250] * (64 * 36))
        meta = {
            "width": 1280,
            "height": 720,
            "logical_size": [1920, 1080],
            "cursor_norm": [320, 480],
            "active_window": self.active_window,
        }
        return "ZmFrZV9qcGVn", meta, thumb

    def click(self, x_norm, y_norm, button="left", clicks=1):
        self.calls.append(("click", (x_norm, y_norm, button, clicks)))
        return norm_to_px(x_norm, y_norm, 1920, 1080)

    def move(self, x_norm, y_norm, duration=0.08):
        self.calls.append(("move", (x_norm, y_norm)))
        return norm_to_px(x_norm, y_norm, 1920, 1080)

    def drag(self, x1, y1, x2, y2, duration=0.2):
        self.calls.append(("drag", (x1, y1, x2, y2)))
        return 0, 0, 100, 100

    def type_text(self, text, press_enter=False):
        self.calls.append(("type", (text, press_enter)))
        return "clipboard_paste" if any(ord(c) >= 128 for c in text) else "pyautogui_write"

    def press_key(self, key):
        self.calls.append(("key", key))

    def hotkey(self, keys):
        self.calls.append(("hotkey", list(keys)))

    def scroll(self, clicks, x_norm=None, y_norm=None):
        self.calls.append(("scroll", (clicks, x_norm, y_norm)))

    def sleep_ms(self, ms):
        self.calls.append(("wait", ms))


class TestPhase1DesktopControl(unittest.TestCase):
    def tearDown(self) -> None:
        pop_pending_desktop_frame()
        set_desktop_ctrl(None)

    def test_coordinate_normalization_and_clamping(self) -> None:
        self.assertEqual(norm_to_px(0, 0, 1920, 1080), (0, 0))
        self.assertEqual(norm_to_px(1000, 1000, 1920, 1080), (1919, 1079))
        self.assertEqual(norm_to_px(-50, 1500, 3840, 2160), (0, 2159))
        self.assertEqual(px_to_norm(1919, 1079, 1920, 1080), (1000, 1000))
        self.assertLess(compute_frame_diff(b"\x00" * 100, b"\x00" * 100), 0.001)
        self.assertGreater(compute_frame_diff(b"\x00" * 100, b"\xff" * 100), 0.99)

    def test_batch_execution_and_pending_frame_handoff(self) -> None:
        reg = ToolRegistry()
        adapter = _MockAdapter()
        tools = register_desktop_tools(reg, orchestrator=None, adapter=adapter)
        res_str = tools.desktop_control(
            action="batch",
            steps=[
                {"action": "click", "x": 250, "y": 400},
                {"action": "type", "text": "สวัสดี Prisma", "press_enter": True},
                {"action": "hotkey", "keys": ["ctrl", "s"]},
            ],
        )
        res = json.loads(res_str)
        self.assertTrue(res["ok"])
        self.assertEqual(len(res["executed_steps"]), 3)
        self.assertEqual(res["executed_steps"][1]["mode"], "clipboard_paste")
        self.assertNotIn("ZmFrZV9qcGVn", res_str)
        staged = pop_pending_desktop_frame()
        self.assertIsNotNone(staged)
        self.assertEqual(staged["b64"], "ZmFrZV9qcGVn")
        self.assertIn("Desktop Frame action=batch", staged["caption"])

    def test_kill_switch_aborts_mid_batch_and_approval_gate_blocks_destructive_hotkey(self) -> None:
        adapter = _MockAdapter()
        tools = DesktopTools(orchestrator=None, adapter=adapter)
        ctrl = ExecutionController()
        prev = set_desktop_ctrl(ctrl)
        try:
            ctrl.stop()
            blocked = tools.desktop_control(
                action="batch",
                steps=[{"action": "click", "x": 100, "y": 100}],
            )
            self.assertTrue(blocked.startswith("BLOCKED:"))
            self.assertEqual(adapter.calls, [])

            ctrl2 = ExecutionController()
            ctrl2.request_approval = MagicMock(return_value=False)
            set_desktop_ctrl(ctrl2)
            denied = tools.desktop_control(action="hotkey", keys=["alt", "f4"])
            self.assertTrue(denied.startswith("PERMISSION_DENIED:"))
            ctrl2.request_approval.assert_called_once()
        finally:
            set_desktop_ctrl(prev)

    def test_two_stall_rule_and_sliding_image_window(self) -> None:
        adapter = _MockAdapter(static_thumb=b"\x42" * (64 * 36))
        tools = DesktopTools(orchestrator=None, adapter=adapter)
        # Initial baseline screenshot
        tools.desktop_control(action="screenshot")
        # 1st action with identical screen -> zero_diff_streak=1
        r1 = json.loads(tools.desktop_control(action="click", x=100, y=100))
        self.assertEqual(r1["zero_diff_streak"], 1)
        self.assertNotIn("stall_warning", r1)
        # 2nd action with identical screen -> zero_diff_streak=2 -> stall_warning!
        r2 = json.loads(tools.desktop_control(action="click", x=100, y=100))
        self.assertEqual(r2["zero_diff_streak"], 2)
        self.assertIn("stall_warning", r2)

        # Sliding Image Window keeps only latest 2 _desktop_frame images
        msgs = [
            {"role": "user", "content": "[Frame 1]", "images": [{"data": "1"}], "_desktop_frame": True},
            {"role": "user", "content": "[Frame 2]", "images": [{"data": "2"}], "_desktop_frame": True},
            {"role": "user", "content": "[Frame 3]", "images": [{"data": "3"}], "_desktop_frame": True},
            {"role": "user", "content": "[Frame 4]", "images": [{"data": "4"}], "_desktop_frame": True},
        ]
        pruned = _prune_desktop_frame_images(msgs, keep_latest=2)
        self.assertNotIn("images", pruned[0])
        self.assertNotIn("images", pruned[1])
        self.assertEqual(pruned[0]["content"], "[Frame 1]")
        self.assertEqual(pruned[2]["images"][0]["data"], "3")
        self.assertEqual(pruned[3]["images"][0]["data"], "4")

    def test_desktop_skill_exists_and_pure_english(self) -> None:
        sk = Path("skills/desktop_computer_use/SKILL.md")
        self.assertTrue(sk.exists())
        txt = sk.read_text(encoding="utf-8")
        self.assertFalse(any("\u0e00" <= ch <= "\u0e7f" for ch in txt))



    def test_web_ui_image_preview_optimistic_backdrop_and_history(self) -> None:
        cuv = Path("src/web/static/js/views/cloud-update-view.js").read_text(encoding="utf-8")
        self.assertIn("data-opt-img-idx", cuv)
        self.assertIn("openImageGallery(optImgs", cuv)

        mlb = Path("src/web/static/js/components/media-lightbox.js").read_text(encoding="utf-8")
        self.assertIn("lbDidDrag", mlb)
        self.assertIn("if (e.target === stage) closePreview()", mlb)
        self.assertIn("if (e.target === body) closePreview()", mlb)
        self.assertIn("if (e.target === modal) closePreview()", mlb)

        pss = Path("src/web/static/js/prisma-state-sync.js").read_text(encoding="utf-8")
        self.assertIn("_resolveAttUrl", pss)
        self.assertIn("Array.isArray(m.images)", pss)



    def test_desktop_site_packages_bridge_and_doctor_python_executable(self) -> None:
        added = ensure_desktop_site_packages()
        self.assertIsInstance(added, list)
        doc = DesktopOSAdapter().doctor()
        self.assertIn("os", doc)
        if doc.get("display_server") != "headless":
            self.assertIn("python_executable", doc)



    def test_notification_background_only_dedupe_and_no_truncation(self) -> None:
        nc = Path("src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertIn("document.hasFocus()", nc)
        self.assertNotIn("if (!isUserLookingRightHere || _isPrismaNotiVoiceEnabled())", nc)
        self.assertIn("if (!isUserLookingRightHere)", nc)
        self.assertIn("_recentNotiFingerprints", nc)
        self.assertIn("resetIdleWatchdog", nc)
        self.assertIn("window._prismaNotiUtter = utter", nc)
        self.assertNotIn("const timeoutId", nc)
        self.assertIn("12000", nc)
        self.assertIn(".slice(0, 1200)", nc)
        self.assertIn("setPrismaNotiMode", nc)
        sm = Path("src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn("selPrismaNotiMode", sm)



    def test_v64_all_eight_fixes_and_web_chat_media_skill(self) -> None:
        import json, tempfile
        from src.tools.stage_tools import register_stage_tools, get_stage_snapshot_for_session
        from src.tools.registry import ToolRegistry

        # 1. i18n EN phrase for split label
        phrases = json.loads(Path("src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        self.assertEqual(phrases.get("รูปแบบเสียงแจ้งเตือน"), "Notification Audio Mode")

        # 2 & 4. Notification mode + active-tab guard + no 220 truncation
        cev = Path("src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("getPrismaNotiMode", cev)
        self.assertIn("!_lookingHere", cev)
        self.assertIn("spokenBody: fullClean.slice(0, 1200)", cev)
        nc = Path("src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertIn("function getPrismaNotiMode()", nc)
        self.assertIn("setTimeout(() => finish(pcmChunks.length > 0), 350)", nc)

        # 5 & 7. send_media_to_chat + Present Board persistence + web_chat_media skill
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            sample = td_p / "shot.png"
            sample.write_bytes(b"\x89PNG\r\n\x1a\n")
            class DummyOrch:
                active_profile = "prisma"
                memory_dir = td_p
                workspace_root = td_p
                def get_active_session_id(self): return "sess_test_64"
            orch = DummyOrch()
            reg = ToolRegistry()
            register_stage_tools(reg, orch)
            res = json.loads(reg.execute("orchestrator", "send_media_to_chat", {"path": str(sample), "caption": "My Shot"}))
            self.assertTrue(res["ok"])
            self.assertIn("/api/uploads/sess_test_64/", res["url"])
            self.assertTrue(res["markdown"].startswith("![My Shot](/api/uploads/sess_test_64/"))

            reg.execute("orchestrator", "manage_stage_board", {
                "action": "present_add", "title": "Saved Note", "content": "Hello", "kind": "markdown", "user_pin": True
            })
            orch.stage_state.pop("present_by_session", None)
            snap = get_stage_snapshot_for_session(orch, "sess_test_64")
            self.assertEqual(len(snap["items"]), 1)
            self.assertEqual(snap["items"][0]["title"], "Saved Note")

        skill_md = Path("skills/web_chat_media/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("send_media_to_chat", skill_md)

        # 9. Lightbox & markdown missing image guard
        mlb = Path("src/web/static/js/components/media-lightbox.js").read_text(encoding="utf-8")
        self.assertIn("img.onerror", mlb)
        mr = Path("src/web/static/js/components/markdown-renderer.js").read_text(encoding="utf-8")
        self.assertIn("ไม่สามารถดูภาพได้", mr)



    def test_v65_save_yaml_dict_and_notification_mode_test_respects_mode(self) -> None:
        import tempfile
        from src.config_loader import load_yaml_dict, save_yaml_dict

        with tempfile.TemporaryDirectory() as td:
            yp = Path(td) / "sub" / "cfg.yaml"
            save_yaml_dict(yp, {"timezone": "Asia/Bangkok", "nested": {"ok": True}})
            loaded = load_yaml_dict(yp)
            self.assertEqual(loaded["timezone"], "Asia/Bangkok")
            self.assertTrue(loaded["nested"]["ok"])

        nc = Path("src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertIn("forceVoice: mode === 'ai'", nc)
        self.assertIn("window.PrismaSelect.sync(selMode)", nc)
        self.assertIn("function togglePrismaNotiSound", nc)
        ux = Path("src/web/static/js/components/ux-enhancements.js").read_text(encoding="utf-8")
        self.assertIn("selPrismaNotiMode", ux)



    def test_v66_responsive_present_fill_and_stage_viewport_telemetry(self) -> None:
        spa = Path("src/web/static/js/engine/stage-present-artifacts.js").read_text(encoding="utf-8")
        self.assertIn("function getPrismaStageViewport()", spa)
        self.assertIn("present-card-fill", spa)
        self.assertIn("single-card", spa)
        css = Path("src/web/static/css/base/mobile-and-modals/settings-shell.css").read_text(encoding="utf-8")
        self.assertIn(".present-card.present-card-fill", css)
        sp = Path("src/memory/manager_parts/system_prompt.py").read_text(encoding="utf-8")
        self.assertIn("STAGE VIEWPORT", sp)
        self.assertIn("iframe_width", sp)



    def test_v67_mini_sidebar_bottom_3_buttons_and_theme_picker_modal(self) -> None:
        sb = Path("src/web/static/partials/sidebar.html").read_text(encoding="utf-8")
        self.assertIn('id="btnSbCleanupRam"', sb)
        self.assertIn('id="btnSbThemePicker"', sb)
        self.assertIn('onclick="openThemeModal()"', sb)
        css_ctrl = Path("src/web/static/css/base/tokens-layout/cards-and-controls.css").read_text(encoding="utf-8")
        self.assertIn(".sidebar.collapsed .sb-footer", css_ctrl)
        self.assertIn("margin-top: auto", css_ctrl)
        self.assertIn(".sidebar.collapsed #btnSbCleanupRam", css_ctrl)
        css_tok = Path("src/web/static/css/base/tokens-layout/tokens-and-reset.css").read_text(encoding="utf-8")
        for preset in ("paper", "sky", "ocean", "emerald", "rose", "cyber"):
            self.assertIn(f'[data-theme-preset="{preset}"]', css_tok)
        core = Path("src/web/static/js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("PRISMA_THEME_PRESETS", core)
        self.assertIn("function openThemeModal()", core)
        self.assertIn("function applyThemePreset(", core)


    def test_v68_theme_presets_beat_palette_variables_cascade(self) -> None:
        pv = Path("src/web/static/css/theme/palette-and-controls/palette-variables.css").read_text(encoding="utf-8")
        for preset in ("paper", "sky", "ocean", "emerald", "rose", "cyber"):
            self.assertIn(f':root[data-theme][data-theme-preset="{preset}"]', pv)
        self.assertIn("--surface-solid:", pv)
        self.assertIn("--prism-grad:", pv)


    def test_v69_all_9_ux_and_present_fixes(self) -> None:
        sm = Path("src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn('data-sm-pane="notifications"', sm)
        self.assertIn('id="sm-pane-notifications"', sm)
        md = Path("src/web/static/css/base/mobile-and-modals/modals-and-dialogs.css").read_text(encoding="utf-8")
        self.assertIn("translate: -50% 0", md)
        v254 = Path("src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn("background: transparent !important", v254)
        fsp = Path("src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn("copyPolishedPrompt", fsp)
        self.assertIn("handlePolishBoxKeydown", fsp)
        spa = Path("src/web/static/js/engine/stage-present-artifacts.js").read_text(encoding="utf-8")
        self.assertIn("openMediaLightbox", spa)
        uis = Path("src/web/static/js/components/ui/ui-select.js").read_text(encoding="utf-8")
        self.assertIn("menu.dataset.dir = 'up'", uis)


    def test_v70_identity_lock_unlimited_tts_and_db_protection(self) -> None:
        import tempfile
        from src.config_loader import AppConfig
        from src.memory.memory_manager import MemoryManager

        sp = Path("src/memory/manager_parts/system_prompt.py").read_text(encoding="utf-8")
        self.assertNotIn("AUTHORITATIVE PROFILE IDENTITY LOCK", sp)
        self.assertIn("has_prior_history", sp)

        ce = Path("src/web/context_parts/chat_execution.py").read_text(encoding="utf-8")
        self.assertIn('"id": target_sess_id', ce)

        # Verify custom profile in brand-new room loads latest KG + user_profile + memory without leaking old session_summary
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            pdir = tdp / "profiles"
            mdir = tdp / "workspace_memory"
            pdir.mkdir()
            mdir.mkdir()
            (pdir / "nova.md").write_text("# Profile Nova\nYou are Nova.", encoding="utf-8")
            (mdir / "knowledge_graph.md").write_text("- **[identity] Nova**: Updated identity fact 2026", encoding="utf-8")
            (mdir / "agents" / "nova").mkdir(parents=True, exist_ok=True)
            (mdir / "agents" / "nova" / "user_profile.md").write_text("- Boss prefers concise Thai", encoding="utf-8")
            (mdir / "session_summary.md").write_text("OLD ROOM SUMMARY THAT MUST NOT LEAK", encoding="utf-8")

            mm = MemoryManager(role="nova", config=AppConfig(), profiles_dir=pdir, workspace_memory_dir=mdir)
            mm.active_session_meta = {"session_id": "new_room_1", "title": "Fresh Room", "channel": "web"}
            mm.l1_messages = [{"role": "user", "content": "สวัสดี"}]
            sys_p = mm.load_system_prompt()
            self.assertIn("Session ID: `new_room_1`", sys_p)
            self.assertIn("Updated identity fact 2026", sys_p)
            self.assertIn("Boss prefers concise Thai", sys_p)
            self.assertNotIn("OLD ROOM SUMMARY THAT MUST NOT LEAK", sys_p)
            self.assertEqual(mm._tokenize_for_recall("สวัสดีครับ"), set())
            self.assertIn("load_shared_identity_bundle", Path("src/agents/orchestrator_parts/voice_session_credentials.py").read_text(encoding="utf-8"))

        ttc = Path("src/web/static/js/helpers/tts-and-clipboard.js").read_text(encoding="utf-8")
        self.assertIn("function _splitTtsIntoChunks", ttc)
        self.assertNotIn("cleaned.slice(0, 1200)", ttc)

        from src.tools.shell_tools import is_protected_db_command
        self.assertTrue(is_protected_db_command("rm -f workspace_memory/prisma.db"))
        self.assertTrue(is_protected_db_command("sqlite3 prisma.db 'DROP TABLE sessions'"))
        self.assertFalse(is_protected_db_command("ls -la"))

        from src.tools.fs_tools import FileSystemTools
        import tempfile
        from src.memory.sqlite_store import SQLiteSessionStore
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            dbp = tdp / "workspace_memory" / "prisma.db"
            store = SQLiteSessionStore(dbp)
            fs = FileSystemTools(tdp)
            res = fs.delete_path("workspace_memory/prisma.db")
            self.assertIn("BLOCKED (Database Protection)", res)
            self.assertTrue(dbp.exists())
            # Simulate external deletion -> auto-healing on next operation
            dbp.unlink()
            rows = store.list_sessions()
            self.assertEqual(rows, [])
            self.assertTrue(dbp.exists())



    def test_v72_crystal_prism_loader_and_global_transitions(self) -> None:
        cb = Path("src/web/static/css/base/chat-and-theme/chat-bubbles-and-markdown.css").read_text(encoding="utf-8")
        self.assertIn(".prisma-eq::before", cb)
        self.assertIn("@keyframes prismaPrismSpinBounce", cb)
        tcc = Path("src/web/static/css/theme/layout-and-stage/theme-chat-and-cards.css").read_text(encoding="utf-8")
        self.assertIn(".sess-eq::before", tcc)
        tp_css = Path("src/web/static/css/base/mobile-and-modals/transitions-and-polish.css").read_text(encoding="utf-8")
        self.assertIn("@keyframes prismaMenuSpring", tp_css)
        self.assertIn("@keyframes prismaStageSwitch", tp_css)
        self.assertIn("prefers-reduced-motion", tp_css)
        self.assertIn("prismaToastIn", tp_css)
        self.assertIn("right: 22px !important", tcc)


    def test_v74_ten_svg_prism_loaders_and_deep_transitions(self) -> None:
        pl = Path("src/web/static/js/components/ui/ui-prism-loaders.js").read_text(encoding="utf-8")
        self.assertIn("PRISMA_LOADER_PRESETS", pl)
        for pid in (
            "orbit-dash", "spin-bounce", "rainbow-ring", "shatter-burst", "laser-draw",
            "double-helix", "spectrum-beam", "gyro-rings", "pulse-glitch", "holo-float"
        ):
            self.assertIn(pid, pl)
        core = Path("src/web/static/js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("prismaLoaderGrid", core)
        self.assertIn("renderPrismLoaderPicker", core)
        tp_css = Path("src/web/static/css/base/mobile-and-modals/transitions-and-polish.css").read_text(encoding="utf-8")
        self.assertIn("prismaStepSlideIn", tp_css)
        self.assertIn(".prisma-loader-grid", tp_css)
        self.assertIn("#execExpandBody", tp_css)


    def test_v75_universal_window_drawer_and_control_transitions(self) -> None:
        cc = Path("src/web/static/css/base/tokens-layout/cards-and-controls.css").read_text(encoding="utf-8")
        self.assertIn("min-width 260ms", cc)
        self.assertIn("transform: translateX(16px)", cc)
        tp_css = Path("src/web/static/css/base/mobile-and-modals/transitions-and-polish.css").read_text(encoding="utf-8")
        for tok in (
            "prismaWindowSwitch", "prismaDrawerPaneIn", "prismaStageReveal",
            ".tab.active", ".right-drawer.open", ".drawer-body.active", ".drawer-tab",
            ".prisma-split-wrap:not(.map-closed) .prisma-map-pane"
        ):
            self.assertIn(tok, tp_css)


    def test_v76_marquee_overflow_en_i18n_center_modal_and_polish_loader(self) -> None:
        import json
        mq = Path("src/web/static/js/components/ui/ui-marquee-overflow.js").read_text(encoding="utf-8")
        self.assertIn("applyMarqueeIfOverflow", mq)
        self.assertIn(".ps-opt-label", mq)
        en = json.loads(Path("src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        self.assertIn("ไอคอนโหลดปริซึม (10 สไตล์ลายเส้น)", en)
        self.assertIn("เปลี่ยนไอคอนโหลดปริซึมเป็น: ", en)
        fp = Path("src/web/static/js/helpers/fuzzy-search-polish.js").read_text(encoding="utf-8")
        self.assertIn("prisma-polish-loading", fp)
        self.assertIn("prisma-shimmer", fp)
        tp_css = Path("src/web/static/css/base/mobile-and-modals/transitions-and-polish.css").read_text(encoding="utf-8")
        self.assertIn("prismaMarqueeGlide", tp_css)
        self.assertIn("#prismaThemeModal", tp_css)


    def test_v77_continuous_marquee_pin_icon_channel_tags_and_ai_sender(self) -> None:
        vj = Path("src/web/voice_jobs.py").read_text(encoding="utf-8")
        self.assertIn('channel="voice_job"', vj)
        fr = Path("src/web/static/js/helpers/format-and-render.js").read_text(encoding="utf-8")
        self.assertIn("ri-pushpin-2-fill room-pin-ico", fr)
        sb = Path("src/web/static/partials/sidebar.html").read_text(encoding="utf-8")
        for opt in ("web_voice", "mobile", "mobile_voice", "background", "cron"):
            self.assertIn(f'value="{opt}"', sb)
        core = Path("src/web/static/js/prisma-core.js").read_text(encoding="utf-8")
        self.assertIn("isAiCreatedSession", core)
        self.assertIn("session-title-text", core)
        ss = Path("src/web/static/js/prisma-state-sync.js").read_text(encoding="utf-8")
        self.assertIn("isAiBgRoom", ss)
        self.assertIn("' backend'", ss)


    def test_v78_seamless_one_way_marquee_ticker(self) -> None:
        mq = Path("src/web/static/js/components/ui/ui-marquee-overflow.js").read_text(encoding="utf-8")
        self.assertIn("prisma-mq-copy", mq)
        self.assertIn("prisma-mq-sep", mq)
        tp_css = Path("src/web/static/css/base/mobile-and-modals/transitions-and-polish.css").read_text(encoding="utf-8")
        self.assertIn("translateX(-50%)", tp_css)
        self.assertIn("linear infinite", tp_css)

if __name__ == "__main__":
    unittest.main()
