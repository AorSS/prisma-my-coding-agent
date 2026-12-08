"""Modular tests for Multi-Platform architecture & Internationalization (i18n)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.channels.base import BaseChannelAdapter, CanonicalMessage, ChannelAdapterRegistry
from src.i18n import I18nManager
from src.observability import JsonLogFormatter, MetricsRegistry
from src.storage import LocalDiskStorage
from src.web.device_auth import DeviceAuthManager
from src.web.platform_sync import IdempotencyStore, PushNotificationDispatcher, RealtimeEventBus

ROOT = Path(__file__).resolve().parent.parent


class _DummyAdapter(BaseChannelAdapter):
    channel_name = "discord"

    def parse_incoming(self, raw_payload):
        return CanonicalMessage(
            channel="discord",
            chat_id=str(raw_payload.get("channel_id", "")),
            sender_id=str(raw_payload.get("user_id", "")),
            text=str(raw_payload.get("content", "")),
        )

    def send_reply(self, chat_id, text, **options):
        return {"ok": True, "chat_id": chat_id, "text": text}


class TestMultiPlatformAndI18n(unittest.TestCase):
    """Verify i18n, Multi-Device JWT, Delta Sync, Idempotency, Push, Channel/Storage Adapters, Metrics & SDK codegen."""

    def test_i18n_multi_language_negotiation_and_rtl(self) -> None:
        i18n = I18nManager()
        codes = {loc["code"] for loc in i18n.list_locales()}
        for expected in ("th", "en", "ja", "zh"):
            self.assertIn(expected, codes)

        self.assertEqual(i18n.negotiate_accept_language("ja-JP,ja;q=0.9,en;q=0.8"), "ja")
        self.assertEqual(i18n.negotiate_accept_language("en-US,en;q=0.9"), "en")
        self.assertEqual(i18n.negotiate_accept_language("fr-FR;q=0.9,zh;q=0.7"), "fr")
        self.assertEqual(i18n.negotiate_accept_language("it-IT;q=0.9,zh;q=0.7"), "zh")
        self.assertEqual(i18n.translate("nav.settings", "en"), "Settings")
        self.assertEqual(i18n.translate("nav.settings", "ja"), "設定")
        self.assertEqual(i18n.translate("nav.settings", "th"), "ตั้งค่า")
        self.assertTrue(i18n.is_valid_locale_code("en-US"))
        self.assertFalse(i18n.is_valid_locale_code("../etc"))

    def test_multi_device_jwt_refresh_rotation_and_revocation(self) -> None:
        mgr = DeviceAuthManager(secret_key="test-jwt-secret", access_ttl_seconds=300)
        issued = mgr.issue_device_tokens(device_name="iPhone 16", platform="ios", user="admin")
        self.assertTrue(issued["ok"])
        dev_id = issued["device_id"]

        claims = mgr.decode_jwt(issued["access_token"])
        self.assertIsNotNone(claims)
        self.assertEqual(claims["dev"], dev_id)
        self.assertEqual(claims["plat"], "ios")

        # Rotate refresh token (old refresh token becomes invalid)
        rotated = mgr.rotate_refresh_token(issued["refresh_token"])
        self.assertIsNotNone(rotated)
        self.assertIsNone(mgr.rotate_refresh_token(issued["refresh_token"]))

        # Revoke device invalidates its access token immediately
        self.assertTrue(mgr.revoke_device(dev_id))
        self.assertIsNone(mgr.decode_jwt(rotated["access_token"]))

    def test_idempotency_delta_sync_replay_and_push_dispatcher(self) -> None:
        idem = IdempotencyStore(ttl_seconds=60.0)
        self.assertEqual(idem.get("k1"), (False, None))
        idem.set("k1", {"msg_id": 99})
        self.assertEqual(idem.get("k1"), (True, {"msg_id": 99}))

        bus = RealtimeEventBus(max_history=50)
        ev1 = bus.publish("chat.message", {"text": "hello"})
        ev2 = bus.publish("chat.message", {"text": "world"})
        self.assertEqual(ev1.seq, 1)
        self.assertEqual(ev2.seq, 2)
        replayed = bus.replay_since(1)
        self.assertEqual(len(replayed), 1)
        self.assertEqual(replayed[0]["payload"]["text"], "world")

        push = PushNotificationDispatcher()
        sent = []
        push.register_provider("fcm", lambda tok, title, body, data: sent.append((tok, title)) or True)
        res = push.dispatch(platform="fcm", push_token="tok_abc", title="Prisma", body="Done")
        self.assertTrue(res["ok"])
        self.assertEqual(sent, [("tok_abc", "Prisma")])
        self.assertFalse(push.dispatch(platform="apns", push_token="x", title="t", body="b")["ok"])

    def test_channel_adapter_storage_adapter_metrics_and_sdk_codegen(self) -> None:
        reg = ChannelAdapterRegistry()
        reg.register(_DummyAdapter())
        self.assertEqual(reg.list_channels(), ["discord"])
        msg = reg.get("discord").parse_incoming({"channel_id": "c1", "user_id": "u1", "content": "hi"})
        self.assertEqual(msg.text, "hi")

        with tempfile.TemporaryDirectory() as tmp:
            store = LocalDiskStorage(Path(tmp))
            key = store.save_bytes("avatars", "user 1.png", b"PNGDATA")
            self.assertTrue(store.exists(key))
            self.assertEqual(store.read_bytes(key), b"PNGDATA")
            with self.assertRaises(ValueError):
                store.read_bytes("../../etc/passwd")

        metrics = MetricsRegistry()
        metrics.inc("http.requests", 3)
        metrics.observe_ms("http.latency", 12.5)
        prom = metrics.render_prometheus()
        self.assertIn("prisma_http_requests_total 3", prom)
        self.assertIn("prisma_http_latency_duration_ms_count 1", prom)
        self.assertIsNotNone(JsonLogFormatter())

        from scripts.generate_sdk import generate_all_sdks

        outs = generate_all_sdks(ROOT)
        self.assertTrue(outs["typescript"].exists())
        self.assertTrue(outs["dart"].exists())
