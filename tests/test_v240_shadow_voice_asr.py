"""Tests for Prisma v240: Background Shadow Voice Transcriber (Accurate Thai/English PCM WAV -> Text)."""

from __future__ import annotations

import base64
import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.memory.voice_transcriber import (
    _clean_transcript,
    looks_like_garbled_asr,
    transcribe_wav_base64_with_gemini,
)


class TestV240ShadowVoiceASR(unittest.TestCase):
    def test_looks_like_garbled_asr_detects_aaa_and_foreign_scripts(self) -> None:
        self.assertTrue(looks_like_garbled_asr("Aaa ?", lang="th-TH"))
        self.assertTrue(looks_like_garbled_asr(""))
        self.assertTrue(looks_like_garbled_asr("aaa"))
        self.assertTrue(looks_like_garbled_asr("مرحبا بالعالم"))
        self.assertTrue(looks_like_garbled_asr("नमस्ते"))
        self.assertTrue(looks_like_garbled_asr("Si?", lang="th-TH"))
        self.assertFalse(looks_like_garbled_asr("สั่งให้แอปควบคุมระดับเสียงได้ไหม"))
        self.assertFalse(looks_like_garbled_asr("ช่วยเช็กไฟล์ในโปรเจกต์ให้หน่อย"))
        self.assertFalse(looks_like_garbled_asr("Please check the server configuration file", lang="en-US"))

    def test_clean_transcript_strips_quotes_and_silence_tags(self) -> None:
        self.assertEqual(_clean_transcript('"สวัสดีครับ"'), "สวัสดีครับ")
        self.assertEqual(_clean_transcript("```text\nทดสอบเสียง\n```"), "ทดสอบเสียง")
        self.assertEqual(_clean_transcript("[silence]"), "")
        self.assertEqual(_clean_transcript("(silence)"), "")

    def test_transcribe_wav_base64_with_gemini_mocked_ok(self) -> None:
        fake_wav = base64.b64encode(b"RIFF\x24\x00\x00\x00WAVEfmt ").decode("ascii")
        fake_resp_body = json.dumps({
            "candidates": [{
                "content": {
                    "parts": [{"text": "สั่งให้แอปควบคุมระดับเสียงหรือปิดเสียงของเครื่องได้ไหม"}]
                }
            }]
        }).encode("utf-8")

        mock_resp = MagicMock()
        mock_resp.read.return_value = fake_resp_body
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        with patch("urllib.request.urlopen", return_value=mock_resp) as m_open:
            out = transcribe_wav_base64_with_gemini(fake_wav, api_key="test-key", lang="th-TH")
            self.assertEqual(out, "สั่งให้แอปควบคุมระดับเสียงหรือปิดเสียงของเครื่องได้ไหม")
            self.assertEqual(m_open.call_count, 1)

    def test_frontend_pcm_wav_encoder_and_quick_settings_wired(self) -> None:
        root = Path(__file__).resolve().parent.parent
        pcm_js = (root / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        rooms_js = (root / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        vstage_html = (root / "src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        qctrl_js = (root / "src/web/static/js/engine/voice-quick-controls.js").read_text(encoding="utf-8")

        self.assertIn("_encodePcm16ChunksToWavBase64", pcm_js)
        self.assertIn("user_audio_wav_b64", pcm_js)
        self.assertIn("prisma_voice_shadow_asr", pcm_js)
        self.assertIn("turnPcmChunks", rooms_js)
        self.assertIn("vqsShadowAsr", vstage_html)
        self.assertIn("vqsShadowAsr", qctrl_js)


if __name__ == "__main__":
    unittest.main()
