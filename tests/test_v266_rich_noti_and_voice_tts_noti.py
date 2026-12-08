"""Tests for Prisma v266: Rich Android/Chrome Notification Details & AI Voice Notification TTS."""

from __future__ import annotations

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parent.parent


class TestV266RichNotiAndVoiceTtsNoti(unittest.TestCase):
    def test_rich_os_notification_payload_and_no_background_self_kill(self) -> None:
        js = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        # Must include rich Android/Chrome fields: icon, badge, timestamp, vibrate, actions, and real reply preview
        self.assertIn("function _buildRichOsNotiOptions(", js)
        self.assertIn("icon: '/icon-192.png'", js)
        self.assertIn("badge: '/icon-192.png'", js)
        self.assertIn("timestamp: Date.now()", js)
        self.assertIn("function _resolveSessionReplyPreview(", js)
        # Must NOT close OS notifications while app is hidden in background
        self.assertIn("!document.hidden && document.hasFocus()", js)

    def test_ai_voice_notification_tts_and_settings_ui_wired(self) -> None:
        js = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        html = (ROOT / "src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn("function _speakPrismaNotification(", js)
        self.assertIn("function _buildPrismaNotiVoiceText(", js)
        self.assertIn("function togglePrismaNotiVoice(", js)
        self.assertIn("function testPrismaNotification(", js)
        self.assertIn("prefer_ai_voice: true", js)
        self.assertIn('id="chkPrismaNotiVoice"', html)
        self.assertIn('id="inpPrismaNotiVoiceTpl"', html)
        self.assertIn('onclick="testPrismaNotification()"', html)


    def test_v267_persistent_unlocked_audio_and_chat_done_voice_trigger(self) -> None:
        js = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        ce = (ROOT / "src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("function _ensurePrismaNotiAudioUnlocked()", js)
        self.assertIn("ctx_resume_timeout", js)
        self.assertIn("forceVoice: mode === 'ai'", js)
        self.assertIn("window._lastNotiSpokenKey", ce)

    def test_v268_gemini_live_one_shot_voice_notification_synthesizer(self) -> None:
        js = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertIn("function _pcm16ChunksToWavBlob(", js)
        self.assertIn("async function _getNotiGeminiLiveSession(", js)
        self.assertIn("function _synthGeminiLiveNotificationWav(", js)
        self.assertIn("prebuiltVoiceConfig: { voiceName }", js)
        self.assertIn("let resLive = await _synthGeminiLiveNotificationWav(", js)
        self.assertIn("window.invalidatePrismaNotiVoiceCache", js)

if __name__ == "__main__":
    unittest.main()
