"""Tests for Prisma v304: 3D Voice Visualizer projection fix, mobile voice overflow fixes, simplified Quick Voice Settings, and README model scope."""

from __future__ import annotations

import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestV304VoiceVizMobileAndQuickSettings(unittest.TestCase):
    def test_readme_discloses_exact_tested_models_and_translator_caveat(self) -> None:
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("gemini-3.5-flash-lite", readme)
        self.assertIn("gemini-3.8-live", readme)
        self.assertIn("cannot guarantee", readme)

    def test_3d_voice_visualizers_use_normalized_unit_coords_without_singularity(self) -> None:
        orb_js = (PROJECT_ROOT / "src/web/static/js/components/voice-viz-orb-beam.js").read_text(encoding="utf-8")
        cw_js = (PROJECT_ROOT / "src/web/static/js/components/voice-viz-crystal-wave.js").read_text(encoding="utf-8")
        self.assertNotIn("Math.cos(a) * rr, 0, Math.sin(a) * rr", orb_js)
        self.assertNotIn("Math.cos(a) * rr, 0, Math.sin(a) * rr", cw_js)
        self.assertNotIn("Math.cos(a) * rr, zWave, Math.sin(a) * rr", cw_js)
        self.assertIn("_proj3DPt(Math.cos(a), 0, Math.sin(a)", orb_js)
        self.assertIn("_proj3DPt(Math.cos(a), 0, Math.sin(a)", cw_js)
        self.assertIn("_proj3DPt(Math.cos(a), zWave / Math.max(1, rr), Math.sin(a)", cw_js)

    def test_mobile_voice_topbar_and_send_pill_prevent_overflow(self) -> None:
        vc_css = (PROJECT_ROOT / "src/web/static/css/base/voice-and-stage/voice-controls-and-stage.css").read_text(encoding="utf-8")
        mf_css = (PROJECT_ROOT / "src/web/static/css/theme/mobile-first-app.css").read_text(encoding="utf-8")
        self.assertIn("max-width: calc(100% - 114px)", vc_css)
        self.assertIn("text-overflow: ellipsis !important;", vc_css)
        self.assertIn("flex: 1 1 0% !important;", mf_css)
        self.assertIn("overflow: hidden !important;", mf_css)

    def test_quick_voice_settings_uses_collapsible_advanced_accordion(self) -> None:
        html = (PROJECT_ROOT / "src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn('<details id="vqsAdvancedDetails" class="vqs-advanced">', html)
        self.assertNotIn('<details id="vqsAdvancedDetails" class="vqs-advanced" open', html)
        for cid in ("vqsVoiceName", "vqsVoiceLang", "vqsVizStyle", "vqsSpeakerBoost", "vqsWebRtcAec3", "vqsAecAutoBtn", "vqsAecAiDelay"):
            self.assertIn(f'id="{cid}"', html)
