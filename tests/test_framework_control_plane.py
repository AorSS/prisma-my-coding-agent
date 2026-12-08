from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.framework import EventBus, LifecycleManager, ModuleRegistry, ModuleSpec, PrismaFramework, ServiceContainer
from src.web.context import WebAppContext
from tests._test_helpers import FakeLLMClient


class TestPrismaFrameworkControlPlane(unittest.TestCase):
    def test_container_event_bus_lifecycle_and_modules(self):
        fw = PrismaFramework(app_name="prisma-test", version="v238")
        fw.register_builtin_modules()

        # DI Container (singleton + lazy factory)
        fw.container.register("db", {"connected": True})
        fw.container.register_factory("lazy_svc", lambda: {"lazy": 42})
        self.assertEqual(fw.container.resolve("db")["connected"], True)
        self.assertEqual(fw.container.resolve("lazy_svc")["lazy"], 42)
        self.assertIn("db", fw.container.list_services())

        # EventBus pub/sub
        received = []
        unsub = fw.events.subscribe("order.created", lambda t, p: received.append((t, p)))
        fw.events.publish("order.created", {"id": "ord_1"})
        unsub()
        fw.events.publish("order.created", {"id": "ord_2"})
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0][1]["id"], "ord_1")

        # LifecycleManager start/health/stop
        state = {"started": False, "stopped": False}
        fw.lifecycle.register_service(
            "demo_worker",
            category="worker",
            start_fn=lambda: state.__setitem__("started", True),
            stop_fn=lambda: state.__setitem__("stopped", True),
            health_fn=lambda: state["started"] and not state["stopped"],
        )
        fw.lifecycle.start_all()
        self.assertTrue(state["started"])
        snap = fw.snapshot()
        self.assertTrue(snap["ok"])
        self.assertGreaterEqual(len(snap["modules"]), 8)
        fw.lifecycle.stop_all()
        self.assertTrue(state["stopped"])

    def test_webapp_context_wires_live_framework_control_plane(self):
        root = Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as td:
            ctx = WebAppContext(
                workspace_root=Path(td),
                config_path=root / "config.yaml",
                profiles_dir=root / "profiles",
                skills_dir=root / "skills",
                llm_client=FakeLLMClient([]),
            )
            try:
                snap = ctx.framework.snapshot()
                self.assertTrue(snap["ok"])
                for svc in ("orchestrator", "session_manager", "bot_bridge", "tunnel_manager", "cloud_updater"):
                    self.assertIn(svc, snap["services"])
                self.assertTrue(any(m["name"] == "agents" for m in snap["modules"]))
            finally:
                ctx.shutdown()
