"""Regression tests for the 5 Voice Mode fixes (long-reply buffering, overlap guard, job conflict guard, clean Thai audio pipeline, and context-aware Shadow ASR)."""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.memory.voice_transcriber import (
    _DEFAULT_TRANSCRIBE_MODELS,
    resolve_gemini_api_key,
    transcribe_wav_base64_with_gemini,
)
from src.web.voice_jobs import VoiceJobManager


ROOT = Path(__file__).resolve().parent.parent


class TestVoiceFiveFixes(unittest.TestCase):
    def test_fix1_long_reply_buffer_and_sctp_pacing(self) -> None:
        br = (ROOT / "src/web/webrtc_voice_bridge.py").read_text(encoding="utf-8")
        self.assertIn("MAX_BUFFER_SECONDS = 300", br)

        pcm_js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        self.assertIn("_serverRtcSendQueue", pcm_js)
        self.assertIn("HIGH_WATER = 131072", pcm_js)
        self.assertIn("_drainServerRtc", pcm_js)

        rv_js = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("_serverRtcQueuedUntil", rv_js)

    def test_fix2_notification_center_no_overlap_with_live_voice(self) -> None:
        nc_js = (ROOT / "src/web/static/js/components/notification-center.js").read_text(encoding="utf-8")
        self.assertIn("prismaVoice.open", nc_js)
        self.assertIn("prismaLiveEngine.connected", nc_js)
        self.assertIn("_serverRtcQueuedUntil", nc_js)
        self.assertNotIn("prismaVoice.liveConnected && prismaVoice.isSpeaking", nc_js)

    def test_fix3_active_job_conflict_guard_and_room_prompt_inheritance(self) -> None:
        mgr = VoiceJobManager()
        rec = {
            "job_id": "vj_active1",
            "title": "Refactor auth module",
            "task": "Refactor auth module",
            "profile_id": "prisma",
            "session_id": "sess_bg_1",
            "parent_session_id": "sess_proj_1",
            "status": "running",
            "created_at": "2026-12-06T00:00:00+00:00",
            "updated_at": "2026-12-06T00:00:00+00:00",
            "summary": "",
            "error": "",
            "announced": False,
        }
        mgr._jobs.append(rec)
        mgr._by_id["vj_active1"] = rec

        dummy_ctx = SimpleNamespace(
            orchestrator=SimpleNamespace(active_profile="prisma"),
            get_session_controller=lambda _sid: None,
        )
        blocked = mgr.dispatch_job(
            dummy_ctx,
            title="Update login UI",
            task="Update login UI",
            profile_id="prisma",
            parent_session_id="sess_proj_1",
            allow_parallel=False,
        )
        self.assertFalse(blocked.get("ok"))
        self.assertTrue(blocked.get("busy"))
        self.assertEqual(blocked["active_jobs"][0]["job_id"], "vj_active1")

        creds = (ROOT / "src/agents/orchestrator_parts/voice_session_credentials.py").read_text(encoding="utf-8")
        self.assertIn("BACKGROUND JOB COORDINATION", creds)
        self.assertIn("check_voice_jobs", creds)

    def test_fix4_clean_thai_audio_pipeline_and_soft_language_lock(self) -> None:
        pcm_js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        self.assertIn("Math.cos", pcm_js)  # Hann-weighted anti-aliasing low-pass filter

        rv_js = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("_speechPreRoll", rv_js)
        self.assertNotIn("const cleanFrame = rawRms < 0.004", rv_js)

        creds = (ROOT / "src/agents/orchestrator_parts/voice_session_credentials.py").read_text(encoding="utf-8")
        self.assertIn("NEVER refuse", creds)

    def test_fix5_context_aware_shadow_asr_and_env_key_fallback(self) -> None:
        self.assertEqual(_DEFAULT_TRANSCRIBE_MODELS[0], "gemini-3.5-flash-lite")
        self.assertIn("context_hint", transcribe_wav_base64_with_gemini.__code__.co_varnames)

        post_routes = (ROOT / "src/web/routes/post_rooms_and_updates.py").read_text(encoding="utf-8")
        self.assertIn("context_hint=asr_context_hint", post_routes)

        dummy_orch = SimpleNamespace(config={"llm": {"providers": {}}}, voice_language="th-TH")
        with patch.dict(os.environ, {"GEMINI_API_KEY": "AIzaSyTestEnvFallbackKey123"}, clear=False):
            key, lang = resolve_gemini_api_key(dummy_orch, "prisma")
            self.assertEqual(key, "AIzaSyTestEnvFallbackKey123")
            self.assertEqual(lang, "en-US")



    def test_fix6_raw_mic_audioworklet_native_48k_shadow_and_truncated_json_asr(self) -> None:
        from src.memory.voice_transcriber import _clean_transcript
        # Must cleanly recover truncated JSON instead of leaking raw JSON syntax into chat
        self.assertEqual(_clean_transcript('{\n"transcript": "อื้ม แต่ไม่ได้ ไม่'), "อื้ม แต่ไม่ได้ ไม่")
        self.assertEqual(_clean_transcript('{"transcript": "หลอกคุยได้ทุกเรื่องเลยเหรอ"}'), "หลอกคุยได้ทุกเรื่องเลยเหรอ")

        vt_src = (ROOT / "src/memory/voice_transcriber.py").read_text(encoding="utf-8")
        self.assertIn('"maxOutputTokens": 4096', vt_src)
        self.assertIn('"thinkingBudget": 0', vt_src)

        pcm_js = (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8")
        self.assertIn("_createPrismaMicWorkletNode", pcm_js)
        self.assertIn("prisma-mic-processor", pcm_js)
        self.assertIn("turnWavSampleRate", pcm_js)

        rv_js = (ROOT / "src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("prisma_voice_raw_mic", rv_js)
        self.assertIn("prisma_voice_ctx_compress", rv_js)
        self.assertIn("_recordNativeShadowChunk", rv_js)

        vs_html = (ROOT / "src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn('id="vqsRawMic"', vs_html)
        self.assertIn('id="vqsCtxCompress"', vs_html)



    def test_fix7_shadow_asr_429_fallback_and_thai_english_code_switching(self) -> None:
        import io
        import json
        import urllib.error
        from unittest.mock import patch
        from src.memory.voice_transcriber import (
            _DEFAULT_TRANSCRIBE_MODELS,
            looks_like_garbled_asr,
            transcribe_wav_base64_with_gemini,
        )

        # Thai-English code-switching dropped to English-only (even >48 chars) must trigger Shadow ASR
        self.assertTrue(looks_like_garbled_asr("hot reload", "th-TH"))
        self.assertTrue(looks_like_garbled_asr("check the configuration file and restart the backend server immediately", "th-TH"))
        self.assertFalse(looks_like_garbled_asr("ช่วยเช็ค hot reload ให้หน่อย", "th-TH"))

        # Primary Shadow ASR must invoke the configured Live Voice model (e.g. gemini-4-live)
        live_calls = []
        with patch(
            "src.memory.voice_transcriber._transcribe_pcm_via_gemini_live_ws",
            side_effect=lambda pcm, api_key, model_name, **kw: (live_calls.append(model_name) or "ช่วยเช็ค hot reload ให้หน่อย"),
        ):
            out_live = transcribe_wav_base64_with_gemini(
                "UklGRg==",
                api_key="AIzaFakeKey123",
                lang="th-TH",
                voice_model="gemini-4-live",
            )
        self.assertEqual(out_live, "ช่วยเช็ค hot reload ให้หน่อย")
        self.assertEqual(live_calls, ["gemini-4-live"])

        # live_only=True must NEVER invoke REST text models (3.6-flash / 3.1-flash-lite / 3.5-flash-lite)
        with patch("src.memory.voice_transcriber._transcribe_pcm_via_gemini_live_ws", return_value=""), patch(
            "urllib.request.urlopen", side_effect=AssertionError("REST fallback must NOT be called when live_only=True")
        ):
            self.assertEqual(
                transcribe_wav_base64_with_gemini("UklGRg==", api_key="AIzaFakeKey123", voice_model="gemini-4-live", live_only=True),
                "",
            )

        # REST fallback also recovers cleanly when Live WS returns "" and first REST model hits 429
        called_urls = []

        class _FakeResp:
            def __init__(self, body: dict):
                self._raw = json.dumps(body).encode("utf-8")

            def read(self):
                return self._raw

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_urlopen(req, timeout=0):
            called_urls.append(req.full_url)
            if "gemini-3.5-flash-lite" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b"{}"))
            return _FakeResp({"candidates": [{"content": {"parts": [{"text": '{"transcript": "ช่วยเช็ค hot reload ให้หน่อย"}'}]}}]})

        with patch("src.memory.voice_transcriber._transcribe_pcm_via_gemini_live_ws", return_value=""), patch(
            "urllib.request.urlopen", side_effect=fake_urlopen
        ):
            out = transcribe_wav_base64_with_gemini(
                "UklGRg==",
                api_key="AIzaFakeKey123",
                lang="th-TH",
                models=("gemini-3.5-flash-lite", "gemini-3.6-flash"),
            )
        self.assertEqual(out, "ช่วยเช็ค hot reload ให้หน่อย")
        self.assertEqual(len(called_urls), 2)

        pr_src = (ROOT / "src/web/routes/post_rooms_and_updates.py").read_text(encoding="utf-8")
        self.assertIn("finally:", pr_src)
        self.assertIn("_downsampleInt16ChunksTo24k", (ROOT / "src/web/static/js/engine/voice-pcm-audio.js").read_text(encoding="utf-8"))



    def test_fix8_shadow_asr_never_uses_output_transcription_or_assistant_hint(self):
        from pathlib import Path
        vt_src = Path("src/memory/voice_transcriber.py").read_text(encoding="utf-8")
        self.assertNotIn('setup_body["outputAudioTranscription"]', vt_src)
        self.assertNotIn('"".join(out_tr_parts)', vt_src)
        routes_src = Path("src/web/routes/post_rooms_and_updates.py").read_text(encoding="utf-8")
        self.assertNotIn('asr_context_hint = " | ".join(_hint_parts)', routes_src)
        self.assertIn('asr_context_hint = ""', routes_src)



    def test_fix9_ws_fragmented_frames_and_timeout_preservation(self):
        import struct
        from src.memory.voice_transcriber import _MinimalTlsWebSocket
        ws = object.__new__(_MinimalTlsWebSocket)
        # Build two fragmented WS text frames: FIN=0 opcode=1 ("hello "), FIN=1 opcode=0 ("world")
        f1 = bytes([0x01, 6]) + b"hello "
        f2 = bytes([0x80, 5]) + b"world"
        buf = bytearray(f1 + f2)
        def _fake_recv(n):
            out = bytes(buf[:n])
            del buf[:n]
            return out
        ws._recv_exact = _fake_recv
        op, payload = ws.recv_message()
        self.assertEqual(op, 0x1)
        self.assertEqual(payload, b"hello world")



    def test_fix10_configurable_shadow_asr_model_and_endpoint(self):
        import base64
        import io
        import json
        import wave
        from pathlib import Path
        from unittest.mock import patch
        from src.memory.voice_transcriber import transcribe_wav_base64_with_gemini

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(b"\x01\x00" * 1600)
        wav_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        seen = {}
        class _FakeResp:
            def __init__(self, body):
                self._b = json.dumps(body).encode("utf-8")
            def read(self):
                return self._b
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False

        def _fake_urlopen(req, timeout=20):
            seen["url"] = req.full_url
            seen["body"] = json.loads(req.data.decode("utf-8"))
            return _FakeResp({"choices": [{"message": {"content": "{\"transcript\": \"สวัสดี test\"}"}}]})

        with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
            out = transcribe_wav_base64_with_gemini(
                wav_b64,
                api_key="local-proxy",
                models=("gemini-3.5-flash-lite",),
                endpoint_url="http://127.0.0.1:8080/v1",
            )
        self.assertEqual(out, "สวัสดี test")
        self.assertEqual(seen["url"], "http://127.0.0.1:8080/v1/chat/completions")
        self.assertEqual(seen["body"]["model"], "gemini-3.5-flash-lite")

        html = Path("src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn('id="vqsShadowModelPreset"', html)
        self.assertIn('id="vqsShadowEndpointMode"', html)



    def test_fix11_dedicated_asr_config_in_profile_voice_config(self):
        import json
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from src.agents.orchestrator import Orchestrator

        class _FakeMem:
            def __init__(self, d):
                self._d = Path(d)
            def get_agent_dir(self, pid):
                p = self._d / pid
                p.mkdir(parents=True, exist_ok=True)
                return p

        class _Dummy:
            def __init__(self, d):
                self.active_profile = "prisma"
                self.memory = _FakeMem(d)

        with tempfile.TemporaryDirectory() as tmp:
            obj = _Dummy(tmp)
            obj.get_profile_voice_config = Orchestrator.get_profile_voice_config.__get__(obj, _Dummy)
            obj.save_profile_voice_config = Orchestrator.save_profile_voice_config.__get__(obj, _Dummy)
            saved = obj.save_profile_voice_config("prisma", {
                "asr_mode": "always",
                "asr_model": "gemini-3.5-flash",
                "asr_endpoint": "http://127.0.0.1:8080/v1",
                "asr_api_key": "AIzaSecretAsrKey12345",
            })
            self.assertEqual(saved["asr_model"], "gemini-3.5-flash")
            self.assertEqual(saved["asr_endpoint"], "http://127.0.0.1:8080/v1")
            self.assertTrue(saved["has_asr_api_key"])
            self.assertIn("••••", saved["asr_api_key"])
            raw = obj.get_profile_voice_config("prisma", mask_key=False)
            self.assertEqual(raw["asr_api_key"], "AIzaSecretAsrKey12345")

        html = Path("src/web/static/partials/settings/pane-ops-updates.html").read_text(encoding="utf-8")
        self.assertIn('id="voiceAsrDedicatedBox"', html)
        self.assertIn('id="voiceCfgAsrModel"', html)
        self.assertIn('id="voiceCfgAsrEndpoint"', html)
        self.assertIn('id="voiceCfgAsrApiKey"', html)



    def test_fix12_empty_asr_removes_placeholder_past_shrink_guard(self):
        import tempfile
        from src.memory.session_manager import SessionManager

        with tempfile.TemporaryDirectory() as tmp:
            sm = SessionManager(tmp)
            s = sm.create_session(title="Voice Test", profile_id="prisma", channel="web")
            sid = s.get("id") or s.get("session_id")
            msgs = [
                {"role": "user", "content": "สวัสดี", "channel": "voice"},
                {"role": "user", "content": "🎤 กำลังถอดเสียง...", "channel": "voice", "voice_turn_id": "vt_1"},
            ]
            sm.save_session(l1_messages=msgs, raw_messages=msgs, profile_id="prisma", channel="web", session_id=sid)
            # Removing placeholder with allow_empty=True must actually remove it (not be resurrected by v129 shrink guard)
            trimmed = [msgs[0]]
            sm.save_session(l1_messages=trimmed, raw_messages=trimmed, profile_id="prisma", channel="web", session_id=sid, allow_empty=True)
            loaded = sm.load_session(sid, activate=False)
            self.assertEqual(len(loaded["raw_messages"]), 1)
            self.assertEqual(loaded["raw_messages"][0]["content"], "สวัสดี")



    def test_fix13_saved_model_capabilities_and_independent_key_loops(self):
        import tempfile
        from pathlib import Path
        from src.core.key_router import KeyRotationManager
        from src.agents.orchestrator import Orchestrator

        # 1. KeyRouter isolates cooldowns per capability (chat 429 never blocks asr / voice_live)
        with tempfile.TemporaryDirectory() as tmp:
            kr = KeyRotationManager(Path(tmp) / "vault.json")
            k1 = kr.upsert_key({"name": "Key1", "provider": "gemini_native", "api_key": "AIzaKey1111111111"})
            k2 = kr.upsert_key({"name": "Key2", "provider": "gemini_native", "api_key": "AIzaKey2222222222"})
            rt = {"rotation_mode": "priority", "cooldown_429_s": 60}
            kr.record_error(k1["id"], "gemini-3.5-flash-lite", RuntimeError("HTTP 429"), rt, capability="chat")
            self.assertTrue(kr.is_on_cooldown(k1["id"], capability="chat"))
            self.assertFalse(kr.is_on_cooldown(k1["id"], capability="asr"))
            ordered_chat = kr.select_ordered_keys([k1["id"], k2["id"]], capability="chat")
            ordered_asr = kr.select_ordered_keys([k1["id"], k2["id"]], capability="asr")
            self.assertEqual(ordered_chat[0]["id"], k2["id"])
            self.assertEqual(ordered_asr[0]["id"], k1["id"])

        # 2. UI has capability picker & clickable pills
        pmv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        self.assertIn('id="smCapAsr"', pmv)
        self.assertIn('id="smCapVoiceLive"', pmv)
        smq = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn("toggleSavedModelCapability", smq)


    def test_fix14_transparent_voice_overlay_and_voice_live_library_loop(self):
        from pathlib import Path
        from src.core.key_router import KeyRotationManager
        import tempfile

        # 1. Desktop Voice Overlay chat box must be transparent and borderless (no solid white/dark card box)
        css = Path("src/web/static/css/base/mobile-and-modals/settings-shell.css").read_text(encoding="utf-8")
        self.assertIn(".voice-chat-overlay {", css)
        self.assertIn("background: transparent;", css)
        self.assertIn("mask-image: linear-gradient", css)

        # 2. voice_live capability loop isolates cooldowns independently from chat/asr
        with tempfile.TemporaryDirectory() as tmp:
            kr = KeyRotationManager(Path(tmp) / "vault.json")
            k1 = kr.upsert_key({"name": "K1", "provider": "gemini_native", "api_key": "AIzaLive111"})
            k2 = kr.upsert_key({"name": "K2", "provider": "gemini_native", "api_key": "AIzaLive222"})
            rt = {"rotation_mode": "priority", "cooldown_429_s": 60}
            kr.record_error(k1["id"], "gemini-4-live", RuntimeError("HTTP 429"), rt, capability="voice_live")
            self.assertTrue(kr.is_on_cooldown(k1["id"], capability="voice_live"))
            self.assertFalse(kr.is_on_cooldown(k1["id"], capability="chat"))
            self.assertFalse(kr.is_on_cooldown(k1["id"], capability="asr"))

        # 3. post_profiles_and_voice wires voice_live Saved Model Library loop
        pv = Path("src/web/routes/post_profiles_and_voice.py").read_text(encoding="utf-8")
        self.assertIn('list_profile_models_for_capability(pname, "voice_live")', pv)
        self.assertIn('capability="voice_live"', pv)


    def test_fix15_library_only_model_preserves_active_chat(self):
        from pathlib import Path
        mp = Path("src/web/routes/mutations_put.py").read_text(encoding="utf-8")
        self.assertIn("_activate_chat", mp)
        pmv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        self.assertIn("saveQuickConfig({libraryOnly:true})", pmv)
        self.assertIn("+ เพิ่มเข้าคลังโมเดล", pmv)


    def test_fix16_unique_model_id_copy_summary_and_card_key(self):
        import tempfile
        from pathlib import Path
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "profiles").mkdir(parents=True, exist_ok=True)
            (ws / "skills").mkdir(parents=True, exist_ok=True)
            cfg_p = ws / "config.yaml"
            cfg_p.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            orch = Orchestrator(config=load_config(cfg_p), workspace_root=ws, profiles_dir=ws / "profiles", skills_dir=ws / "skills", config_path=cfg_p)
            p1 = orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-4-live", "capabilities": ["voice_live"]}, activate=False)
            p2 = orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-4-live", "capabilities": ["summary"]}, activate=False)
            self.assertNotEqual(p1["id"], p2["id"])
            self.assertIn("Copy 01", p2["label"])
            with self.assertRaises(ValueError):
                orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-4-live", "label": p1["label"]}, activate=False)

        pmv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        self.assertIn('id="smCapSummary"', pmv)
        self.assertIn('id="btnQuickCancel"', pmv)
        smq = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn("copySavedModelInCfg", smq)
        self.assertIn("addKeyToSavedModelPrompt", smq)


    def test_fix17_empty_caps_and_6_capability_loops(self):
        import tempfile
        from pathlib import Path
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        from src.core.key_router import GLOBAL_KEY_ROUTER

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "profiles").mkdir(parents=True, exist_ok=True)
            (ws / "skills").mkdir(parents=True, exist_ok=True)
            cfg_p = ws / "config.yaml"
            cfg_p.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            orch = Orchestrator(config=load_config(cfg_p), workspace_root=ws, profiles_dir=ws / "profiles", skills_dir=ws / "skills", config_path=cfg_p)

            # Empty capabilities allowed: stays in library without entering any loop
            p_rest = orch.save_profile_model_preset("prisma", {
                "provider": "gemini_native",
                "model": "gemini-4-live",
                "label": "RestModel",
                "capabilities": [],
            }, activate=False)
            self.assertEqual(p_rest["capabilities"], [])
            for cap in ("chat", "voice_live", "asr", "summary", "image", "video"):
                self.assertNotIn(p_rest["id"], [m["id"] for m in orch.list_profile_models_for_capability("prisma", cap)])

            # Update existing model to empty capabilities
            p_chat1 = orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-3.5-flash-lite", "label": "ChatOne", "capabilities": ["chat"]}, activate=False)
            p_chat2 = orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-4-hydrogen", "label": "ChatTwo", "capabilities": ["chat"]}, activate=False)
            cleared = orch.update_profile_model_capabilities("prisma", p_rest["id"], [])
            self.assertEqual(cleared["capabilities"], [])

            # Per-capability routing & left-to-right model_order
            GLOBAL_KEY_ROUTER.save_routing("prisma", {
                "capability_loops": {
                    "chat": {"rotation_mode": "priority", "cooldown_429_s": 120, "cooldown_5xx_s": 30, "model_order": [p_chat2["id"], p_chat1["id"]]},
                    "summary": {"rotation_mode": "round_robin", "cooldown_429_s": 45, "cooldown_5xx_s": 10, "model_order": []},
                }
            })
            chat_rt = GLOBAL_KEY_ROUTER.get_capability_routing("prisma", "chat")
            sum_rt = GLOBAL_KEY_ROUTER.get_capability_routing("prisma", "summary")
            self.assertEqual(chat_rt["cooldown_429_s"], 120)
            self.assertEqual(sum_rt["rotation_mode"], "round_robin")
            self.assertEqual(sum_rt["cooldown_429_s"], 45)

            ordered_chat = [m["id"] for m in orch.list_profile_models_for_capability("prisma", "chat")]
            self.assertLess(ordered_chat.index(p_chat2["id"]), ordered_chat.index(p_chat1["id"]))

        pmv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        self.assertIn('id="kvCapabilityLoopsContainer"', pmv)
        smq = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        for fn in ("_renderCapabilityLoopsUI", "onCapChipDrop", "moveCapLoopModel", "toggleCapQuickPick"):
            self.assertIn(fn, smq)


    def test_fix18_min_chat_summary_guard_and_collapsible_loops(self):
        import tempfile
        from pathlib import Path
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "profiles").mkdir(parents=True, exist_ok=True)
            (ws / "skills").mkdir(parents=True, exist_ok=True)
            cfg_p = ws / "config.yaml"
            cfg_p.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            orch = Orchestrator(config=load_config(cfg_p), workspace_root=ws, profiles_dir=ws / "profiles", skills_dir=ws / "skills", config_path=cfg_p)

            m_only = orch.save_profile_model_preset("prisma", {
                "provider": "gemini_native",
                "model": "gemini-4-hydrogen",
                "label": "MainAndSys",
                "capabilities": ["chat", "summary"],
            }, activate=False)
            # Cannot remove last 'chat' or 'summary' capability
            with self.assertRaises(ValueError):
                orch.update_profile_model_capabilities("prisma", m_only["id"], ["summary"])
            with self.assertRaises(ValueError):
                orch.update_profile_model_capabilities("prisma", m_only["id"], ["chat"])
            # Cannot delete last 'chat'/'summary' model
            with self.assertRaises(ValueError):
                orch.delete_profile_model_preset("prisma", m_only["id"])

            # Once a second model covers chat+summary, the first can drop or be deleted
            orch.save_profile_model_preset("prisma", {
                "provider": "gemini_native",
                "model": "gemini-3.5-flash-lite",
                "label": "BackupMainAndSys",
                "capabilities": ["chat", "summary"],
            }, activate=False)
            updated = orch.update_profile_model_capabilities("prisma", m_only["id"], [])
            self.assertEqual(updated["capabilities"], [])
            self.assertTrue(orch.delete_profile_model_preset("prisma", m_only["id"]))

        pmv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        self.assertIn('id="smCapSummary" value="summary" checked', pmv)
        self.assertIn('id="btnSaveAllCapLoops"', pmv)
        smq = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        for fn in ("autoFillQuickModelLabel", "toggleCapLoopExpand"):
            self.assertIn(fn, smq)


    def test_fix19_require_label_clone_suffix_least_used_and_success_cooldown(self):
        import tempfile
        from pathlib import Path
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import load_config
        from src.core.key_router import KeyRotationManager

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "profiles").mkdir(parents=True, exist_ok=True)
            (ws / "skills").mkdir(parents=True, exist_ok=True)
            (ws / "profiles" / "prisma.md").write_text("# prisma\n", encoding="utf-8")
            (ws / "profiles" / "coder.md").write_text("# coder\n", encoding="utf-8")
            cfg_p = ws / "config.yaml"
            cfg_p.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            orch = Orchestrator(config=load_config(cfg_p), workspace_root=ws, profiles_dir=ws / "profiles", skills_dir=ws / "skills", config_path=cfg_p)

            # 1. require_label=True rejects empty label
            with self.assertRaises(ValueError):
                orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-4-live", "label": ""}, activate=False, require_label=True)

            # 2. clone_profile_settings(append_saved_models=True) appends with #source_profile suffix
            orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-3.5-flash-lite", "label": "PrismaBase", "capabilities": ["chat", "summary"]}, activate=False)
            orch.save_profile_model_preset("coder", {"provider": "openai_responses", "model": "gpt-4.1-mini", "label": "CoderGPT", "capabilities": ["chat"]}, activate=False)
            res_cl = orch.clone_profile_settings("coder", "prisma", include_config=True, include_base_skill_states=False, include_private_skills=False, append_saved_models=True)
            self.assertTrue(res_cl["ok"])
            prisma_labels = [m["label"] for m in orch.list_profile_saved_models("prisma")]
            self.assertIn("PrismaBase", prisma_labels)
            self.assertIn("CoderGPT #coder", prisma_labels)

            # 3. least_used + daily_requests + success_cooldown_enabled (default False / 61s)
            kr = KeyRotationManager(ws / "vault.json")
            k1 = kr.upsert_key({"name": "K1", "provider": "gemini_native", "api_key": "AIzaKey111"})
            k2 = kr.upsert_key({"name": "K2", "provider": "gemini_native", "api_key": "AIzaKey222"})
            rt_def = kr.get_capability_routing("prisma", "chat")
            self.assertFalse(rt_def["success_cooldown_enabled"])
            self.assertEqual(rt_def["success_cooldown_s"], 61)

            kr.save_routing("prisma", {
                "capability_loops": {
                    "chat": {"rotation_mode": "least_used", "success_cooldown_enabled": True, "success_cooldown_s": 61},
                }
            })
            rt_chat = kr.get_capability_routing("prisma", "chat")
            self.assertEqual(rt_chat["rotation_mode"], "least_used")
            self.assertTrue(rt_chat["success_cooldown_enabled"])
            self.assertEqual(rt_chat["success_cooldown_s"], 61)

            # Record 1 success on k1 -> k1 gets daily_requests=1 AND goes on success cooldown
            kr.record_success(k1["id"], "gemini-4", capability="chat", routing=rt_chat)
            self.assertEqual(kr.get_daily_requests(k1["id"], capability="chat"), 1)
            self.assertTrue(kr.is_on_cooldown(k1["id"], capability="chat"))
            picked = kr.select_ordered_keys([k1["id"], k2["id"]], mode="least_used", capability="chat")
            self.assertEqual(picked[0]["id"], k2["id"])

            # Clear cooldown on k1; least_used still picks k2 because k2 has 0 daily requests < 1
            kr.reset_cooldown()
            picked2 = kr.select_ordered_keys([k1["id"], k2["id"]], mode="least_used", capability="chat")
            self.assertEqual(picked2[0]["id"], k2["id"])

        smq = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn("least_used", smq)
        self.assertIn("setCapLoopSuccessCooldown", smq)
        self.assertIn("append_saved_models: true", smq)


    def test_fix20_timezone_and_unified_capability_loops(self):
        import tempfile
        from pathlib import Path
        from src.agents.orchestrator import Orchestrator
        from src.config_loader import get_tz_now, load_config, set_runtime_timezone
        from src.core.key_router import KeyRotationManager

        # 1. Timezone helper & System Prompt + Voice Session clock
        set_runtime_timezone("Asia/Bangkok")
        bkk_now = get_tz_now("Asia/Bangkok")
        self.assertEqual(bkk_now.strftime("%z"), "+0700")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "profiles").mkdir(parents=True, exist_ok=True)
            (ws / "skills").mkdir(parents=True, exist_ok=True)
            (ws / "profiles" / "prisma.md").write_text("# prisma\n", encoding="utf-8")
            cfg_p = ws / "config.yaml"
            cfg_p.write_text(Path("config.example.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            orch = Orchestrator(config=load_config(cfg_p), workspace_root=ws, profiles_dir=ws / "profiles", skills_dir=ws / "skills", config_path=cfg_p)

            sp = orch.memory.load_system_prompt()
            self.assertIn("Asia/Bangkok", sp)
            self.assertIn("+0700", sp)

            vcreds = orch.get_profile_voice_session_credentials("prisma")
            self.assertIn("LIVE SYSTEM CLOCK", vcreds["system_instruction"])
            self.assertIn("Asia/Bangkok", vcreds["system_instruction"])

            # 2. Orchestrator.get_profile_llm_client wires profile_id and library_provider
            cli = orch.get_profile_llm_client("prisma")
            self.assertEqual(cli._profile_id, "prisma")
            self.assertTrue(callable(cli._library_provider))

        # 3. select_capability_candidates rotates across BOTH models and keys in round_robin / least_used
        with tempfile.TemporaryDirectory() as tmp2:
            kr = KeyRotationManager(Path(tmp2) / "vault.json")
            m1 = {"id": "m1", "provider": "gemini_native", "model": "gemini-4-hydrogen", "api_key": "kA", "key_ids": []}
            m2 = {"id": "m2", "provider": "openai_responses", "model": "gpt-4.1-mini", "api_key": "kB", "key_ids": []}
            kr.save_routing("prisma", {"capability_loops": {"chat": {"rotation_mode": "round_robin"}}})
            c1 = kr.select_capability_candidates("prisma", "chat", [m1, m2])
            c2 = kr.select_capability_candidates("prisma", "chat", [m1, m2])
            self.assertEqual(c1[0]["model_entry"]["id"], "m1")
            self.assertEqual(c2[0]["model_entry"]["id"], "m2")

        pmv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        sm = (ROOT / "src" / "web" / "static" / "partials" / "modals" / "settings-modal.html").read_text(encoding="utf-8")
        self.assertIn('id="cfgTimezone"', sm)
        self.assertIn('id="chkUpdateDevMode"', sm)


    def test_fix21_manage_all_settings_ui_nav_media_and_factory_reset_block(self) -> None:
        import json
        from src.tools.self_manage_tools import SelfManageTools
        import tempfile
        _td = tempfile.TemporaryDirectory()
        self.addCleanup(_td.cleanup)
        emitted: list[dict] = []
        avatar_calls: list[dict] = []

        class _FakeOrch:
            active_profile = "prisma"
            workspace_root = str(Path(_td.name))
            profiles_dir = Path(_td.name) / "profiles"
            _emit_ui_command = staticmethod(lambda cmd: emitted.append(cmd))

            class config:
                timezone = "Asia/Bangkok"
                default_provider = "gemini_native"
                providers = {}
                class models:
                    @staticmethod
                    def for_role(r):
                        class _M:
                            display_name = "gemini-3.5-flash-lite"
                        return _M()
                class flow:
                    mode = "chat"
                    depth = "normal"
                    request_timeout_seconds = 120
                class limits:
                    max_request_tokens = 120000
                    max_context_tokens = 200000
                    compact_threshold_ratio = 0.75
                    keep_recent_turns = 8
                    max_agent_turns = 25
                class security:
                    allow_external_read = True
                    allow_external_write = True
                    auto_approve_shell = False

            def get_profile_voice_config(self, pid, mask_key=True):
                return {"provider": "gemini_live", "model": "gemini-3.8-live"}

            def list_profile_saved_models(self, pid):
                return []

            def get_profile_avatar(self, pid):
                return {"emoji": "🤖", "color": "#6366f1", "image_data_url": ""}

            def set_profile_avatar(self, pid, **kw):
                avatar_calls.append({"pid": pid, **kw})
                return {"emoji": kw.get("emoji") or "🤖", "image_data_url": kw.get("image_data_url") or ""}

        cfg_p = Path(_td.name) / "config.yaml"
        cfg_p.write_text("timezone: Asia/Bangkok\n", encoding="utf-8")
        img_p = Path(_td.name) / "sample_avatar.png"
        img_p.write_bytes(b"\x89PNG\r\n\x1a\nfake_png_bytes")

        smt = SelfManageTools(_FakeOrch(), config_path=cfg_p)

        # 1. Hard factory-reset block across all tools
        for bad in ("factory_reset", "reset_defaults", "restore_defaults", "reset_profile_defaults"):
            self.assertIn("BLOCKED", smt.manage_all_settings(action=bad))
            self.assertIn("BLOCKED", smt.manage_config(action=bad))
            self.assertIn("BLOCKED", smt.manage_profile(action=bad))
        self.assertIn("BLOCKED", smt.update_config_value("factory_reset", "all", True))

        # 2. Read all settings
        snap = json.loads(smt.manage_all_settings(action="read_all"))
        self.assertEqual(snap["timezone"], "Asia/Bangkok")
        self.assertIn("timezone", snap["ui_targets"])

        # 3. Open UI & highlight
        res_ui = smt.manage_all_settings(action="open_ui", target="เวลา")
        self.assertIn("OK:", res_ui)
        self.assertEqual(emitted[-1]["pane"], "update")
        self.assertEqual(emitted[-1]["selector"], "#settingsTimezoneCard")

        # 4. Set profile avatar from local file
        res_av = json.loads(smt.manage_all_settings(action="set_profile_avatar", data_json=json.dumps({"image_path": str(img_p)})))
        self.assertTrue(res_av["ok"])
        self.assertTrue(res_av["has_image"])
        self.assertTrue(avatar_calls[-1]["image_data_url"].startswith("data:image/png;base64,"))
        self.assertEqual(emitted[-1]["type"], "refresh_profiles")

        # 5. Set wallpaper
        res_wp = smt.manage_all_settings(action="set_wallpaper", data_json=json.dumps({"image_path": str(img_p), "opacity": 0.8}))
        self.assertIn("OK:", res_wp)
        self.assertEqual(emitted[-1]["type"], "set_wallpaper")
        self.assertTrue(emitted[-1]["config"]["value"].startswith("data:image/png;base64,"))

        # 6. Registered in ToolRegistry & Voice credentials
        reg_src = (Path(__file__).resolve().parent.parent / "src/tools/registry.py").read_text(encoding="utf-8")
        vsc_src = (Path(__file__).resolve().parent.parent / "src/agents/orchestrator_parts/voice_session_credentials.py").read_text(encoding="utf-8")
        self.assertIn('name="manage_all_settings"', reg_src)
        self.assertIn('"name": "manage_all_settings"', vsc_src)

    def test_fix22_universal_ui_targets_fill_ui_and_reset_guard(self) -> None:
        import json
        import tempfile
        from src.tools.self_manage_tools import SelfManageTools

        emitted: list[dict] = []
        class _O:
            active_profile = "prisma"
            _emit_ui_command = staticmethod(lambda c: emitted.append(c))

        with tempfile.TemporaryDirectory() as td:
            _O.workspace_root = td
            smt = SelfManageTools(_O())
            targets = json.loads(smt.manage_all_settings(action="list_ui_targets"))
            for req_key in ("stage_3d_map", "stage_3d_model", "drawer_memory", "global_search", "rooms", "onboarding", "voice_mode", "avatar_modal", "wallpaper"):
                self.assertIn(req_key, targets["ui_targets"])

            res_open = smt.manage_all_settings(
                action="open_ui",
                target="stage_3d_model",
                data_json=json.dumps({"fields": {"#cfgModel": "gpt-4o"}}),
            )
            self.assertIn("OK:", res_open)
            self.assertEqual(emitted[-1]["pane"], "app_stage_3d_model")
            self.assertEqual(emitted[-1]["fields"]["#cfgModel"], "gpt-4o")

            res_fill = smt.manage_all_settings(
                action="fill_ui",
                target="models",
                data_json=json.dumps({"fields": {"#cfgModel": "gemini-3.5-flash-lite", "#cfgAutoApprove": False}}),
            )
            self.assertIn("OK:", res_fill)
            self.assertEqual(emitted[-1]["type"], "fill_ui")
            self.assertEqual(emitted[-1]["pane"], "models")

            blocked = smt.manage_all_settings(
                action="fill_ui",
                data_json=json.dumps({"fields": {"#btnResetProfCfg": True}}),
            )
            self.assertIn("BLOCKED", blocked)


    def test_fix23_expanded_ui_targets_aliases_range_radio_and_auto_reveal(self):
        from pathlib import Path
        import json
        from src.tools.self_manage.all_settings import AllSettingsAdminMixin, _UI_TARGET_MAP, _UI_FIELD_ALIASES

        class DummyOrch:
            active_profile = "prisma"
            workspace_root = "."
            config = None
            def __init__(self):
                self.cmds = []
            def _emit_ui_command(self, cmd):
                self.cmds.append(cmd)

        class DummySelfManage(AllSettingsAdminMixin):
            def __init__(self):
                self.orch = DummyOrch()
                self.config_path = None

        sm = DummySelfManage()
        self.assertGreaterEqual(len(_UI_TARGET_MAP), 75)
        self.assertIn("cloud_update", _UI_TARGET_MAP)
        self.assertIn("key_stats", _UI_TARGET_MAP)
        self.assertIn("more_menu", _UI_TARGET_MAP)
        self.assertIn("skill_create", _UI_TARGET_MAP)

        targets_json = json.loads(sm.manage_all_settings(action="list_ui_targets"))
        self.assertIn("field_catalog", targets_json)
        self.assertIn("field_aliases", targets_json)
        self.assertIn("#quickModel", targets_json["field_catalog"]["models"])
        self.assertIn("#cfgTimezone", targets_json["field_catalog"]["update"])
        self.assertIn("#vqsAecStrength", targets_json["field_catalog"]["voice_quick_settings"])

        res_css = sm.manage_all_settings(action="open_ui", target="#cloudAutoUpdateCard")
        self.assertIn("auto", res_css)
        self.assertEqual(sm.orch.cmds[-1]["pane"], "auto")
        self.assertEqual(sm.orch.cmds[-1]["selector"], "#cloudAutoUpdateCard")

        res_alias = sm.manage_all_settings(
            action="fill_ui",
            data_json=json.dumps({
                "fields": {
                    "timezone": "Asia/Bangkok",
                    "aec_strength": 85,
                    "github_repo": "owner/repo",
                    "wallpaper_opacity": 0.65,
                }
            }),
        )
        self.assertIn("Filled 4 UI field(s)", res_alias)
        last_fields = sm.orch.cmds[-1]["fields"]
        self.assertEqual(last_fields["#cfgTimezone"], "Asia/Bangkok")
        self.assertEqual(last_fields["#vqsAecStrength"], 85)
        self.assertEqual(last_fields["#cuGithubRepo"], "owner/repo")
        self.assertEqual(last_fields["#wpOpacityRange"], 0.65)
        self.assertIn("aec_strength", _UI_FIELD_ALIASES)

        blocked = sm.manage_all_settings(action="fill_ui", data_json='{"fields": {"#btnResetProfCfg": true}}')
        self.assertIn("BLOCKED", blocked)

        js = Path("src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("function _revealElementContainer", js)
        self.assertIn("function _selectSmartOption", js)
        self.assertIn("el.type === 'range'", js)
        self.assertIn("el.type === 'radio'", js)

    def test_fix24_ui_navigator_and_settings_skill_progressive_disclosure(self):
        from pathlib import Path
        import re
        from src.skills.skill_manager import SkillManager

        sk_path = Path("skills/ui_navigator_and_settings/SKILL.md")
        self.assertTrue(sk_path.exists())
        content = sk_path.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[\u0E00-\u0E7F]", content), "SKILL.md must be 100% pure English")
        self.assertIn("name: ui_navigator_and_settings", content)
        self.assertIn("manage_all_settings", content)
        self.assertIn("open_ui", content)
        self.assertIn("fill_ui", content)
        self.assertIn("list_ui_targets", content)
        self.assertIn("STRICTLY FORBIDDEN", content)

        mgr = SkillManager(Path("skills"))
        skills = {s.name: s for s in mgr.discover()}
        self.assertIn("ui_navigator_and_settings", skills)
        self.assertTrue(skills["ui_navigator_and_settings"].enabled)

    def test_fix25_complete_dom_coverage_and_voice_3d_skill(self):
        from pathlib import Path
        import json
        import re
        from src.tools.self_manage.all_settings import AllSettingsAdminMixin, _UI_TARGET_MAP, _UI_FIELD_ALIASES
        from src.skills.skill_manager import SkillManager

        self.assertGreaterEqual(len(_UI_TARGET_MAP), 90)
        self.assertGreaterEqual(len(_UI_FIELD_ALIASES), 100)
        for key in ("settings_scope", "voice_new_menu", "model3d_more", "os_autostart", "preview_modal", "polish_modal"):
            self.assertIn(key, _UI_TARGET_MAP)

        class DummyOrch:
            active_profile = "prisma"
            workspace_root = "."
            config = None
            def __init__(self):
                self.cmds = []
            def _emit_ui_command(self, cmd):
                self.cmds.append(cmd)

        class DummySelfManage(AllSettingsAdminMixin):
            def __init__(self):
                self.orch = DummyOrch()
                self.config_path = None

        sm = DummySelfManage()
        res = sm.manage_all_settings(
            action="fill_ui",
            data_json=json.dumps({
                "fields": {
                    "ob_api_key": "sk-test",
                    "chat_model": "gpt-4o",
                    "stage_mode": "model3d",
                    "plan_goal": "Ship v1.0.0-alpha.45",
                }
            }),
        )
        self.assertIn("Filled 4 UI field(s)", res)
        f = sm.orch.cmds[-1]["fields"]
        self.assertEqual(f["#obApiKeyInput"], "sk-test")
        self.assertEqual(f["#chatModelSwitcher"], "gpt-4o")
        self.assertEqual(f["#stageModeSelect"], "model3d")
        self.assertEqual(f["#planGoal"], "Ship v1.0.0-alpha.45")

        sk_path = Path("skills/voice_and_3d_stage/SKILL.md")
        self.assertTrue(sk_path.exists())
        content = sk_path.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"[\u0E00-\u0E7F]", content))
        mgr = SkillManager(Path("skills"))
        skills = {s.name: s for s in mgr.discover()}
        self.assertIn("voice_and_3d_stage", skills)

    def test_fix26_click_ui_and_two_more_token_saving_skills(self):
        from pathlib import Path
        import json
        import re
        from src.tools.self_manage.all_settings import AllSettingsAdminMixin, _UI_CLICK_ALIASES
        from src.skills.skill_manager import SkillManager

        self.assertGreaterEqual(len(_UI_CLICK_ALIASES), 40)

        class DummyOrch:
            active_profile = "prisma"
            workspace_root = "."
            config = None
            def __init__(self):
                self.cmds = []
            def _emit_ui_command(self, cmd):
                self.cmds.append(cmd)

        class DummySelfManage(AllSettingsAdminMixin):
            def __init__(self):
                self.orch = DummyOrch()
                self.config_path = None

        sm = DummySelfManage()
        res = sm.manage_all_settings(action="click_ui", target="easy_mode")
        self.assertIn("OK:", res)
        self.assertEqual(sm.orch.cmds[-1]["type"], "click_ui")
        self.assertEqual(sm.orch.cmds[-1]["selector"], "#btnCfgEasy")

        for bad in ("#btnResetProfCfg", "resetProfileDefaults", "factory_reset", "#lbRemoveBtn"):
            blocked = sm.manage_all_settings(action="click_ui", target=bad)
            self.assertIn("BLOCKED", blocked)

        targets = json.loads(sm.manage_all_settings(action="list_ui_targets"))
        self.assertIn("click_aliases", targets)

        mgr = SkillManager(Path("skills"))
        skills = {s.name: s for s in mgr.discover()}
        for sk_name in ("ui_navigator_and_settings", "voice_and_3d_stage", "workspace_and_memory_ops", "cron_and_automation"):
            self.assertIn(sk_name, skills)
            txt = Path(f"skills/{sk_name}/SKILL.md").read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"[\u0E00-\u0E7F]", txt))

    def test_fix27_delete_active_saved_model_promotes_next_and_never_reappears(self):
        import tempfile
        from pathlib import Path
        from src.config_loader import load_config
        from src.agents.orchestrator import Orchestrator

        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(Path("config.yaml"))
            orch = Orchestrator(config=cfg, workspace_root=Path(td), profiles_dir=Path("profiles"))
            pid = "prisma"

            m1 = orch.save_profile_model_preset(pid, {
                "provider": "local_proxy",
                "model": "gemini-3.5-flash-lite",
                "label": "Proxy Model",
                "capabilities": ["chat"],
            }, activate=True)
            m2 = orch.save_profile_model_preset(pid, {
                "provider": "gemini_native",
                "model": "gemini-4-live",
                "label": "Native Live",
                "capabilities": ["chat", "voice_live", "asr", "summary"],
            }, activate=False)

            deleted = orch.delete_profile_model_preset(pid, m1["id"])
            self.assertTrue(deleted)

            listed = orch.list_profile_saved_models(pid)
            ids = [x["id"] for x in listed]
            self.assertNotIn(m1["id"], ids)
            self.assertIn(m2["id"], ids)
            promoted = next(x for x in listed if x["id"] == m2["id"])
            self.assertTrue(promoted.get("active"))

    def test_fix28_single_unified_model_key_name_input(self):
        from pathlib import Path
        mv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        self.assertIn('id="quickModelLabel"', mv)
        self.assertIn('<input id="quickKeyName" type="hidden"', mv)
        self.assertNotIn('ตั้งชื่อคีย์ (ไม่บังคับ)', mv)

    def test_fix29_remove_use_button_from_saved_models_cards(self):
        from pathlib import Path
        js = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertNotIn("activateSavedModelInCfg('${escapeHtml(pid)}','${escapeHtml(m.id)}')\">เลือกใช้</button>", js)

    def test_fix30_llm_client_config_attr_no_active_badge_and_reorder_arrows(self):
        import tempfile
        from pathlib import Path
        from src.config_loader import load_config, RoleModelConfig
        from src.llm_client import LLMClient
        from src.agents.orchestrator import Orchestrator

        cfg = load_config(Path("config.yaml"))
        client = LLMClient(cfg, profile_id="prisma")
        self.assertIs(client.config, cfg)
        self.assertIs(client.app_config, cfg)

        # Verify saved-models-and-quota-view.js removes active badge and adds up/down reorder buttons
        js = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertNotIn("ใช้งานอยู่</span>", js)
        self.assertIn("moveSavedModelOrderInCfg", js)
        self.assertNotIn("renderSavedModels(", js)
        self.assertIn("renderSavedModelsList(pid, items)", js)
        self.assertIn("ri-arrow-up-s-line", js)
        self.assertIn("ri-arrow-down-s-line", js)

        # Verify reorder_profile_saved_models changes visual order without touching active model
        with tempfile.TemporaryDirectory() as td:
            orch = Orchestrator(config=cfg, workspace_root=Path(td), profiles_dir=Path("profiles"))
            m1 = orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-3.5-flash-lite", "label": "First", "capabilities": ["chat"]}, activate=True)
            m2 = orch.save_profile_model_preset("prisma", {"provider": "gemini_native", "model": "gemini-4-live", "label": "Second", "capabilities": ["voice_live"]}, activate=False)
            reordered = orch.reorder_profile_saved_models("prisma", [m2["id"], m1["id"]])
            ids = [x["id"] for x in reordered]
            self.assertLess(ids.index(m2["id"]), ids.index(m1["id"]))
            # Active chat model remains unchanged
            eff = orch.get_profile_config("prisma")
            self.assertEqual(eff.models.for_role("prisma").model, "gemini-3.5-flash-lite")

    def test_fix31_editing_card_border_api_key_eye_toggle_and_no_initial_selection(self):
        import tempfile
        from pathlib import Path
        from src.config_loader import load_config
        from src.agents.orchestrator import Orchestrator

        mv = Path("src/web/static/partials/settings/pane-models-voice.html").read_text(encoding="utf-8")
        self.assertIn('id="btnToggleQuickApiKey"', mv)
        self.assertIn("toggleQuickApiKeyVisibility()", mv)
        self.assertIn('id="quickApiKey" type="password"', mv)

        js = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn("const isEditing =", js)
        self.assertIn("กำลังแก้ไข", js)
        self.assertIn("/models/reveal-key", js)
        self.assertIn("function toggleQuickApiKeyVisibility()", js)

        sm = Path("src/web/static/js/components/settings-modal.js").read_text(encoding="utf-8")
        self.assertIn("cancelEditSavedModel()", sm)

        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(Path("config.yaml"))
            orch = Orchestrator(config=cfg, workspace_root=Path(td), profiles_dir=Path("profiles"))
            m = orch.save_profile_model_preset("prisma", {
                "provider": "gemini_native",
                "model": "gemini-3.5-flash-lite",
                "label": "TestKeyModel",
                "api_key": "AIzaSecretTestKey987654321",
                "capabilities": ["chat"],
            }, activate=False)
            revealed = orch.reveal_profile_saved_model_key("prisma", m["id"])
            self.assertEqual(revealed, "AIzaSecretTestKey987654321")

    def test_fix32_zero_second_loop_cooldowns_supported_end_to_end(self):
        import tempfile
        from pathlib import Path
        from src.core.key_router import KeyRotationManager

        with tempfile.TemporaryDirectory() as td:
            kr = KeyRotationManager(store_path=Path(td) / "keys.json")
            kr.save_routing("prisma", {
                "capability_loops": {
                    "chat": {
                        "rotation_mode": "priority",
                        "cooldown_429_s": 0,
                        "cooldown_5xx_s": 0,
                        "success_cooldown_enabled": True,
                        "success_cooldown_s": 0,
                    }
                }
            })
            chat_rt = kr.get_capability_routing("prisma", "chat")
            self.assertEqual(chat_rt["cooldown_429_s"], 0)
            self.assertEqual(chat_rt["cooldown_5xx_s"], 0)
            self.assertEqual(chat_rt["success_cooldown_s"], 0)
            cd429, _ = kr.classify_error_cooldown(RuntimeError("HTTP 429 rate limit"), chat_rt)
            cd5xx, _ = kr.classify_error_cooldown(RuntimeError("HTTP 503 upstream"), chat_rt)
            self.assertEqual(cd429, 0)
            self.assertEqual(cd5xx, 0)

        js = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn('min="0" max="3600" value="${cd429Val}"', js)
        self.assertIn('min="0" max="600" value="${cd5xxVal}"', js)
        self.assertIn('min="0" max="3600" value="${okCdSec}"', js)

    def test_fix33_model_spec_import_voice_live_provider_and_local_v1_proxy_protocol(self):
        from pathlib import Path
        from src.config_loader import load_config
        from src.agents.orchestrator import Orchestrator
        import tempfile

        pc = Path("src/agents/orchestrator_parts/profile_config.py").read_text(encoding="utf-8")
        self.assertNotIn("ModelSpec", pc)
        self.assertIn("RoleModelConfig", pc)

        pv = Path("src/web/routes/post_profiles_and_voice.py").read_text(encoding="utf-8")
        self.assertIn('"gemini_live" if m_prov in ("gemini_live", "gemini_native") else m_prov', pv)

        ra = Path("src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("sess.provider !== 'gemini_native'", ra)

        lc = Path("src/llm_client.py").read_text(encoding="utf-8")
        self.assertIn('k_proto = "openai_compatible"', lc)

        # Verify get_profile_summarize_fn works without ModelSpec ImportError
        with tempfile.TemporaryDirectory() as td:
            cfg = load_config(Path("config.yaml"))
            orch = Orchestrator(config=cfg, workspace_root=Path(td), profiles_dir=Path("profiles"))
            fn = orch.get_profile_summarize_fn("prisma")
            self.assertTrue(callable(fn))


    def test_fix34_flicker_guard_and_voice_live_auto_activation(self):
        from pathlib import Path

        sync_js = Path("src/web/static/js/prisma-state-sync.js").read_text(encoding="utf-8")
        self.assertIn("_computeMessagesSig", sync_js)
        self.assertIn("lastMessagesSig", sync_js)
        self.assertIn("_refreshInFlight", sync_js)

        ce_js = Path("src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("ex.reload_event === 'state_updated'", ce_js)

        wapi = Path("src/web/routes/workspace_data_api.py").read_text(encoding="utf-8")
        self.assertIn('v_cfg["has_voice_live_model"]', wapi)

        vs_js = Path("src/web/static/js/views/voice-settings-and-topbar-view.js").read_text(encoding="utf-8")
        self.assertIn("activeVoiceCfg.has_voice_live_model", vs_js)
        self.assertNotIn("payload.asr_mode", vs_js)
        self.assertIn("err === 'network' || err === 'audio-capture'", vs_js)

        ra_js = Path("src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("prismaLiveEngine.setupComplete = true;", ra_js)
        self.assertIn("!prismaLiveEngine.setupComplete", ra_js)


    def test_fix35_voice_asr_and_live_wired_to_saved_model_loops(self):
        from pathlib import Path

        wapi = Path("src/web/routes/workspace_data_api.py").read_text(encoding="utf-8")
        self.assertIn('v_cfg["mode"] = "native_realtime"', wapi)

        pr = Path("src/web/routes/post_rooms_and_updates.py").read_text(encoding="utf-8")
        self.assertIn("if _lib_asr:", pr)
        self.assertNotIn('if (req_shadow_model in ("from_library", "") and _lib_asr):', pr)

        vt = Path("src/memory/voice_transcriber.py").read_text(encoding="utf-8")
        self.assertIn('for _cap in ("asr", "voice_live"):', vt)

        vs = Path("src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn("เชื่อมต่ออัตโนมัติกับ <b>คลังโมเดล &amp; ลูป</b>", vs)


    def test_fix36_hide_vqs_endpoint_and_aiza_key_priority(self):
        from pathlib import Path

        vqc = Path("src/web/static/js/engine/voice-quick-controls.js").read_text(encoding="utf-8")
        self.assertNotIn("savedEp === 'custom' ? '' : 'none'", vqc)
        self.assertIn("vseRow.style.display = 'none'", vqc)

        pv = Path("src/web/routes/post_profiles_and_voice.py").read_text(encoding="utf-8")
        self.assertIn('startswith(("AIza", "AQ."))', pv)
        self.assertIn('creds["key_hint"]', pv)

        ra = Path("src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("isKeyErr", ra)


    def test_fix37_steady_voice_stage_no_shimmer_or_jumping_text(self):
        from pathlib import Path

        vs = Path("src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn('id="voiceStatusLbl" class="voice-status-lbl"', vs)
        self.assertNotIn('id="voiceStatusLbl" class="voice-status-lbl prisma-shimmer"', vs)

        css = Path("src/web/static/css/base/mobile-and-modals/settings-shell.css").read_text(encoding="utf-8")
        self.assertIn("#voiceChatMsgs .dock-msg { animation: none !important; transition: none !important; }", css)
        self.assertIn("height: min(240px, 32vh);", css)


    def test_fix38_voice_status_no_i18n_flip_and_mobile_library_loop_layout(self):
        from pathlib import Path

        vs = Path("src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn('id="voiceStatusLbl" class="voice-status-lbl"', vs)
        self.assertNotIn('id="voiceStatusLbl" class="voice-status-lbl" data-i18n="voice.ready"', vs)

        ra = Path("src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("_setVoiceStatusText(lbl,", ra)

        smq = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn("sm-lib-card", smq)
        self.assertIn("sm-lib-actions", smq)
        self.assertIn("sm-loop-card", smq)
        self.assertIn("sm-loop-rot-row", smq)
        self.assertIn("sm-loop-pick-btn", smq)
        self.assertIn("sm-loop-cd-input", smq)

        mcss = Path("src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn("#savedModelsList .sm-lib-card", mcss)
        self.assertIn("#kvCapabilityLoopsContainer .sm-loop-rot-row", mcss)
        self.assertIn("#kvCapabilityLoopsContainer .sm-loop-cd-input", mcss)


    def test_fix39_english_voice_status_and_high_specificity_mobile_loops(self):
        from pathlib import Path

        vle = Path("src/web/static/js/engine/voice-live-engine.js").read_text(encoding="utf-8")
        self.assertIn("function _setVoiceStatusText(lbl, thText, enText)", vle)
        self.assertIn("function _isVoiceLocaleEn()", vle)

        ra = Path("src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("Connected ${model} · Speak now!", ra)
        self.assertIn("${model} speaking...", ra)
        self.assertIn("${model} · Listening...", ra)

        v254 = Path("src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn("#settingsModalOverlay #kvCapabilityLoopsContainer .sm-loop-rot-btn", v254)
        self.assertIn("#settingsModalOverlay #kvCapabilityLoopsContainer .sm-loop-pick-btn", v254)
        self.assertIn("white-space: normal !important;", v254)
        self.assertIn("#settingsModalOverlay #savedModelsList .sm-lib-card", v254)


    def test_fix40_voice_send_icon_btn_and_english_engine_pill(self):
        from pathlib import Path

        vs = Path("src/web/static/partials/modals/voice-stage.html").read_text(encoding="utf-8")
        self.assertIn('id="voiceSendBtn"', vs)
        self.assertIn('class="voice-chat-send-btn"', vs)
        self.assertIn('ri-send-plane-2-fill', vs)

        ss = Path("src/web/static/css/base/mobile-and-modals/settings-shell.css").read_text(encoding="utf-8")
        self.assertIn(".voice-chat-send-btn {", ss)

        ra = Path("src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("Memory ready (${pyrTot} compressed + ${vms.uncompressed_count || 0} raw)", ra)
        self.assertIn("Live mic active", ra)


    def test_fix41_mobile_loop_touch_drag_and_up_down_buttons(self):
        from pathlib import Path

        smq = Path("src/web/static/js/views/saved-models-and-quota-view.js").read_text(encoding="utf-8")
        self.assertIn("function onCapChipTouchStart", smq)
        self.assertIn("function onCapChipTouchMove", smq)
        self.assertIn("function onCapChipTouchEnd", smq)
        self.assertIn("ri-draggable sm-loop-chip-grip", smq)
        self.assertIn("sm-loop-chip-mv", smq)

        v254 = Path("src/web/static/css/theme/v254-ui-polish.css").read_text(encoding="utf-8")
        self.assertIn("#settingsModalOverlay #kvCapabilityLoopsContainer .sm-loop-chips", v254)
        self.assertIn("#settingsModalOverlay #kvCapabilityLoopsContainer .sm-loop-chip.is-dragging", v254)
        self.assertIn("#settingsModalOverlay #kvCapabilityLoopsContainer .sm-loop-chip-mv", v254)


    def test_fix42_prompts_folder_voice_version_and_per_profile_summarize_fn(self):
        from pathlib import Path
        from src.prompts import load_prompt

        for fname in (
            "README.md",
            "action_first_directive.md",
            "voice_live_guidelines.md",
            "chat_polish_guidelines.md",
            "system_local_host_access.md",
        ):
            self.assertTrue((Path("prompts") / fname).is_file(), f"Missing prompt file: {fname}")

        loaded = load_prompt("system_local_host_access.md", fallback="", EXT_READ_STATE="ENABLED", EXT_WRITE_STATE="APPROVAL-GATED")
        self.assertIn("External read is ENABLED; external write is APPROVAL-GATED.", loaded)

        bus = Path("src/agents/agent_bus.py").read_text(encoding="utf-8")
        self.assertIn("get_profile_summarize_fn(safe_target)", bus)

        cron = Path("src/scheduler/cron_parts/scheduler_loop.py").read_text(encoding="utf-8")
        self.assertIn("get_profile_summarize_fn(pid)", cron)

        vsc_txt = Path("src/agents/orchestrator_parts/voice_session_credentials.py").read_text(encoding="utf-8")
        self.assertIn("SERVER_VERSION as _LIVE_VER", vsc_txt)
        self.assertIn("ignore any older version number in prior memories", vsc_txt)


    def test_fix43_voice_live_rotation_and_shadow_asr_follow_main(self):
        from pathlib import Path

        p_rooms = Path("src/web/routes/post_rooms_and_updates.py").read_text(encoding="utf-8")
        self.assertIn("_p_cfg.models.for_role(p_id)", p_rooms)
        self.assertIn("_p_cfg.get_provider(_p_rm.provider)", p_rooms)

        p_vt = Path("src/memory/voice_transcriber.py").read_text(encoding="utf-8")
        self.assertIn('prioritizing capability loops (asr / voice_live) over voice_config.json', p_vt)

        p_pv = Path("src/web/routes/post_profiles_and_voice.py").read_text(encoding="utf-8")
        self.assertIn("failed_tracker_id", p_pv)
        self.assertIn('capability="voice_live"', p_pv)

        rav = Path("src/web/static/js/views/rooms-avatars-view.js").read_text(encoding="utf-8")
        self.assertIn("vsPayload.failed_tracker_id", rav)
        self.assertIn("effMaxRetries", rav)


    def test_fix44_asr_loop_strict_no_hardcoded_fallback(self):
        from pathlib import Path

        p_rooms = Path("src/web/routes/post_rooms_and_updates.py").read_text(encoding="utf-8")
        self.assertIn('if not clean_txt and not _lib_asr and req_shadow_model != "from_library":', p_rooms)


    def test_fix45_saved_models_en_i18n_pills_and_key_count(self):
        import json
        from pathlib import Path

        pe = json.loads(Path("src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        for k in ("+ เสียงสด", "+ แชท", "+ ถอดเสียง", "+ ระบบ", "+ สร้างภาพ", "+ วิดีโอ", "✓ สร้างภาพ", "✓ วิดีโอ", "พักหลังสำเร็จ"):
            self.assertIn(k, pe)

        pi = Path("src/web/static/js/core/prisma-i18n.js").read_text(encoding="utf-8")
        self.assertIn("คีย์", pi)


    def test_fix46_room_prompt_scope_and_i18n_no_flicker(self):
        import tempfile
        from src.tools.registry import HERMES_UNIFIED_TOOLS, CORE_FAST_TOOLS
        from src.tools.memory_tools import MemoryTools, set_memory_tool_context
        from src.memory.room_prompt import read_room_prompt

        self.assertIn("manage_room_prompt", HERMES_UNIFIED_TOOLS)
        self.assertIn("manage_room_prompt", CORE_FAST_TOOLS)

        with tempfile.TemporaryDirectory() as tmp:
            mt = MemoryTools(tmp)
            prev = set_memory_tool_context("sess_room_46", "prisma")
            try:
                res = mt.manage_room_prompt(action="write", content="# Room 46 Rules\nUse TypeScript.", session_id="default")
            finally:
                set_memory_tool_context(prev[0], prev[1])
            self.assertIn("sess_room_46.md", res)
            self.assertNotIn("default.md", res)
            info = read_room_prompt(tmp, "sess_room_46", "prisma")
            self.assertIn("Use TypeScript.", info["content"])

        pi = Path("src/web/static/js/core/prisma-i18n.js").read_text(encoding="utf-8")
        self.assertIn("tr(text) {", pi)
        self.assertIn("Thinking & processing (round $1)", pi)

        cev = Path("src/web/static/js/views/chat-execution-view.js").read_text(encoding="utf-8")
        self.assertIn("function _execTr(", cev)
        self.assertIn("ri-arrow-up-s-line", cev)


    def test_fix47_timeline_tool_feed_and_yesterday_i18n(self):
        import json
        pe = json.loads(Path("src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        for k in ("ได้รับผลลัพธ์เครื่องมือแล้ว กำลังดำเนินการต่อ...", "เปิดอ่านโค้ดในไฟล์", "แก้ไขไฟล์โค้ดอย่างระมัดระวัง", "เมื่อสักครู่"):
            self.assertIn(k, pe)

        pi = Path("src/web/static/js/core/prisma-i18n.js").read_text(encoding="utf-8")
        self.assertIn("Yesterday $1", pi)
        self.assertIn("Done: $1 ($2 ms)", pi)
        self.assertIn("Processing tool results", pi)


    def test_fix48_room_prompt_modal_copy_ctrl_a_and_ai_assist(self):
        dlg = Path("src/web/static/js/components/dialogs-and-menus.js").read_text(encoding="utf-8")
        self.assertIn("roomPromptCopyBtn", dlg)
        self.assertIn("roomPromptAiToggleBtn", dlg)
        self.assertIn("roomPromptAiPanel", dlg)
        self.assertIn("ta.select()", dlg)
        self.assertIn("/prompt/assist", dlg)

        post_c = Path("src/web/routes/post_chat_and_execution.py").read_text(encoding="utf-8")
        self.assertIn("/prompt/assist$", post_c)
        self.assertIn("get_profile_summarize_fn", post_c)


    def test_fix49_room_prompt_assist_persistent_history(self):
        import tempfile
        from src.memory.room_prompt import (
            append_room_prompt_assist_turn,
            clear_room_prompt_assist_history,
            read_room_prompt_assist_history,
        )

        with tempfile.TemporaryDirectory() as tmp:
            h1 = append_room_prompt_assist_turn(tmp, "sess_49", "prisma", "Make it stricter", "Updated!", "# Strict")
            self.assertEqual(len(h1), 2)
            h2 = read_room_prompt_assist_history(tmp, "sess_49", "prisma")
            self.assertEqual(h2[1]["updated_prompt"], "# Strict")
            clear_room_prompt_assist_history(tmp, "sess_49", "prisma")
            self.assertEqual(read_room_prompt_assist_history(tmp, "sess_49", "prisma"), [])


    def test_fix50_room_prompt_ai_history_collapse_and_expand(self):
        dlg = Path("src/web/static/js/components/dialogs-and-menus.js").read_text(encoding="utf-8")
        self.assertIn("roomPromptAiHistToggleBtn", dlg)
        self.assertIn("roomPromptAiExpandBtn", dlg)
        self.assertIn("syncHistControls", dlg)

if __name__ == "__main__":
    unittest.main()
