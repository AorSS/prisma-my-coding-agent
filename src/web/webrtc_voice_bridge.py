"""Prisma v250: Real Python aiortc WebRTC Audio Bridge for Native Mobile/Desktop AEC3.

Routes Gemini Live 24kHz PCM audio through a genuine remote RTCPeerConnection
(over Tailscale/LAN direct UDP + Opus) so Android/iOS/Desktop Chrome engages
full OS-level Hardware + C++ WebRTC AEC3 on the microphone track.

Gracefully degrades (WEBRTC_AVAILABLE = False) when aiortc/av are not installed.
"""

from __future__ import annotations

import array
import asyncio
from fractions import Fraction
import json
import logging
import struct
import threading
import time
import uuid
from typing import Any

logger = logging.getLogger(__name__)

WEBRTC_AVAILABLE = False
AIORTC_VERSION = ""
AV_VERSION = ""
_IMPORT_ERROR = ""

try:
    import aiortc  # type: ignore
    from aiortc import MediaStreamTrack, RTCPeerConnection, RTCSessionDescription  # type: ignore
    import av  # type: ignore
    import numpy as np  # type: ignore

    WEBRTC_AVAILABLE = True
    AIORTC_VERSION = str(getattr(aiortc, "__version__", "unknown"))
    AV_VERSION = str(getattr(av, "__version__", "unknown"))
except ImportError as _imp_err:
    aiortc = None  # type: ignore
    MediaStreamTrack = object  # type: ignore
    RTCPeerConnection = None  # type: ignore
    RTCSessionDescription = None  # type: ignore
    av = None  # type: ignore
    np = None  # type: ignore
    _IMPORT_ERROR = str(_imp_err)


SAMPLE_RATE_OUT = 48000
SAMPLES_PER_FRAME = 960  # 20ms @ 48kHz (Opus native frame size)
BYTES_PER_FRAME = SAMPLES_PER_FRAME * 2  # int16 mono
MAX_BUFFER_SECONDS = 300


def resample_pcm16_to_48k(pcm_bytes: bytes, in_rate: int = 24000, gain: float = 1.0) -> bytes:
    """Resample mono Int16 little-endian PCM from in_rate to 48000Hz with gain & clipping."""
    if not pcm_bytes:
        return b""
    usable = len(pcm_bytes) - (len(pcm_bytes) % 2)
    if usable <= 0:
        return b""
    raw = pcm_bytes[:usable]
    eff_rate = int(in_rate) if 8000 <= int(in_rate) <= 96000 else 24000
    eff_gain = max(0.1, min(2.5, float(gain)))

    if np is not None:
        samples = np.frombuffer(raw, dtype="<i2").astype(np.float32)
        if eff_rate != SAMPLE_RATE_OUT and samples.size > 3:
            if eff_rate * 2 == SAMPLE_RATE_OUT:
                # v264: 4-tap Catmull-Rom cubic 2x upsampler (eliminates linear-interp metallic aliasing!)
                p = np.pad(samples, (1, 2), mode="edge")
                mid = -0.0625 * p[:-3] + 0.5625 * p[1:-2] + 0.5625 * p[2:-1] - 0.0625 * p[3:]
                up = np.empty(samples.size * 2, dtype=np.float32)
                up[0::2] = samples
                up[1::2] = mid
                up[-1] = samples[-1]
                samples = up
            else:
                out_len = max(1, int(round(samples.size * SAMPLE_RATE_OUT / eff_rate)))
                x_old = np.linspace(0.0, 1.0, samples.size, dtype=np.float32)
                x_new = np.linspace(0.0, 1.0, out_len, dtype=np.float32)
                samples = np.interp(x_new, x_old, samples).astype(np.float32)
        elif eff_rate != SAMPLE_RATE_OUT and samples.size > 1:
            out_len = max(1, int(round(samples.size * SAMPLE_RATE_OUT / eff_rate)))
            x_old = np.linspace(0.0, 1.0, samples.size, dtype=np.float32)
            x_new = np.linspace(0.0, 1.0, out_len, dtype=np.float32)
            samples = np.interp(x_new, x_old, samples).astype(np.float32)
        if abs(eff_gain - 1.0) > 1e-3:
            samples *= eff_gain
        # v264: Studio soft-knee tanh limiter above 0.88 full-scale (prevents harsh metallic clipping!)
        norm = samples / 32768.0
        knee = 0.88
        headroom = 1.001 - knee
        over = np.abs(norm) > knee
        if np.any(over):
            sign = np.sign(norm[over])
            excess = (np.abs(norm[over]) - knee) / headroom
            norm[over] = sign * (knee + headroom * np.tanh(excess))
        samples = np.clip(np.rint(norm * 32768.0), -32768.0, 32767.0)
        return samples.astype("<i2").tobytes()

    # Pure-Python fallback (used in unit tests when numpy is absent)
    in_arr = array.array("h")
    in_arr.frombytes(raw)
    n_in = len(in_arr)
    if n_in == 0:
        return b""
    if eff_rate == SAMPLE_RATE_OUT:
        out_arr = array.array(
            "h",
            (max(-32768, min(32767, int(round(s * eff_gain)))) for s in in_arr),
        )
        return out_arr.tobytes()

    out_len = max(1, int(round(n_in * SAMPLE_RATE_OUT / eff_rate)))
    out_arr = array.array("h", [0] * out_len)
    if n_in == 1:
        val = max(-32768, min(32767, int(round(in_arr[0] * eff_gain))))
        for i in range(out_len):
            out_arr[i] = val
        return out_arr.tobytes()

    scale = (n_in - 1) / max(1, out_len - 1)
    for i in range(out_len):
        pos = i * scale
        idx = int(pos)
        frac = pos - idx
        s0 = in_arr[idx]
        s1 = in_arr[idx + 1] if idx + 1 < n_in else s0
        interp = (s0 + (s1 - s0) * frac) * eff_gain
        out_arr[i] = max(-32768, min(32767, int(round(interp))))
    return out_arr.tobytes()




def enhance_opus_sdp(sdp: str) -> str:
    """v264: Upgrade WebRTC Opus fmtp line to 48kHz Fullband 128kbps stereo (zero narrowband VOIP tinny sound)."""
    import re as _re
    if not sdp:
        return sdp
    m_pt = _re.search(r"a=rtpmap:(\d+) opus/48000/2", sdp)
    if not m_pt:
        return sdp
    pt = m_pt.group(1)
    target_params = "minptime=10;useinbandfec=1;stereo=1;sprop-stereo=1;maxplaybackrate=48000;sprop-maxcapturerate=48000;maxaveragebitrate=128000;cbr=0"
    fmtp_re = _re.compile(rf"^(a=fmtp:{pt} )(.*)$", _re.MULTILINE)
    if fmtp_re.search(sdp):
        return fmtp_re.sub(rf"\g<1>{target_params}", sdp, count=1)
    return _re.sub(rf"(a=rtpmap:{pt} opus/48000/2\r?\n)", rf"\g<1>a=fmtp:{pt} {target_params}\r\n", sdp, count=1)


if WEBRTC_AVAILABLE:

    class PrismaPcmOutputTrack(MediaStreamTrack):  # type: ignore[misc]
        """48kHz mono 20ms Opus-ready AudioTrack fed by Gemini Live PCM chunks."""

        kind = "audio"

        def __init__(self) -> None:
            super().__init__()
            self._buf = bytearray()
            self._buf_lock = threading.Lock()
            self._max_bytes = SAMPLE_RATE_OUT * 2 * MAX_BUFFER_SECONDS
            self._gain = 1.0
            self._start: float | None = None
            self._timestamp = 0

        def set_gain(self, value: float) -> None:
            self._gain = max(0.2, min(2.5, float(value)))

        def push_pcm(self, pcm_bytes: bytes, in_rate: int = 24000) -> None:
            resampled = resample_pcm16_to_48k(pcm_bytes, in_rate=in_rate, gain=self._gain)
            if not resampled:
                return
            with self._buf_lock:
                self._buf.extend(resampled)
                overflow = len(self._buf) - self._max_bytes
                if overflow > 0:
                    overflow -= (overflow % 2)
                    if overflow > 0:
                        del self._buf[:overflow]

        def flush(self) -> None:
            with self._buf_lock:
                self._buf.clear()

        def queued_ms(self) -> int:
            with self._buf_lock:
                return int(round((len(self._buf) / (SAMPLE_RATE_OUT * 2)) * 1000))

        async def recv(self) -> Any:
            if self.readyState != "live":
                raise RuntimeError("PrismaPcmOutputTrack ended")
            now = time.monotonic()
            if self._start is None:
                self._start = now
                self._timestamp = 0
            else:
                self._timestamp += SAMPLES_PER_FRAME
                target = self._start + (self._timestamp / SAMPLE_RATE_OUT)
                wait = target - now
                if wait > 0:
                    await asyncio.sleep(wait)

            with self._buf_lock:
                if len(self._buf) >= BYTES_PER_FRAME:
                    chunk = bytes(self._buf[:BYTES_PER_FRAME])
                    del self._buf[:BYTES_PER_FRAME]
                elif len(self._buf) > 0:
                    chunk = bytes(self._buf) + b"\x00" * (BYTES_PER_FRAME - len(self._buf))
                    self._buf.clear()
                else:
                    chunk = b"\x00" * BYTES_PER_FRAME

            mono = np.frombuffer(chunk, dtype="<i2")
            stereo = np.repeat(mono, 2).reshape(1, SAMPLES_PER_FRAME * 2)
            frame = av.AudioFrame.from_ndarray(stereo, format="s16", layout="stereo")
            frame.sample_rate = SAMPLE_RATE_OUT
            frame.pts = self._timestamp
            frame.time_base = Fraction(1, SAMPLE_RATE_OUT)
            return frame

    class ScreenVideoTrack(MediaStreamTrack):  # type: ignore[misc]
        """Adaptive-FPS 1280x720 desktop video track for optional WebRTC Stage live viewing."""

        kind = "video"

        def __init__(self, fps: float = 10.0) -> None:
            super().__init__()
            self._fps = max(1.0, min(15.0, float(fps)))
            self._start: float | None = None
            self._frame_idx = 0
            self._adapter = None

        async def recv(self) -> Any:
            if self.readyState != "live":
                raise RuntimeError("ScreenVideoTrack ended")
            now = time.monotonic()
            if self._start is None:
                self._start = now
                self._frame_idx = 0
            else:
                self._frame_idx += 1
                target = self._start + (self._frame_idx / self._fps)
                wait = target - now
                if wait > 0:
                    await asyncio.sleep(wait)

            if self._adapter is None:
                from src.tools.desktop_os_adapter import DesktopOSAdapter
                self._adapter = DesktopOSAdapter()

            try:
                import base64 as _b64
                import io as _io
                from PIL import Image as _Image
                b64_str, _, _ = await asyncio.to_thread(
                    self._adapter.capture_screen,
                    draw_cursor=True,
                    draw_grid=False,
                    max_width=1280,
                    max_height=720,
                    quality=72,
                )
                img = _Image.open(_io.BytesIO(_b64.b64decode(b64_str))).convert("RGB")
                arr = np.asarray(img)
            except Exception as exc:
                logger.debug("ScreenVideoTrack fallback black frame: %s", exc)
                arr = np.zeros((720, 1280, 3), dtype=np.uint8)

            frame = av.VideoFrame.from_ndarray(arr, format="rgb24")
            frame.pts = self._frame_idx
            frame.time_base = Fraction(1, int(self._fps))
            return frame


class WebRTCVoiceBridgeManager:
    """Manages aiortc RTCPeerConnection sessions on a dedicated background asyncio loop."""

    MAX_SESSIONS = 4

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._init_lock = threading.Lock()
        self._sessions: dict[str, dict[str, Any]] = {}

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        with self._init_lock:
            if self._loop is not None and self._thread is not None and self._thread.is_alive():
                return self._loop
            loop = asyncio.new_event_loop()
            ready = threading.Event()

            def _runner() -> None:
                asyncio.set_event_loop(loop)
                ready.set()
                loop.run_forever()

            t = threading.Thread(target=_runner, name="prisma-webrtc-loop", daemon=True)
            t.start()
            ready.wait(timeout=3.0)
            self._loop = loop
            self._thread = t
            return loop

    def get_status(self) -> dict[str, Any]:
        return {
            "ok": True,
            "available": WEBRTC_AVAILABLE,
            "aiortc_version": AIORTC_VERSION,
            "av_version": AV_VERSION,
            "active_sessions": len(self._sessions),
            "error": "" if WEBRTC_AVAILABLE else _IMPORT_ERROR,
        }

    def handle_offer(self, sdp: str, sdp_type: str = "offer", client_id: str = "") -> dict[str, Any]:
        if not WEBRTC_AVAILABLE:
            return {
                "ok": False,
                "available": False,
                "error": f"aiortc is not installed on the server ({_IMPORT_ERROR})",
            }
        sdp_clean = str(sdp or "").strip()
        if not sdp_clean:
            return {"ok": False, "available": True, "error": "SDP offer is empty"}
        loop = self._ensure_loop()
        fut = asyncio.run_coroutine_threadsafe(
            self._async_handle_offer(sdp_clean, str(sdp_type or "offer"), str(client_id or "")),
            loop,
        )
        return fut.result(timeout=12.0)

    def close_session(self, session_id: str) -> dict[str, Any]:
        sid = str(session_id or "").strip()
        if not sid or sid not in self._sessions:
            return {"ok": True, "closed": False}
        loop = self._ensure_loop()
        fut = asyncio.run_coroutine_threadsafe(self._async_close_session(sid), loop)
        closed = fut.result(timeout=5.0)
        return {"ok": True, "closed": bool(closed)}

    async def _async_close_session(self, sid: str) -> bool:
        entry = self._sessions.pop(sid, None)
        if not entry:
            return False
        for task in entry.get("tasks", []):
            task.cancel()
        pc = entry.get("pc")
        if pc is not None:
            try:
                await pc.close()
            except Exception as err:
                logger.debug("WebRTC close error for %s: %s", sid, err)
        return True

    async def _prune_sessions(self) -> None:
        dead = [
            sid
            for sid, info in list(self._sessions.items())
            if getattr(info.get("pc"), "connectionState", "") in ("closed", "failed")
        ]
        for sid in dead:
            await self._async_close_session(sid)
        while len(self._sessions) >= self.MAX_SESSIONS:
            oldest = min(self._sessions.items(), key=lambda kv: kv[1].get("created_at", 0.0))[0]
            await self._async_close_session(oldest)

    async def _async_handle_offer(self, sdp: str, sdp_type: str, client_id: str) -> dict[str, Any]:
        await self._prune_sessions()
        sid = f"rtc_{uuid.uuid4().hex[:12]}"
        pc = RTCPeerConnection()
        out_track = PrismaPcmOutputTrack()
        tasks: list[asyncio.Task[Any]] = []
        self._sessions[sid] = {
            "pc": pc,
            "out_track": out_track,
            "client_id": client_id,
            "created_at": time.time(),
            "tasks": tasks,
        }

        async def _drain_incoming_track(track: Any) -> None:
            try:
                while True:
                    await track.recv()
            except asyncio.CancelledError:
                return
            except Exception as err:
                logger.debug("WebRTC incoming track ended (%s): %s", sid, err)

        @pc.on("track")
        def _on_track(track: Any) -> None:
            tasks.append(asyncio.create_task(_drain_incoming_track(track)))

        @pc.on("datachannel")
        def _on_datachannel(channel: Any) -> None:
            @channel.on("message")
            def _on_message(message: Any) -> None:
                if isinstance(message, (bytes, bytearray)) and len(message) >= 6:
                    in_rate = struct.unpack_from("<I", message, 0)[0]
                    out_track.push_pcm(bytes(message[4:]), in_rate=in_rate)
                elif isinstance(message, str):
                    try:
                        data = json.loads(message)
                    except json.JSONDecodeError:
                        return
                    cmd = str(data.get("cmd") or "").strip().lower()
                    if cmd == "flush":
                        out_track.flush()
                    elif cmd == "gain":
                        try:
                            out_track.set_gain(float(data.get("value", 1.65)))
                        except (TypeError, ValueError):
                            return
                    elif cmd == "ping":
                        try:
                            channel.send(
                                json.dumps(
                                    {
                                        "cmd": "pong",
                                        "ts": data.get("ts"),
                                        "queued_ms": out_track.queued_ms(),
                                    }
                                )
                            )
                        except Exception as err:
                            logger.debug("WebRTC pong send failed: %s", err)

        @pc.on("connectionstatechange")
        async def _on_state_change() -> None:
            if pc.connectionState in ("failed", "closed"):
                await self._async_close_session(sid)

        await pc.setRemoteDescription(RTCSessionDescription(sdp=enhance_opus_sdp(sdp), type=sdp_type))
        bound_audio = False
        for tr in pc.getTransceivers():
            if getattr(tr, "kind", "") == "audio" and getattr(tr, "sender", None) is not None:
                tr.sender.replaceTrack(out_track)
                tr.direction = "sendrecv"
                bound_audio = True
                break
        if not bound_audio:
            pc.addTrack(out_track)
        answer = await pc.createAnswer()
        if getattr(answer, 'sdp', None):
            answer = RTCSessionDescription(sdp=enhance_opus_sdp(answer.sdp), type=answer.type)
        await pc.setLocalDescription(answer)

        # Wait briefly for host ICE candidates (including Tailscale 100.x.x.x) to gather
        gather_deadline = time.monotonic() + 2.5
        while pc.iceGatheringState != "complete" and time.monotonic() < gather_deadline:
            await asyncio.sleep(0.04)

        return {
            "ok": True,
            "available": True,
            "session_id": sid,
            "sdp": enhance_opus_sdp(pc.localDescription.sdp),
            "type": pc.localDescription.type,
            "aiortc_version": AIORTC_VERSION,
            "av_version": AV_VERSION,
        }


WEBRTC_VOICE_BRIDGE = WebRTCVoiceBridgeManager()
