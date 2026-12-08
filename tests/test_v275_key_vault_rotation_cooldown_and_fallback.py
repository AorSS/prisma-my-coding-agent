import os
import tempfile
import unittest
from pathlib import Path

from src.core.key_router import KeyRotationManager

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV275KeyVaultRotationCooldownAndFallback(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_key_vault_rotation_modes_cooldown_and_stats(self):
        with tempfile.TemporaryDirectory() as td:
            mgr = KeyRotationManager(Path(td) / "key_routing.json")
            mgr.configure_workspace(td)

            k1 = mgr.upsert_key({"name": "Gemini Key 1", "provider": "gemini_native", "api_key": "AIza-secret-111111"})
            k2 = mgr.upsert_key({"name": "Gemini Key 2", "provider": "gemini_native", "api_key": "AIza-secret-222222"})
            k3 = mgr.upsert_key({"name": "Gemini Key 3", "provider": "gemini_native", "api_key": "AIza-secret-333333"})
            ids = [k1["id"], k2["id"], k3["id"]]

            # Masked preview never leaks full key
            self.assertNotIn("111111", k1["key_preview"])

            # 1. Priority mode always starts at #1
            p_ord = [e["id"] for e in mgr.select_ordered_keys(ids, mode="priority", cursor_scope="t_prio")]
            self.assertEqual(p_ord, ids)

            # 2. Round-robin cycles 1 -> 2 -> 3
            rr1 = [e["id"] for e in mgr.select_ordered_keys(ids, mode="round_robin", cursor_scope="t_rr")]
            rr2 = [e["id"] for e in mgr.select_ordered_keys(ids, mode="round_robin", cursor_scope="t_rr")]
            rr3 = [e["id"] for e in mgr.select_ordered_keys(ids, mode="round_robin", cursor_scope="t_rr")]
            self.assertEqual(rr1[0], ids[0])
            self.assertEqual(rr2[0], ids[1])
            self.assertEqual(rr3[0], ids[2])

            # 3. Random mode returns all 3 ready keys
            rnd = [e["id"] for e in mgr.select_ordered_keys(ids, mode="random", cursor_scope="t_rnd")]
            self.assertEqual(sorted(rnd), sorted(ids))

            # 4. Cooldown on 429 skips key #1 automatically in priority mode
            rt = mgr.save_routing("prisma", {
                "rotation_mode": "priority",
                "cooldown_429_s": 45,
                "cooldown_5xx_s": 15,
                "primary_key_ids": ids,
                "fallbacks": [{"provider": "openai_responses", "model": "gpt-4.1-mini", "key_id": ""}],
                "voice_key_ids": [k1["id"], k2["id"]],
            })
            cd = mgr.record_error(k1["id"], "gemini_native:gemini-3.5-pro", RuntimeError("HTTP 429 rate limit exceeded"), rt)
            self.assertEqual(cd, 45)
            self.assertTrue(mgr.is_on_cooldown(k1["id"]))
            after_cd = [e["id"] for e in mgr.select_ordered_keys(ids, mode="priority", cursor_scope="t_prio")]
            self.assertEqual(after_cd[0], k2["id"])

            # Voice resolution also skips cooling k1 and picks k2
            vres = mgr.resolve_voice_credentials("prisma", "gemini_live", "gemini-4-live", "fallback-key")
            self.assertEqual(vres["key_id"], k2["id"])
            self.assertEqual(vres["api_key"], "AIza-secret-222222")

            # Stats + reset_cooldown
            mgr.record_success(k2["id"], "openai_responses:gpt-4.1-mini", is_fallback=True)
            stats = mgr.get_stats()
            self.assertEqual(stats["summary"]["cooling_keys"], 1)
            self.assertEqual(stats["summary"]["total_fallbacks"], 1)
            cleared = mgr.reset_cooldown()
            self.assertEqual(cleared, 1)
            self.assertFalse(mgr.is_on_cooldown(k1["id"]))

    def test_frontend_ui_wiring_toggle_presets_editable_saved_models_and_live_voice_models(self):
        mv_html = self._read("src/web/static/partials/settings/pane-models-voice.html")
        self.assertIn('id="kvVaultAcc"', mv_html)
        self.assertIn('id="kvFallbackAcc"', mv_html)
        self.assertIn('id="kvStatsAcc"', mv_html)
        self.assertIn('id="savedModelEditBanner"', mv_html)

        ou_html = self._read("src/web/static/partials/settings/pane-ops-updates.html")
        for vmodel in ("gemini-4-live", "gpt-realtime-2.1", "grok-voice-3.0", "qwen-3.5-omni-realtime"):
            self.assertIn(vmodel, ou_html)
        self.assertIn('id="kvVoiceAcc"', ou_html)

        sm_js = self._read("src/web/static/js/views/saved-models-and-quota-view.js")
        self.assertIn("function editSavedModelInCfg(", sm_js)
        self.assertIn("async function loadKeyVaultUI(", sm_js)
        self.assertIn("async function saveKeyRoutingSettings(", sm_js)

        ss_js = self._read("src/web/static/js/views/skills-studio-view.js")
        self.assertIn("window.cancelActivePreset", ss_js)

        md_js = self._read("src/web/static/js/views/messenger-dock-view.js")
        self.assertIn("cancelActivePreset", md_js)


if __name__ == "__main__":
    unittest.main()
