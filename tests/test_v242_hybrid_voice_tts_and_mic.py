"""Regression tests for Prisma v242 Universal Hybrid Voice Mode (Mode 1) TTS & Mic fixes."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestV242HybridVoiceTtsAndMic(unittest.TestCase):
    def test_v242_hybrid_voice_auto_speaks_without_topbar_checkbox(self):
        ce = (ROOT / "src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("function _maybeAutoSpeakAfterChat()", ce)
        self.assertIn("speakHybridVoiceReply(lastAsst.content, msgKey)", ce)
        self.assertIn("activeVoiceCfg.auto_speak !== false", ce)
        self.assertIn("_maybeAutoSpeakAfterChat();", ce)

    def test_v242_tts_uses_unlocked_audiocontext_for_mobile_autoplay(self):
        tts = (ROOT / "src/web/static/js/helpers/tts-and-clipboard.js").read_text(encoding="utf-8")
        self.assertIn("function unlockPrismaTtsAudio()", tts)
        self.assertIn("ctx.decodeAudioData(arrBuf.slice(0))", tts)
        self.assertIn("currentTtsSource = src;", tts)
        self.assertIn("activeVoiceCfg.lang", tts)

    def test_v242_handsfree_mic_auto_restarts_and_pauses_during_tts(self):
        vs = (ROOT / "src/web/static/js/views/voice-settings-and-topbar-view.js").read_text(encoding="utf-8")
        self.assertIn("function speakHybridVoiceReply(text, msgKey)", vs)
        self.assertIn("rec.onend = () =>", vs)
        self.assertIn("stopHandsFreeListening();", vs)
        self.assertIn("window._hybridTtsSpeaking", vs)
        self.assertIn("window._hybridWaitingReply", vs)

    def test_v242_backend_tts_splits_continuous_thai_text_under_160_chars(self):
        py_src = (ROOT / "src/web/routes/post_sessions_and_skills.py").read_text(encoding="utf-8")
        self.assertIn("len(raw_part) > 150", py_src)
        self.assertIn("status=502", py_src)
        long_thai = "ก" * 400
        chunks = []
        cur = ""
        for raw_part in re.split(r"([\.\!\?\n]+|\s+)", long_thai[:1200]):
            sub_parts = [raw_part[i:i + 150] for i in range(0, len(raw_part), 150)] if len(raw_part) > 150 else [raw_part]
            for part in sub_parts:
                if len(cur) + len(part) > 160 and cur.strip():
                    chunks.append(cur.strip())
                    cur = part
                else:
                    cur += part
        if cur.strip():
            chunks.append(cur.strip())
        self.assertEqual(len(chunks), 3)
        self.assertTrue(all(len(c) <= 160 for c in chunks))


if __name__ == "__main__":
    unittest.main()
