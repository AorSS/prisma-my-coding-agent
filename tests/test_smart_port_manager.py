"""Tests for Smart Port Auto-Resolution & Persistence (src/port_manager.py)."""

from __future__ import annotations

import shutil
import socket
import tempfile
import unittest
from pathlib import Path

from src import port_manager as pm
from src.web.server import ReusableThreadingHTTPServer, create_server

ROOT = Path(__file__).resolve().parent.parent


class TestSmartPortManager(unittest.TestCase):
    def test_save_and_remember_ports_with_priority(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state_path = root / "workspace_memory" / "runtime_ports.json"
            pm.save_runtime_ports(root, web_port=9123, hub_port=9234, host="127.0.0.1", state_path=state_path)

            loaded = pm.load_saved_ports(root, state_path=state_path)
            self.assertEqual(loaded["web_port"], 9123)
            self.assertEqual(loaded["hub_port"], 9234)
            self.assertEqual(loaded["host"], "127.0.0.1")

            # Remembered port is preferred when explicit_port is None
            self.assertEqual(pm.get_preferred_port("web", project_root=root, state_path=state_path), 9123)
            self.assertEqual(pm.get_preferred_port("hub", project_root=root, state_path=state_path), 9234)
            # Explicit CLI port overrides remembered port
            self.assertEqual(pm.get_preferred_port("web", explicit_port=9555, project_root=root, state_path=state_path), 9555)

    def test_collision_fallback_sequential_and_ephemeral(self) -> None:
        # Hold a local port open to simulate a port collision
        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        busy_port = blocker.getsockname()[1]
        try:
            # 1. Sequential fallback skips busy_port
            free_p = pm.find_available_port("127.0.0.1", busy_port, scan_span=10)
            self.assertNotEqual(free_p, busy_port)
            self.assertTrue(1 <= free_p <= 65535)

            # 2. If entire sequential span is excluded, falls back to any OS ephemeral port
            excluded = set(range(busy_port, busy_port + 6))
            any_p = pm.find_available_port("127.0.0.1", busy_port, exclude_ports=excluded, scan_span=5)
            self.assertNotIn(any_p, excluded)
            self.assertTrue(1 <= any_p <= 65535)
        finally:
            blocker.close()

    def test_create_server_switches_port_on_collision_and_persists(self) -> None:
        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        busy_port = blocker.getsockname()[1]
        server = None
        try:
            with tempfile.TemporaryDirectory() as td:
                ws = Path(td)
                cfg = ws / "config.yaml"
                shutil.copy2(ROOT / "config.example.yaml", cfg)
                server, ctx = create_server(
                    ws,
                    cfg,
                    host="127.0.0.1",
                    port=busy_port,
                    api_only=True,
                    persist_port=True,
                )
                actual_port = server.server_address[1]
                self.assertNotEqual(actual_port, busy_port)
                self.assertEqual(ctx.server_port, actual_port)
                self.assertEqual(ctx.tunnel_manager.prisma_port, actual_port)
                self.assertEqual(ctx.autostart.web_port, actual_port)

                # Verify port was persisted in workspace_memory/runtime_ports.json
                saved = pm.load_saved_ports(state_path=ctx.orchestrator.memory_dir / "runtime_ports.json")
                self.assertEqual(saved["web_port"], actual_port)

                # Verify /api/health reports actual port
                health = ctx.core_api.get_health(ctx, "v1.0.0-alpha")
                self.assertEqual(health["port"], actual_port)
                server.server_close()
                ctx.shutdown()
                server = None
        finally:
            if server is not None:
                server.server_close()
            blocker.close()

    def test_bind_http_server_excludes_prisma_port_for_tunnel_hub(self) -> None:
        from http.server import BaseHTTPRequestHandler

        class _Noop(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        busy_port = blocker.getsockname()[1]
        prisma_port = busy_port + 1 if busy_port < 65535 else busy_port - 1
        try:
            srv, actual = pm.bind_http_server_with_fallback(
                ReusableThreadingHTTPServer,
                "127.0.0.1",
                busy_port,
                _Noop,
                exclude_ports={prisma_port},
                scan_span=10,
            )
            try:
                self.assertNotEqual(actual, busy_port)
                self.assertNotEqual(actual, prisma_port)
            finally:
                srv.server_close()
        finally:
            blocker.close()


    def test_multi_install_instance_distinction_and_config_yaml_sync(self) -> None:
        import threading
        server = None
        try:
            with tempfile.TemporaryDirectory() as td:
                ws = Path(td)
                cfg = ws / "config.yaml"
                shutil.copy2(ROOT / "config.example.yaml", cfg)
                self.assertTrue(pm.update_config_yaml_web_port(ws, 9199))
                self.assertIn("port: 9199", cfg.read_text(encoding="utf-8"))

                server, ctx = create_server(ws, cfg, host="127.0.0.1", port=0, api_only=True)
                actual_port = server.server_address[1]
                t = threading.Thread(target=server.serve_forever, daemon=True)
                t.start()
                try:
                    # Same project root -> recognized as same Prisma instance
                    self.assertTrue(pm.is_same_prisma_instance("127.0.0.1", actual_port, expected_root=ROOT))
                    # Different installation folder -> NOT same instance (forces new port!)
                    self.assertFalse(pm.is_same_prisma_instance("127.0.0.1", actual_port, expected_root=ws))
                finally:
                    server.shutdown()
                    server.server_close()
                    ctx.shutdown()
                    server = None
        finally:
            if server is not None:
                server.server_close()

    def test_room_project_prompt_md_tool_system_prompt_and_api(self) -> None:
        import json
        import threading
        import urllib.request
        from src.memory.room_prompt import read_room_prompt, write_room_prompt
        from src.tools.memory_tools import MemoryTools, set_memory_tool_context

        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            mem_dir = ws / "workspace_memory"
            mem_dir.mkdir(parents=True, exist_ok=True)
            mt = MemoryTools(mem_dir)
            prev = set_memory_tool_context("sess_alpha_01", "prisma")
            try:
                res_w = mt.manage_room_prompt(action="write", content="# Alpha Project\nUse FastAPI + TypeScript.")
                self.assertIn("OK: Saved room project prompt", res_w)
                res_a = mt.manage_room_prompt(action="append", content="## Style\nPrefer functional components.")
                self.assertIn("OK: Saved room project prompt", res_a)
                res_r = mt.manage_room_prompt(action="read")
                self.assertIn("Use FastAPI + TypeScript.", res_r)
                self.assertIn("Prefer functional components.", res_r)
            finally:
                set_memory_tool_context(*prev)

            # Verify live HTTP API GET/PUT /api/sessions/<sid>/prompt and System Prompt injection
            cfg = ws / "config.yaml"
            shutil.copy2(ROOT / "config.example.yaml", cfg)
            server, ctx = create_server(ws, cfg, host="127.0.0.1", port=0, api_only=True)
            actual_port = server.server_address[1]
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                sess = ctx.orchestrator.new_session(title="Project Beta", profile_id="prisma")
                sid = sess["id"]
                put_req = urllib.request.Request(
                    f"http://127.0.0.1:{actual_port}/api/sessions/{sid}/prompt",
                    data=json.dumps({"content": "# Project Beta\nStrict Rust async rules.", "mode": "replace"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="PUT",
                )
                with urllib.request.urlopen(put_req, timeout=5) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(payload["ok"])
                    self.assertIn("Strict Rust async rules.", payload["content"])

                with urllib.request.urlopen(f"http://127.0.0.1:{actual_port}/api/sessions/{sid}/prompt", timeout=5) as resp:
                    got = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(got["exists"])
                    self.assertIn("Project Beta", got["content"])

                sys_prompt = ctx.orchestrator.memory.load_system_prompt()
                self.assertIn("<ROOM_PROJECT_PROMPT", sys_prompt)
                self.assertIn("Strict Rust async rules.", sys_prompt)
                self.assertIn("manage_room_prompt", sys_prompt)
            finally:
                server.shutdown()
                server.server_close()
                ctx.shutdown()

        # Verify UI wiring (Composer bar next to attach, Chat History 3-dot kebab menu, and Mobile '+' sheet)
        topbar_html = (ROOT / "src/web/static/partials/topbar.html").read_text(encoding="utf-8")
        chat_stage_html = (ROOT / "src/web/static/partials/tab-chat-stage.html").read_text(encoding="utf-8")
        dialogs_js = (ROOT / "src/web/static/js/components/dialogs-and-menus.js").read_text(encoding="utf-8")
        mobile_js = (ROOT / "src/web/static/js/components/mobile-first-ux.js").read_text(encoding="utf-8")
        self.assertNotIn("openRoomPromptModal()", topbar_html)
        self.assertIn('id="btnRoomPrompt"', chat_stage_html)
        self.assertIn("openRoomPromptModal('${sid}')", dialogs_js)
        self.assertIn("window.openRoomPromptModal = openRoomPromptModal", dialogs_js)
        self.assertIn("mcsBtnRoomPrompt", mobile_js)

if __name__ == "__main__":
    unittest.main()
