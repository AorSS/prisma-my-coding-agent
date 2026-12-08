"""Regression tests for Prisma v248 Voice Transcriber & Normal-Chat Isolation fixes."""
from pathlib import Path
import unittest

from src.memory.voice_transcriber import _clean_transcript


ROOT = Path(__file__).resolve().parents[1]


class TestV248VoiceAsrIsolation(unittest.TestCase):
    def test_v248_voice_turn_emits_voice_synced_not_chat_done(self):
        pru = (ROOT / "src/web/routes/post_rooms_and_updates.py").read_text(encoding="utf-8")
        ce = (ROOT / "src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn('ctx._notify_live_reload("voice_synced")', pru)
        self.assertNotIn('ctx._notify_live_reload("chat_done")', pru)
        self.assertIn("ex.reload_event === 'voice_synced'", ce)

    def test_v248_voice_overlay_chat_no_double_llm_send(self):
        vqc = (ROOT / "src/web/static/js/engine/voice-quick-controls.js").read_text(encoding="utf-8")
        self.assertNotIn("[ROOM_TEXT_MESSAGE]", vqc)
        self.assertIn("prismaLiveEngine.ws.send(JSON.stringify({ realtimeInput: { text } }))", vqc)

    def test_v248_transcriber_json_mode_and_assistant_reply_guard(self):
        vt = (ROOT / "src/memory/voice_transcriber.py").read_text(encoding="utf-8")
        self.assertIn('"responseMimeType": "application/json"', vt)
        self.assertIn("TRANSCRIBE_SYSTEM_INSTRUCTION", vt)
        self.assertEqual(_clean_transcript('{"transcript": "ช่วยเช็กอากาศวันนี้หน่อย"}'), "ช่วยเช็กอากาศวันนี้หน่อย")
        self.assertEqual(_clean_transcript('{"transcript": ""}'), "")
        self.assertEqual(
            _clean_transcript("สวัสดีครับ มีอะไรให้ผมช่วยดูแลวันนี้ไหมครับ บอกมาได้เลยครับผมพร้อมช่วยเสมอ"),
            "",
        )


if __name__ == "__main__":
    unittest.main()
