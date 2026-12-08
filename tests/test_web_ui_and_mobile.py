from __future__ import annotations

from tests._test_helpers import *
from tests._test_helpers import _read_py_bundle, _read_server_bundle, _read_theme_css, _read_web_bundle, _V17SimpleFakeLLM

class TestV18SixLayerThreeLoopAndWebSearch(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)
        (self.ws / "core.py").write_text("VALUE = 1\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_web_search_parser_and_html_stripper(self) -> None:
        from src.tools.web_tools import _strip_html_to_text, parse_duckduckgo_html

        sample_html = (
            '<div class="result">'
            '<a class="result__a" href="/l/?uddg=https%3A%2F%2Ffastapi.tiangolo.com%2F">FastAPI Docs</a>'
            '<a class="result__snippet">Modern Python web framework.</a>'
            '</div>'
        )
        items = parse_duckduckgo_html(sample_html, max_results=5)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "FastAPI Docs")
        self.assertEqual(items[0]["url"], "https://fastapi.tiangolo.com/")
        self.assertIn("Modern Python", items[0]["snippet"])

        cleaned = _strip_html_to_text("<html><head><style>body{}</style></head><body><h1>Hello</h1><script>bad()</script><p>World</p></body></html>")
        self.assertIn("Hello", cleaned)
        self.assertIn("World", cleaned)
        self.assertNotIn("bad()", cleaned)

    def test_layer2_checkpoint_and_atomic_rollback(self) -> None:
        from src.tools.checkpoint_tools import CheckpointManager

        mgr = CheckpointManager(self.ws, self.ws / "workspace_memory")
        res = mgr.create_checkpoint(label="Clean Baseline")
        self.assertTrue(res.startswith("OK:"))

        # Mutate existing file & create stray file
        (self.ws / "core.py").write_text("VALUE = 999  # broken\n", encoding="utf-8")
        (self.ws / "stray.py").write_text("oops\n", encoding="utf-8")

        rb = mgr.rollback_checkpoint()
        self.assertTrue(rb.startswith("OK:"))
        self.assertEqual((self.ws / "core.py").read_text(encoding="utf-8"), "VALUE = 1\n")
        self.assertFalse((self.ws / "stray.py").exists())

    def test_layer6_error_digest_filter_and_structured_logs(self) -> None:
        from src.memory.structured_logs import StructuredLogManager, digest_error_output

        noisy = "\n".join([f"noise line {i}" for i in range(1, 30)])
        noisy += "\nAssertionError: expected 42 but got 0\n"
        noisy += "\n".join([f"after line {i}" for i in range(1, 15)])
        digest = digest_error_output(noisy, context_lines=5)
        self.assertIn("AssertionError: expected 42 but got 0", digest)
        self.assertNotIn("noise line 1\n", digest)

        logs = StructuredLogManager(self.ws / "workspace_memory")
        logs.log_audit("tool_call", "orchestrator", "called web_search")
        d = logs.log_verification("T-01", False, noisy)
        self.assertIn("AssertionError", d)
        self.assertGreaterEqual(len(logs.read_recent_audit()), 2)

    def test_web_v18_checkpoints_and_logs_endpoints(self) -> None:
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
                r_c = client.post(f"{base}/api/checkpoints", json={"label": "Before Edit"}).json()
                self.assertTrue(r_c["message"].startswith("OK:"))
                ckpt_id = r_c["checkpoints"][0]["id"]
                (self.ws / "core.py").write_text("VALUE = 0\n", encoding="utf-8")
                r_rb = client.post(f"{base}/api/checkpoints/{ckpt_id}/rollback", json={}).json()
                self.assertTrue(r_rb["message"].startswith("OK:"))
                self.assertEqual((self.ws / "core.py").read_text(encoding="utf-8"), "VALUE = 1\n")

                r_logs = client.get(f"{base}/api/logs").json()
                self.assertIn("audit", r_logs)
                self.assertIn("verification", r_logs)
        finally:
            server.shutdown()
            server.server_close()


class TestV24MultiImagePasteAndLightbox(unittest.TestCase):
    def test_multiple_pasted_images_with_same_name_deduplicated_and_sent_to_llm(self) -> None:
        import base64
        import threading
        import httpx
        from src.web.server import create_server

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            cfg_copy = ws / "config.yaml"
            cfg_copy.write_text((PROJECT_ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            seen_images = []

            class VisionCaptureLLM:
                def chat(self, model, messages, tools=None, temperature=0.1):
                    for m in messages:
                        if m.get("images"):
                            seen_images.extend(m["images"])
                    return LLMResponse(content="ได้รับรูปภาพครบทั้ง 2 รูปพร้อมข้อความแล้ว")
                def summarize(self, model, prompt):
                    return "sum"

            server, _ = create_server(ws, cfg_copy, host="127.0.0.1", port=0, llm_client=VisionCaptureLLM())
            port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                tiny_png = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode("ascii")
                with httpx.Client(timeout=10.0) as client:
                    r = client.post(
                        f"http://127.0.0.1:{port}/api/chat",
                        json={
                            "message": "เปรียบเทียบ 2 รูปนี้ให้หน่อย",
                            "attachments": [
                                {"name": "image.png", "mime_type": "image/png", "content_base64": f"data:image/png;base64,{tiny_png}"},
                                {"name": "image.png", "mime_type": "image/png", "content_base64": f"data:image/png;base64,{tiny_png}"},
                            ],
                        },
                    ).json()
                self.assertEqual(len(r["attachments"]), 2)
                self.assertNotEqual(r["attachments"][0]["name"], r["attachments"][1]["name"])
                self.assertEqual(len(seen_images), 2)
            finally:
                server.shutdown()
                server.server_close()


class TestWebUIAndMobile(unittest.TestCase):
    def test_v53_prisma_brand_ui_and_tui_live_thinking(self):
        """Verify Prisma v53 brand, global collapsible top bar, persistent left thinking bubble, and TUI spinner."""
        from src.web.server import SERVER_VERSION
        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        html = _read_web_bundle()
        self.assertIn("Prisma", html)
        self.assertIn("renderPrismaThinkingBubble", html)
        self.assertIn("describePrismaTool", html)
        self.assertIn("toggleExecBarExpand", html)
        self.assertIn("prismaAuraPulse", html)
        tui_src = (PROJECT_ROOT / "src" / "tui.py").read_text(encoding="utf-8")
        self.assertIn("◈ Prisma TUI", tui_src)
        self.assertIn("_describe_tui_activity", tui_src)
        self.assertIn("#thinking-strip", tui_src)
        self.assertIn("BRAILLE_SPINNER_FRAMES", tui_src)


    def test_v85_chat_mermaid_syntax_highlight_and_markdown_images(self):
        """v85: Mermaid.js flowchart rendering, Highlight.js syntax highlighting, and rich Markdown/HTML image support in Web Chat UI."""
        import os, re, subprocess, shutil
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        html = _read_web_bundle()

        # 1. Version sync + CDN assets
        self.assertIn("const UI_EXPECTED_VERSION = 'v1.0.0-alpha';", html)
        self.assertIn("atom-one-dark.min.css", html)
        self.assertIn("highlight.min.js", html)
        self.assertIn("mermaid.min.js", html)

        # 2. Helper functions present
        for fn_name in [
            "hydrateMermaidDiagrams",
            "toggleMermaidView",
            "downloadMermaidSvg",
            "hydrateCodeBlocks",
            "scheduleRichMarkdownHydration",
            "openMdImageLightbox",
            "handleMdImageError",
            "_sanitizeMediaUrl",
            "_normalizeHljsLang",
        ]:
            self.assertIn(fn_name, html, f"Missing {fn_name} in index.html")

        # 3. Functional JS test via Node.js
        if shutil.which("node"):
            js_code = "\n".join((Path(__file__).resolve().parent.parent / "src" / "web" / "static" / "js" / "components" / fn).read_text(encoding="utf-8") for fn in ("markdown-renderer.js", "markdown-inline-mermaid.js"))
            start_i = js_code.index("function escapeHtml(str)")
            end_i = js_code.index("function copyCode(id)")
            snippet = js_code[start_i:end_i]
            js_checks = """
const document = { querySelectorAll: () => [], getElementById: () => null, documentElement: { getAttribute: () => 'dark' } };
const window = {};
function hydrateLinkPreviews() {}
""" + snippet + """
const outMermaid = renderMarkdown('```mermaid\\ngraph TD\\n  A[Start] --> B[End]\\n```');
if (!outMermaid.includes('class="mermaid-block"') || !outMermaid.includes('data-mermaid-pending="1"')) {
  throw new Error('Mermaid block failed: ' + outMermaid);
}
const outPy = renderMarkdown('```py\\ndef hello():\\n    return "hi"\\n```');
if (!outPy.includes('class="hljs language-python"') || !outPy.includes('data-hljs-pending="1"')) {
  throw new Error('Python hljs block failed: ' + outPy);
}
const outHtml = renderMarkdown('```html\\n<div class="x">Hi</div>\\n```');
if (!outHtml.includes('class="hljs language-xml"')) {
  throw new Error('HTML hljs block failed: ' + outHtml);
}
const outImg = renderMarkdown('![Chart](https://example.com/chart.png "Monthly Sales")');
if (!outImg.includes('<img class="md-img"') || !outImg.includes('https://example.com/chart.png') || !outImg.includes('Monthly Sales')) {
  throw new Error('Markdown image failed: ' + outImg);
}
const outLocalImg = renderMarkdown('![Photo](workspace_memory/uploads/telegram/p1.jpg)');
if (!outLocalImg.includes('/api/uploads/telegram/p1.jpg')) {
  throw new Error('Local upload image rewrite failed: ' + outLocalImg);
}
const outRawImg = renderMarkdown('<img src="https://example.com/a.webp" alt="Demo">');
if (!outRawImg.includes('<img class="md-img"') || !outRawImg.includes('https://example.com/a.webp')) {
  throw new Error('Escaped HTML img failed: ' + outRawImg);
}
const outXss = renderMarkdown('![bad](javascript:alert(1))');
if (outXss.includes('<img')) {
  throw new Error('XSS image should be rejected: ' + outXss);
}
console.log('NODE_RENDER_MARKDOWN_V85_OK');
"""
            res = subprocess.run(["node", "-e", js_checks], capture_output=True, text=True, timeout=15)
            self.assertEqual(res.returncode, 0, f"Node renderMarkdown test failed: {res.stderr}")
            self.assertIn("NODE_RENDER_MARKDOWN_V85_OK", res.stdout)


    def test_v86_mermaid_auto_sanitize_and_heal(self):
        """v86: Auto-sanitize and multi-pass heal common LLM Mermaid syntax errors (e.g. glued '<style End fill:#F44')."""
        import re, subprocess, shutil
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        html = _read_web_bundle()

        self.assertIn("function _sanitizeMermaidCode(raw)", html)
        self.assertIn("function _autoHealMermaidCode(raw)", html)
        self.assertIn("function _stripMermaidStyleLines(raw)", html)
        self.assertIn(".msg-body .mermaid-src code", html)

        if shutil.which("node"):
            js_code = "\n".join((Path(__file__).resolve().parent.parent / "src" / "web" / "static" / "js" / "components" / fn).read_text(encoding="utf-8") for fn in ("markdown-renderer.js", "markdown-inline-mermaid.js"))
            s_i = js_code.index("function _sanitizeMermaidCode(raw)")
            e_i = js_code.index("async function hydrateMermaidDiagrams")
            snippet = js_code[s_i:e_i]
            checks = snippet + """
const broken = "flowchart TD\\n  Start([เริ่ม]) --> End([จบ])\\n  style Start fill:#4CAF50,stroke:#333,stroke-width:2px,color:#fff <style End fill:#F44336,stroke:#333,stroke-width:2px,color:#fff";
const clean = _sanitizeMermaidCode(broken);
if (clean.includes('<style')) throw new Error('Failed to strip <style: ' + clean);
if (!clean.includes('\\nstyle End fill:#F44336')) throw new Error('Failed to split style End onto newline: ' + clean);

const tricky = "flowchart TD\\n  A[อัปเดตสต็อก & บันทึก (Log)] --> B[เสร็จ]";
const healed = _autoHealMermaidCode(tricky);
if (!healed.includes('A["อัปเดตสต็อก & บันทึก (Log)"]')) throw new Error('Failed to quote tricky label: ' + healed);

const stripped = _stripMermaidStyleLines(broken);
if (stripped.includes('style Start') || stripped.includes('style End')) throw new Error('Failed to strip style lines: ' + stripped);
console.log('NODE_MERMAID_HEAL_V86_OK');
"""
            res = subprocess.run(["node", "-e", checks], capture_output=True, text=True, timeout=15)
            self.assertEqual(res.returncode, 0, f"Node Mermaid heal test failed: {res.stderr}")
            self.assertIn("NODE_MERMAID_HEAL_V86_OK", res.stdout)


    def test_v89_ui_overhaul_more_menu_font_icons_and_settings_popup_modal(self):
        """v89: Fix clipped '...' moreMenuPop, load RemixIcon font icons, pin Settings gear button to sidebar footer, and unify Settings Popup Modal."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        html = _read_web_bundle()

        # 1. More menu (...) unclipped
        self.assertIn("overflow: visible !important;", html)
        self.assertIn('id="moreMenuBtn"', html)
        self.assertIn('id="moreMenuPop"', html)

        # 2. RemixIcon font icon library loaded
        self.assertIn("remixicon.css", html)
        self.assertIn('class="ri-settings-3-line"', html)
        self.assertIn('class="ri-global-line"', html)

        # 3. Bottom pinned Settings gear button & Unified Settings Popup Modal
        self.assertIn('id="btnOpenSettingsModal"', html)
        self.assertIn('id="settingsModalOverlay"', html)
        for fn in ("openSettingsModal", "closeSettingsModal", "switchSettingsPane", "initSettingsModalLayout"):
            self.assertIn(f"function {fn}(", html)
        for pane in ("sm-pane-models", "sm-pane-profiles", "sm-pane-bots", "sm-pane-mcp", "sm-pane-tunnel", "sm-pane-autostart", "sm-pane-security", "sm-pane-update"):
            self.assertIn(f'id="{pane}"', html)


    def test_v93_zero_horizontal_scroll_modal_wheel_fix_and_toggle_switches(self):
        """v93: Eliminate horizontal scrollbars, fix Settings Modal mouse-wheel scrolling, align 40px buttons/inputs, and style modern toggle switches."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        css = _read_theme_css()
        for token in (
            "overflow-x: hidden !important;",
            "#settingsModalOverlay .page-scroll",
            "overscroll-behavior: contain;",
            '#settingsModalOverlay input[type="checkbox"]',
            ".sm-content .btn-sm",
        ):
            self.assertIn(token, css)


    def test_v96_smooth_transitions_aligned_dropdown_and_smart_sync(self):
        """v96: Smooth open/close modal & dropdown transitions, pill-aligned dropdowns, default cursor on tooltips, and live ngrok field visibility sync."""
        from src.web.server import SERVER_VERSION

        self.assertEqual(SERVER_VERSION, "v1.0.0-alpha")
        root = Path(__file__).resolve().parent.parent
        css = _read_theme_css()
        self.assertNotIn("cursor: help;", css)
        self.assertIn("@keyframes v96PaneGlide", css)
        self.assertIn("@keyframes v96DropIn", css)
        html = _read_web_bundle()
        self.assertIn("trigger.closest('.center-session-pill')", html)
        self.assertIn("window.syncSmartFormVisibility();", html)


    def test_v105_concept_topic_and_decision_tags_prevent_concept_blending(self) -> None:
        """v105: Distinct similar concepts carry explicit topic + decision tags (adopted/rejected/idea_only/active) in DB, Prompt, and UI."""
        from src.memory.memory_pyramid import MemoryPyramidManager

        with tempfile.TemporaryDirectory() as tmp:
            pyr = MemoryPyramidManager(Path(tmp) / "prisma_sessions.db")
            sid = "sess_concept_sep"
            n_rej = pyr.ai_close_episode(
                sid, "prisma", "ลองคิดระบบต้นไม้ L1 ถึง L100000 แต่สรุปซ้อนลึกเกินไปจนข้อมูลเพี้ยน",
                ["memory", "tree"], status="done", start_msg_idx=1, end_msg_idx=10,
                topic="แนวคิด A: ต้นไม้ L∞", decision="rejected",
            )
            n_adopt = pyr.ai_close_episode(
                sid, "prisma", "เลือกใช้พีระมิด 5 ชั้น L0-L4 พร้อมหมุด Anchor และคีย์เวิร์ด",
                ["memory", "pyramid"], status="done", start_msg_idx=11, end_msg_idx=20,
                topic="แนวคิด B: พีระมิด 5 ชั้น", decision="adopted",
            )
            self.assertEqual(n_rej["decision"], "rejected")
            self.assertEqual(n_adopt["decision"], "adopted")
            block = pyr.render_prompt_memory_block(sid, latest_user_query="pyramid")
            self.assertIn("แนวคิด A: ต้นไม้ L∞", block)
            self.assertIn("ปัดตก/ห้ามนำมาปน", block)
            self.assertIn("แนวคิด B: พีระมิด 5 ชั้น", block)
            self.assertIn("เลือกใช้จริง", block)


    def test_v114_async_web_image_vision_payload_preserved_and_placeholder_clean(self) -> None:
        """v114: Verify async Web chat preserves & re-hydrates image base64 payloads for Vision LLM (never blind after SQLite reload), and textarea placeholder has no raw HTML."""
        import base64
        import time as _time
        from src.llm_client import LLMResponse
        from src.web.server import WebAppContext

        captured_msgs: list[list[dict]] = []

        class _VisionCaptureLLM:
            def chat(self, model, messages, tools=None):
                captured_msgs.append(list(messages))
                return LLMResponse(content="เห็นภาพแล้วครับ!", tool_calls=[])

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            ctx = WebAppContext(
                workspace_root=ws,
                profiles_dir=Path(__file__).resolve().parent.parent / "profiles",
                skills_dir=Path(__file__).resolve().parent.parent / "skills",
                config_path=Path(__file__).resolve().parent.parent / "config.yaml",
                llm_client=_VisionCaptureLLM(),
            )
            ctx.orchestrator.get_profile_llm_client = lambda pid=None: _VisionCaptureLLM()
            tiny_png_b64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 32).decode("ascii")
            job = ctx.start_async_chat(
                message="ภาพนี้คืออะไร",
                attachments=[{"name": "pasted_3.png", "mime_type": "image/png", "content_base64": tiny_png_b64}],
            )
            jrec = job.get("job") if isinstance(job.get("job"), dict) else job
            for _ in range(50):
                if jrec.get("status") in ("done", "error") or captured_msgs:
                    break
                _time.sleep(0.05)
            self.assertTrue(captured_msgs, "LLM should have been called")
            user_msgs = [m for m in captured_msgs[-1] if m.get("role") == "user"]
            self.assertTrue(user_msgs)
            self.assertTrue(user_msgs[-1].get("images"), "Vision image payload MUST reach the LLM on async Web chat!")
            self.assertEqual(user_msgs[-1]["images"][0]["data"], tiny_png_b64)

            idx_src = _read_web_bundle()
            self.assertNotIn("input.placeholder = '<i class=", idx_src)


    def test_v138_v1beta_setup_no_1007_and_close_diagnostics(self) -> None:
        """v138: Verify v1beta setup omits v1alpha-only behavior/googleSearch-mix fields that trigger WebSocket 1007 and reports ws.onclose errors clearly."""
        html = _read_web_bundle()
        self.assertIn("ws.onclose = (ev) =>", html)
        self.assertIn("สายหลุด (${ev.code})", html)
        self.assertIn("t && t.functionDeclarations", html)


    def test_v144_unified_sse_events_stream_and_flutter_app(self):
        """v144 (Core API Phase 3 + 4): Verify Unified SSE /api/v1/events/stream and Flutter mobile_flutter project files."""
        import json
        import threading
        import urllib.request
        from src.web.server import create_server, SERVER_VERSION

        root = Path(__file__).resolve().parent.parent
        mob_dir = root / "mobile_flutter"
        for rel in [
            "pubspec.yaml",
            "README.md",
            "lib/main.dart",
            "lib/models/prisma_models.dart",
            "lib/services/prisma_api_client.dart",
            "lib/screens/settings_screen.dart",
            "lib/screens/chat_screen.dart",
            "lib/screens/voice_screen.dart",
        ]:
            self.assertTrue((mob_dir / rel).is_file(), f"Missing Flutter file: mobile_flutter/{rel}")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            cfg_p = Path(tmp) / "config.yaml"
            cfg_p.write_text("default_provider: gemini_native\n", encoding="utf-8")
            server, ctx = create_server(ws, cfg_p, host="127.0.0.1", port=0, api_only=True)
            ctx.core_api.update_config({"require_auth_all": True})
            created = ctx.core_api.create_key("Flutter Test", scopes=["read", "chat", "voice"])
            api_key = created["key"]
            port = server.server_address[1]
            th = threading.Thread(target=server.serve_forever, daemon=True)
            th.start()
            try:
                # Query-param api_key auth for SSE /api/v1/events/stream?once=1
                url = f"http://127.0.0.1:{port}/api/v1/events/stream?once=1&api_key={api_key}"
                with urllib.request.urlopen(url, timeout=5) as r:
                    self.assertEqual(r.status, 200)
                    ctype = r.headers.get("Content-Type", "")
                    self.assertIn("text/event-stream", ctype)
                    raw = r.read().decode("utf-8")
                    self.assertIn("event: ", raw)
                    self.assertIn("data: ", raw)
                    data_line = next(ln[5:].strip() for ln in raw.splitlines() if ln.startswith("data:"))
                    ev = json.loads(data_line)
                    self.assertEqual(ev["server_version"], SERVER_VERSION)
                    self.assertIn("execution", ev)
                    self.assertIn("voice_jobs", ev)
                    self.assertIn("pending_approvals", ev)
                    self.assertIn("running_sessions", ev)
            finally:
                server.shutdown()
                ctx.shutdown()
                server.server_close()


    def test_v162_global_transitions_and_font_icons_only(self):
        """v162: Verify global smooth CSS transitions/animations across menus/modals/tabs and uniform RemixIcon font icons replacing UI emojis."""
        html = _read_web_bundle()
        self.assertIn("PRISMA v168: GLOBAL SMOOTH UI TRANSITIONS", html)
        self.assertIn("@keyframes prismaFadeSlideUp", html)
        self.assertIn('<i class="ri-mic-2-line"></i> โหมดเสียง', html)
        self.assertIn('<i class="ri-slideshow-3-line"></i> พรีเซนต์', html)
        self.assertIn('<i class="ri-settings-3-line"></i>', html)
        self.assertIn('<i class="ri-volume-up-line"></i>', html)
        self.assertIn('<i class="ri-chat-3-line"></i>', html)


    def test_v198_modular_frontend_and_backend_context(self):
        """v198: Verify index.html is cleanly split into external CSS/JS modules and WebAppContext is cleanly extracted to src/web/context.py."""
        idx_lines = Path("src/web/static/index.html").read_text(encoding="utf-8").splitlines()
        self.assertLess(len(idx_lines), 2500, "index.html should stay modular (< 2500 lines)")
        for asset in ("src/web/static/css/prisma-base.css", "src/web/static/js/prisma-core.js", "src/web/static/js/engine/voice-live-engine.js", "src/web/static/js/components/settings-modal.js"):
            self.assertTrue(Path(asset).is_file(), f"Missing modular asset: {asset}")
        from src.web.context import WebAppContext
        from src.web.server import WebAppContext as ReexportedCtx
        self.assertIs(WebAppContext, ReexportedCtx)


    def test_v193_bell_popover_history_only_and_notification_settings_in_modal(self):
        """v193: Verify topbar bell popover shows Notification History only (with Settings shortcut) and Notification toggles live inside Settings modal."""
        html = _read_web_bundle()
        pop_start = html.find('id="prismaNotifyPop"')
        pop_end = html.find('id="btnToggle3DMap"', pop_start)
        pop_html = html[pop_start:pop_end]
        self.assertIn("ประวัติการแจ้งเตือน", pop_html)
        self.assertNotIn('id="chkPrismaOsNoti"', pop_html)
        self.assertIn('id="settingsNotificationCard"', html)
        self.assertGreater(html.find('id="chkPrismaOsNoti"'), html.find('id="settingsNotificationCard"'))


    def test_v190_flat_borderless_pure_icon_composer_buttons(self):
        """v190: Verify #btnPolishPrompt and #sendBtn are flat, borderless, shadowless pure-icon buttons with accent-colored Send icon."""
        css = _read_theme_css()
        self.assertIn("v190: Flat Borderless Pure-Icon Composer Actions", css)
        self.assertIn("background: transparent !important;", css)
        self.assertIn("box-shadow: none !important;", css)
        self.assertIn("#sendBtn.btn-amber", css)


    def test_v187_matching_polish_send_buttons_and_clean_mobile_settings_scope_row(self):
        """v187: Verify #btnPolishPrompt and #sendBtn share identical mobile/desktop dimensions and mobile .sm-header wraps #smScopeMount cleanly onto row 2 without overflow."""
        css = _read_theme_css()
        self.assertIn("#btnPolishPrompt,\n  #sendBtn {", css)
        self.assertIn("order: 0 !important;", css)
        self.assertIn("#smScopeMount:empty {", css)

