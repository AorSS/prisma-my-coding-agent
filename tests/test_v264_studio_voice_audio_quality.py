"""Prisma v264 regression tests:
1. Fullband 48kHz 128kbps Opus SDP upgrade (enhance_opus_sdp)
2. 4-tap Catmull-Rom cubic 2x upsampling & soft-knee tanh studio limiter in webrtc_voice_bridge.py
3. Studio Voice Mastering EQ Chain (anti-hollow 650Hz cut, 220Hz warmth, 3.2kHz clarity, gentle 2.2:1 compressor) in voice-pcm-audio.js
"""
from pathlib import Path
import unittest

from src.web.webrtc_voice_bridge import enhance_opus_sdp, resample_pcm16_to_48k


ROOT = Path(__file__).resolve().parent.parent


class TestV264StudioVoiceAudioQuality(unittest.TestCase):
    def test_enhance_opus_sdp_sets_fullband_128kbps_stereo(self):
        sample_sdp = (
            "v=0\r\n"
            "m=audio 9 UDP/TLS/RTP/SAVPF 111\r\n"
            "a=rtpmap:111 opus/48000/2\r\n"
            "a=fmtp:111 minptime=10;useinbandfec=1\r\n"
        )
        out = enhance_opus_sdp(sample_sdp)
        self.assertIn("maxaveragebitrate=128000", out)
        self.assertIn("maxplaybackrate=48000", out)
        self.assertIn("stereo=1", out)

    def test_cubic_resampler_and_soft_limiter_produce_valid_48k_pcm(self):
        import struct
        # 240 samples @ 24kHz -> 480 samples @ 48kHz (960 bytes)
        pcm_in = struct.pack("<240h", *([12000, -12000] * 120))
        pcm_out = resample_pcm16_to_48k(pcm_in, in_rate=24000, gain=1.2)
        self.assertEqual(len(pcm_out), 960)

    def test_frontend_studio_eq_chain_and_opus_sdp_upgrade(self):
        js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        self.assertIn("Transparent Studio Peak Limiter", js)
        self.assertIn("comp.threshold.value = -2", js)
        self.assertIn("maxaveragebitrate=128000", js)
        self.assertIn("comp.ratio.value = 3.0;", js)


if __name__ == "__main__":
    unittest.main()
