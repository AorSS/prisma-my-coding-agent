/* Prisma Engine: Native Gemini Live PCM Audio (16kHz In / 24kHz Out + Barge-In) */
// === PER-PROFILE DUAL-MODE VOICE SETTINGS + HANDS-FREE REAL-TIME VOICE ENGINE ===
let activeVoiceCfg = { mode: 'hybrid', lang: 'en-US', auto_speak: true, barge_in: true, model: 'gemini-3.8-live', provider: 'gemini_live', voice_name: 'Aoede' };

// === PRISMA v168: NATIVE GEMINI LIVE API WEBSOCKET ENGINE (16kHz PCM IN / 24kHz PCM OUT + BARGE-IN + TOOLS) ===
const prismaLiveEngine = {
  ws: null,
  connected: false,
  sessionSeq: 0,
  isSpeaking: false,
  jobsTimer: null,
  announcedJobs: new Set(),
  announcedApprovals: new Set(),
  pendingNotices: [],
  cachedJobs: [],
  capCtx: null,
  playCtx: null,
  stream: null,
  procNode: null,
  nextPlayTime: 0,
  activeSources: [],
  liveAssistantBubble: null,
  liveUserBubble: null,
  pendingUserText: '',
  pendingAssistantText: '',
  echoGuardUntil: 0,
  visualCards: [],
  visualIdx: 0,
  activeSessionId: '',
  activeProfileId: 'prisma',
};


async function _createPrismaMicWorkletNode(capCtx, onFloatFrame) {
  if (capCtx && capCtx.audioWorklet && typeof capCtx.audioWorklet.addModule === 'function' && typeof AudioWorkletNode === 'function') {
    try {
      const workletCode = `
        class PrismaMicProcessor extends AudioWorkletProcessor {
          constructor() {
            super();
            this._buf = new Float32Array(2048);
            this._pos = 0;
          }
          process(inputs) {
            const inp = inputs[0] && inputs[0][0];
            if (!inp || !inp.length) return true;
            for (let i = 0; i < inp.length; i++) {
              this._buf[this._pos++] = inp[i];
              if (this._pos >= 2048) {
                const chunk = this._buf;
                this._buf = new Float32Array(2048);
                this._pos = 0;
                this.port.postMessage(chunk, [chunk.buffer]);
              }
            }
            return true;
          }
        }
        registerProcessor('prisma-mic-processor', PrismaMicProcessor);
      `;
      const blob = new Blob([workletCode], { type: 'application/javascript' });
      const url = URL.createObjectURL(blob);
      try {
        await capCtx.audioWorklet.addModule(url);
      } finally {
        URL.revokeObjectURL(url);
      }
      const node = new AudioWorkletNode(capCtx, 'prisma-mic-processor', { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1 });
      node.port.onmessage = (e) => {
        if (e && e.data && e.data.length) onFloatFrame(e.data);
      };
      return node;
    } catch (_) {}
  }
  const proc = capCtx.createScriptProcessor(2048, 1, 1);
  proc.onaudioprocess = (ev) => {
    const ch = ev.inputBuffer.getChannelData(0);
    if (ch && ch.length) onFloatFrame(ch);
  };
  return proc;
}

function _downsampleTo16kInt16(float32Arr, inRate) {
  if (!float32Arr || !float32Arr.length) return new Int16Array(0);
  const outRate = 16000;
  if (inRate === outRate) {
    const out = new Int16Array(float32Arr.length);
    for (let i = 0; i < float32Arr.length; i++) {
      const s = Math.max(-1, Math.min(1, float32Arr[i]));
      out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return out;
  }
  // Anti-aliasing Hann-weighted low-pass decimation to 16kHz (eliminates metallic aliasing on Thai tones)
  const ratio = inRate / outRate;
  const newLen = Math.max(1, Math.floor(float32Arr.length / ratio));
  const out = new Int16Array(newLen);
  const radius = Math.max(1, Math.ceil(ratio));
  const maxIdx = float32Arr.length - 1;
  for (let i = 0; i < newLen; i++) {
    const center = i * ratio;
    const lo = Math.max(0, Math.floor(center - radius));
    const hi = Math.min(maxIdx, Math.ceil(center + radius));
    let wSum = 0, acc = 0;
    for (let j = lo; j <= hi; j++) {
      const dist = Math.abs(j - center) / (radius + 0.001);
      if (dist >= 1) continue;
      const w = 0.5 * (1 + Math.cos(Math.PI * dist));
      acc += float32Arr[j] * w;
      wSum += w;
    }
    const s = Math.max(-1, Math.min(1, wSum > 0 ? acc / wSum : (float32Arr[Math.min(maxIdx, Math.round(center))] || 0)));
    out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  return out;
}

function _int16ToBase64(int16Arr) {
  const bytes = new Uint8Array(int16Arr.buffer, int16Arr.byteOffset, int16Arr.byteLength);
  let bin = '';
  const step = 0x8000;
  for (let i = 0; i < bytes.length; i += step) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
  }
  return btoa(bin);
}

function _base64ToInt16(b64) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Int16Array(bytes.buffer);
}

function _stopLocalSourcesOnly() {
  prismaLiveEngine.activeSources.forEach(s => { try { s.stop(); } catch (_) {} });
  prismaLiveEngine.activeSources = [];
  prismaLiveEngine.nextPlayTime = 0;
}

function _stopLivePlaybackQueue() {
  _stopLocalSourcesOnly();
  prismaLiveEngine._turnAudioSink = '';
  prismaLiveEngine.isSpeaking = false;
  if (prismaLiveEngine._serverRtcSpeakTimer) {
    clearTimeout(prismaLiveEngine._serverRtcSpeakTimer);
    prismaLiveEngine._serverRtcSpeakTimer = null;
  }
  prismaLiveEngine._serverRtcQueuedUntil = 0;
  if (Array.isArray(prismaLiveEngine._serverRtcSendQueue)) prismaLiveEngine._serverRtcSendQueue.length = 0;
  if (prismaLiveEngine._serverRtcDrainTimer) {
    clearTimeout(prismaLiveEngine._serverRtcDrainTimer);
    prismaLiveEngine._serverRtcDrainTimer = null;
  }
  if (prismaLiveEngine._serverRtcDc && prismaLiveEngine._serverRtcDc.readyState === 'open') {
    try { prismaLiveEngine._serverRtcDc.send(JSON.stringify({ cmd: 'flush' })); } catch (_) {}
  }
  if (typeof _aecClearRefBuffer === 'function') _aecClearRefBuffer();
}

function isWebRtcAec3Enabled() {
  return (localStorage.getItem('prisma_voice_webrtc_aec3') !== '0') && (typeof RTCPeerConnection === 'function');
}

function _getOrCreateWebRtcAudioEl() {
  let el = document.getElementById('prismaWebRtcAecAudio');
  if (!el) {
    el = document.createElement('audio');
    el.id = 'prismaWebRtcAecAudio';
    el.autoplay = true;
    el.playsInline = true;
    el.setAttribute('playsinline', '');
    el.style.cssText = 'position:fixed;width:1px;height:1px;opacity:0.001;pointer-events:none;z-index:-1;left:-10px;top:-10px;';
    document.body.appendChild(el);
  }
  return el;
}

function unlockWebRtcAec3AudioEl() {
  try {
    const el = _getOrCreateWebRtcAudioEl();
    if (el && el.paused && !el.srcObject) {
      el.muted = true;
      const p = el.play();
      if (p && typeof p.catch === 'function') p.catch(() => {});
      el.muted = false;
    }
  } catch (_) {}
}

function _teardownLocalLoopbackOnly(preserveStream) {
  try { if (prismaLiveEngine._rtcPc1) prismaLiveEngine._rtcPc1.close(); } catch (_) {}
  try { if (prismaLiveEngine._rtcPc2) prismaLiveEngine._rtcPc2.close(); } catch (_) {}
  prismaLiveEngine._rtcPc1 = null;
  prismaLiveEngine._rtcPc2 = null;
  if (prismaLiveEngine._rtcDest && prismaLiveEngine._rtcDest.stream && prismaLiveEngine._rtcDest.stream !== preserveStream) {
    try { prismaLiveEngine._rtcDest.stream.getTracks().forEach(t => t.stop()); } catch (_) {}
    prismaLiveEngine._rtcDest = null;
  }
}

function _teardownServerWebRtcBridge() {
  prismaLiveEngine._serverWebRtcActive = false;
  prismaLiveEngine._serverRtcDcReady = false;
  prismaLiveEngine._serverRtcPlayReady = false;
  prismaLiveEngine._serverRtcWatchdogArmed = false;
  if (prismaLiveEngine._serverRtcWatchdogTimer) {
    clearTimeout(prismaLiveEngine._serverRtcWatchdogTimer);
    prismaLiveEngine._serverRtcWatchdogTimer = null;
  }
  if (prismaLiveEngine._serverRtcSpeakTimer) {
    clearTimeout(prismaLiveEngine._serverRtcSpeakTimer);
    prismaLiveEngine._serverRtcSpeakTimer = null;
  }
  prismaLiveEngine._serverRtcQueuedUntil = 0;
  try { if (prismaLiveEngine._serverRtcDc) prismaLiveEngine._serverRtcDc.close(); } catch (_) {}
  try { if (prismaLiveEngine._serverRtcPc) prismaLiveEngine._serverRtcPc.close(); } catch (_) {}
  prismaLiveEngine._serverRtcDc = null;
  prismaLiveEngine._serverRtcPc = null;
  const oldSid = prismaLiveEngine._serverRtcSessionId;
  prismaLiveEngine._serverRtcSessionId = '';
  if (oldSid && typeof api === 'function') {
    api('/api/voice/webrtc/close', { method: 'POST', body: JSON.stringify({ session_id: oldSid }) }).catch(() => {});
  }
}

function _teardownWebRtcAec3Loopback() {
  _teardownLocalLoopbackOnly(null);
  _teardownServerWebRtcBridge();
  const el = document.getElementById('prismaWebRtcAecAudio');
  if (el) {
    try { el.pause(); el.srcObject = null; } catch (_) {}
  }
}

async function _startServerWebRtcBridge(micStream, mySeq) {
  if (!isWebRtcAec3Enabled() || typeof api !== 'function') return false;
  try {
    const st = await api('/api/voice/webrtc/status');
    if (mySeq && mySeq !== prismaLiveEngine.sessionSeq) return false;
    if (!st || !st.available) return false;

    _teardownWebRtcAec3Loopback();
    const pc = new RTCPeerConnection({ iceServers: [] });
    prismaLiveEngine._serverRtcPc = pc;
    if (micStream && typeof micStream.getAudioTracks === 'function') {
      micStream.getAudioTracks().forEach(track => pc.addTrack(track, micStream));
    }
    const dc = pc.createDataChannel('prisma_audio', { ordered: true });
    dc.binaryType = 'arraybuffer';
    prismaLiveEngine._serverRtcDc = dc;

    const _syncServerRtcActive = () => {
      prismaLiveEngine._serverWebRtcActive = !!(
        prismaLiveEngine._serverRtcDcReady &&
        prismaLiveEngine._serverRtcPlayReady &&
        dc.readyState === 'open'
      );
    };

    pc.ontrack = (ev) => {
      if (mySeq && mySeq !== prismaLiveEngine.sessionSeq) return;
      const audioEl = _getOrCreateWebRtcAudioEl();
      audioEl.muted = false;
      audioEl.volume = 1.0;
      audioEl.srcObject = (ev.streams && ev.streams[0]) ? ev.streams[0] : new MediaStream([ev.track]);
      const p = audioEl.play();
      if (p && typeof p.then === 'function') {
        p.then(() => {
          if (mySeq && mySeq !== prismaLiveEngine.sessionSeq) return;
          prismaLiveEngine._serverRtcPlayReady = true;
          _syncServerRtcActive();
        }).catch(() => {
          prismaLiveEngine._serverRtcPlayReady = false;
          prismaLiveEngine._serverWebRtcActive = false;
        });
      } else {
        prismaLiveEngine._serverRtcPlayReady = !audioEl.paused;
        _syncServerRtcActive();
      }
    };

    dc.onopen = () => {
      if (mySeq && mySeq !== prismaLiveEngine.sessionSeq) return;
      prismaLiveEngine._serverRtcDcReady = true;
      _syncServerRtcActive();
      try {
        dc.send(JSON.stringify({ cmd: 'gain', value: prismaLiveEngine.speakerBoost !== false ? 1.22 : 1.0 }));
      } catch (_) {}
    };
    dc.onclose = () => {
      if (prismaLiveEngine._serverRtcDc === dc) prismaLiveEngine._serverWebRtcActive = false;
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === 'failed' || pc.connectionState === 'closed') {
        if (prismaLiveEngine._serverRtcPc === pc) prismaLiveEngine._serverWebRtcActive = false;
      }
    };

    const offer = await pc.createOffer({ offerToReceiveAudio: true });
    if (offer && offer.sdp) {
      const mOp = offer.sdp.match(/a=rtpmap:(\d+) opus\/48000\/2/);
      if (mOp) {
        const pt = mOp[1];
        const params = 'minptime=10;useinbandfec=1;stereo=1;sprop-stereo=1;maxplaybackrate=48000;sprop-maxcapturerate=48000;maxaveragebitrate=128000;cbr=0';
        const fmtpRe = new RegExp(`^(a=fmtp:${pt} ).*$`, 'm');
        offer.sdp = fmtpRe.test(offer.sdp)
          ? offer.sdp.replace(fmtpRe, `$1${params}`)
          : offer.sdp.replace(new RegExp(`(a=rtpmap:${pt} opus\\/48000\\/2\r?\n)`), `$1a=fmtp:${pt} ${params}\r\n`);
      }
    }
    await pc.setLocalDescription(offer);
    await new Promise(resolve => {
      if (pc.iceGatheringState === 'complete') return resolve();
      const timer = setTimeout(resolve, 1200);
      pc.addEventListener('icegatheringstatechange', () => {
        if (pc.iceGatheringState === 'complete') {
          clearTimeout(timer);
          resolve();
        }
      });
    });
    if (mySeq && mySeq !== prismaLiveEngine.sessionSeq) {
      _teardownWebRtcAec3Loopback();
      return false;
    }

    const ans = await api('/api/voice/webrtc/offer', {
      method: 'POST',
      body: JSON.stringify({
        sdp: pc.localDescription.sdp,
        type: pc.localDescription.type,
        client_id: prismaLiveEngine.activeSessionId || 'web',
      }),
    });
    if (!ans || !ans.ok || !ans.sdp) {
      _teardownWebRtcAec3Loopback();
      return false;
    }
    prismaLiveEngine._serverRtcSessionId = ans.session_id || '';
    await pc.setRemoteDescription(new RTCSessionDescription({ type: ans.type || 'answer', sdp: ans.sdp }));
    return true;
  } catch (_) {
    prismaLiveEngine._serverWebRtcActive = false;
    return false;
  }
}

async function _startWebRtcAec3Loopback(destStream, mySeq) {
  _teardownLocalLoopbackOnly(destStream);
  const pc1 = new RTCPeerConnection();
  const pc2 = new RTCPeerConnection();
  prismaLiveEngine._rtcPc1 = pc1;
  prismaLiveEngine._rtcPc2 = pc2;
  pc1.onicecandidate = (e) => { if (e.candidate) pc2.addIceCandidate(e.candidate).catch(() => {}); };
  pc2.onicecandidate = (e) => { if (e.candidate) pc1.addIceCandidate(e.candidate).catch(() => {}); };
  pc2.ontrack = (ev) => {
    if (mySeq && mySeq !== prismaLiveEngine.sessionSeq) return;
    const audioEl = _getOrCreateWebRtcAudioEl();
    audioEl.muted = false;
    audioEl.volume = 1.0;
    audioEl.srcObject = (ev.streams && ev.streams[0]) ? ev.streams[0] : new MediaStream([ev.track]);
    const p = audioEl.play();
    if (p && typeof p.catch === 'function') {
      p.catch(() => {
        // Fallback to direct AudioContext.destination if mobile autoplay blocks <audio>
        if (prismaLiveEngine._outComp && prismaLiveEngine.outGainCtx) {
          try {
            prismaLiveEngine._outComp.disconnect();
            prismaLiveEngine._outComp.connect(prismaLiveEngine.outGainCtx.destination);
            prismaLiveEngine._outChainWebRtc = false;
          } catch (_) {}
        }
      });
    }
  };
  const _upgradeOpusSdp = (sdpStr) => {
    if (!sdpStr) return sdpStr;
    const mOp = sdpStr.match(/a=rtpmap:(\d+) opus\/48000\/2/);
    if (!mOp) return sdpStr;
    const pt = mOp[1];
    const params = 'minptime=10;useinbandfec=1;stereo=1;sprop-stereo=1;maxplaybackrate=48000;sprop-maxcapturerate=48000;maxaveragebitrate=128000;cbr=0';
    const fmtpRe = new RegExp(`^(a=fmtp:${pt} ).*$`, 'm');
    return fmtpRe.test(sdpStr)
      ? sdpStr.replace(fmtpRe, `$1${params}`)
      : sdpStr.replace(new RegExp(`(a=rtpmap:${pt} opus\\/48000\\/2\r?\n)`), `$1a=fmtp:${pt} ${params}\r\n`);
  };
  destStream.getAudioTracks().forEach(track => pc1.addTrack(track, destStream));
  const offer = await pc1.createOffer();
  if (offer && offer.sdp) offer.sdp = _upgradeOpusSdp(offer.sdp);
  await pc1.setLocalDescription(offer);
  await pc2.setRemoteDescription(offer);
  const answer = await pc2.createAnswer();
  if (answer && answer.sdp) answer.sdp = _upgradeOpusSdp(answer.sdp);
  await pc2.setLocalDescription(answer);
  await pc1.setRemoteDescription(answer);
}

function _ensureLiveAudioOutputChain(ctx) {
  const serverRtcInUse = !!(prismaLiveEngine._serverRtcPc || prismaLiveEngine._serverWebRtcActive);
  const headphoneOn = (typeof localStorage !== 'undefined') && (localStorage.getItem('prisma_voice_headphone') === '1');
  const wantWebRtc = !headphoneOn && !serverRtcInUse && isWebRtcAec3Enabled() && typeof ctx.createMediaStreamDestination === 'function';
  if (!prismaLiveEngine.outGain || prismaLiveEngine.outGainCtx !== ctx || prismaLiveEngine._outChainWebRtc !== wantWebRtc) {
    _teardownLocalLoopbackOnly(null);
    const gain = ctx.createGain();
    gain.gain.value = prismaLiveEngine.speakerBoost !== false ? 1.15 : 1.0;
    // Transparent Studio Peak Limiter (flat frequency response, zero narrowband walkie-talkie EQ/compression)
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -2;
    comp.knee.value = 6;
    comp.ratio.value = 3.0;
    comp.attack.value = 0.003;
    comp.release.value = 0.1;
    gain.connect(comp);
    prismaLiveEngine._outComp = comp;
    if (wantWebRtc) {
      // v249: Route AI audio through Local Loopback RTCPeerConnection so Chrome's native C++ WebRTC AEC3
      // receives the exact speaker reference and cancels 95-99% of echo (same technique as ChatGPT Web / Meet!)
      try {
        const dest = ctx.createMediaStreamDestination();
        comp.connect(dest);
        prismaLiveEngine._rtcDest = dest;
        prismaLiveEngine._outChainWebRtc = true;
        _startWebRtcAec3Loopback(dest.stream, prismaLiveEngine.sessionSeq).catch(() => {
          try { comp.disconnect(); comp.connect(ctx.destination); } catch (_) {}
          prismaLiveEngine._outChainWebRtc = false;
        });
      } catch (_) {
        comp.connect(ctx.destination);
        prismaLiveEngine._outChainWebRtc = false;
      }
    } else {
      comp.connect(ctx.destination);
      prismaLiveEngine._outChainWebRtc = false;
    }
    prismaLiveEngine.outGain = gain;
    prismaLiveEngine.outGainCtx = ctx;
  }
  return prismaLiveEngine.outGain;
}

function toggleVoiceSpeakerBoost() {
  prismaLiveEngine.speakerBoost = prismaLiveEngine.speakerBoost === false;
  if (prismaLiveEngine.outGain) {
    prismaLiveEngine.outGain.gain.value = prismaLiveEngine.speakerBoost ? 1.25 : 1.0;
  }
  if (prismaLiveEngine._serverRtcDc && prismaLiveEngine._serverRtcDc.readyState === 'open') {
    try { prismaLiveEngine._serverRtcDc.send(JSON.stringify({ cmd: 'gain', value: prismaLiveEngine.speakerBoost ? 1.22 : 1.0 })); } catch (_) {}
  }

  const btn = document.getElementById('voiceSpeakerBtn');
  if (btn) {
    btn.classList.toggle('mic-on', prismaLiveEngine.speakerBoost);
    btn.innerHTML = prismaLiveEngine.speakerBoost ? '<i class="ri-volume-up-line"></i>' : '<i class="ri-volume-mute-line"></i>';
  }
  toast(prismaLiveEngine.speakerBoost ? 'Speaker boost enabled' : 'Normal speaker volume', 'info');
}

function _playLivePcm24k(b64Data, mimeType) {
  if (!b64Data) return;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return;
  let pcmRate = 24000;
  if (mimeType) {
    const rm = String(mimeType).match(/rate=(\d+)/i);
    if (rm) {
      const parsed = parseInt(rm[1], 10);
      if (parsed >= 8000 && parsed <= 96000) pcmRate = parsed;
    }
  }
  if (!prismaLiveEngine.playCtx) {
    // v181: Match 24kHz PCM sampleRate directly so WebAudio avoids cross-rate resampling seams
    try {
      prismaLiveEngine.playCtx = new AudioCtx({ sampleRate: pcmRate, latencyHint: 'playback' });
    } catch (_) {
      try { prismaLiveEngine.playCtx = new AudioCtx({ latencyHint: 'playback' }); } catch (_) { prismaLiveEngine.playCtx = new AudioCtx(); }
    }
  }
  const ctx = prismaLiveEngine.playCtx;
  if (ctx.state === 'suspended') ctx.resume().catch(() => {});
  const int16 = _base64ToInt16(b64Data);
  if (!int16.length) return;

  // v253: Strict Single-Sink Lock per turn — prevents dual-voice overlap between Python WebRTC and local WebAudio
  const _serverReadyNow = !!(prismaLiveEngine._serverWebRtcActive && prismaLiveEngine._serverRtcDc && prismaLiveEngine._serverRtcDc.readyState === 'open');
  if (!prismaLiveEngine._turnAudioSink) {
    prismaLiveEngine._turnAudioSink = _serverReadyNow ? 'server_rtc' : 'local_wa';
  }
  const _useServerSink = (prismaLiveEngine._turnAudioSink === 'server_rtc') && _serverReadyNow;

  // v250/v251/v253: Stream 24kHz PCM in <=8KB SCTP-safe chunks to Python aiortc WebRTC Server Bridge + inbound-rtp silence watchdog
  if (_useServerSink) {
    if (prismaLiveEngine.activeSources.length) _stopLocalSourcesOnly();
    try {
      const pcmBytes = new Uint8Array(int16.buffer, int16.byteOffset, int16.byteLength);
      const MAX_DC_PCM_BYTES = 8192;
      if (!Array.isArray(prismaLiveEngine._serverRtcSendQueue)) prismaLiveEngine._serverRtcSendQueue = [];
      for (let off = 0; off < pcmBytes.byteLength; off += MAX_DC_PCM_BYTES) {
        const slice = pcmBytes.subarray(off, Math.min(pcmBytes.byteLength, off + MAX_DC_PCM_BYTES));
        const pkt = new Uint8Array(4 + slice.byteLength);
        new DataView(pkt.buffer).setUint32(0, pcmRate, true);
        pkt.set(slice, 4);
        prismaLiveEngine._serverRtcSendQueue.push(pkt.buffer);
      }
      const _drainServerRtc = () => {
        const dc = prismaLiveEngine._serverRtcDc;
        const q = prismaLiveEngine._serverRtcSendQueue;
        if (!dc || dc.readyState !== 'open' || !Array.isArray(q) || !q.length) return;
        const HIGH_WATER = 131072; // 128KB SCTP pacing ceiling prevents long-reply DataChannel overflow!
        while (q.length && dc.bufferedAmount < HIGH_WATER) {
          dc.send(q.shift());
        }
        if (q.length && !prismaLiveEngine._serverRtcDrainTimer) {
          prismaLiveEngine._serverRtcDrainTimer = setTimeout(() => {
            prismaLiveEngine._serverRtcDrainTimer = null;
            _drainServerRtc();
          }, 18);
        }
      };
      _drainServerRtc();
      if (!prismaLiveEngine._serverRtcWatchdogArmed && prismaLiveEngine._serverRtcPc) {
        prismaLiveEngine._serverRtcWatchdogArmed = true;
        const _pcRef = prismaLiveEngine._serverRtcPc;
        prismaLiveEngine._serverRtcWatchdogTimer = setTimeout(async () => {
          if (prismaLiveEngine._serverRtcPc !== _pcRef || !prismaLiveEngine._serverWebRtcActive) return;
          try {
            const el = document.getElementById('prismaWebRtcAecAudio');
            let rxBytes = 0;
            if (typeof _pcRef.getStats === 'function') {
              const stats = await _pcRef.getStats();
              stats.forEach(r => {
                if (r.type === 'inbound-rtp' && (r.kind === 'audio' || r.mediaType === 'audio')) {
                  rxBytes += (r.bytesReceived || 0);
                }
              });
            }
            if (rxBytes === 0 || !el || el.paused) {
              // Server WebRTC audio not flowing -> flush server buffer & fall back cleanly to local audio (zero overlap)
              prismaLiveEngine._serverWebRtcActive = false;
              prismaLiveEngine._turnAudioSink = 'local_wa';
              if (prismaLiveEngine._serverRtcDc && prismaLiveEngine._serverRtcDc.readyState === 'open') {
                try { prismaLiveEngine._serverRtcDc.send(JSON.stringify({ cmd: 'flush' })); } catch (_) {}
              }
            }
          } catch (_) {
            prismaLiveEngine._serverWebRtcActive = false;
          }
        }, 1800);
      }
      const durMs = Math.round((int16.length / pcmRate) * 1000);
      const nowMs = Date.now();
      const endMs = Math.max(nowMs, prismaLiveEngine._serverRtcQueuedUntil || nowMs) + durMs;
      prismaLiveEngine._serverRtcQueuedUntil = endMs;
      prismaLiveEngine.isSpeaking = true;
      prismaLiveEngine.echoGuardUntil = endMs + 260;
      if (prismaLiveEngine._serverRtcSpeakTimer) clearTimeout(prismaLiveEngine._serverRtcSpeakTimer);
      prismaLiveEngine._serverRtcSpeakTimer = setTimeout(() => {
        if (Date.now() >= (prismaLiveEngine._serverRtcQueuedUntil || 0) - 20) {
          prismaLiveEngine.isSpeaking = false;
        }
      }, Math.max(120, endMs - nowMs + 80));
      return;
    } catch (_) {
      prismaLiveEngine._serverWebRtcActive = false;
      prismaLiveEngine._turnAudioSink = 'local_wa';
      if (prismaLiveEngine._serverRtcDc && prismaLiveEngine._serverRtcDc.readyState === 'open') {
        try { prismaLiveEngine._serverRtcDc.send(JSON.stringify({ cmd: 'flush' })); } catch (_) {}
      }
    }
  }
  const float32 = new Float32Array(int16.length);
  for (let i = 0; i < int16.length; i++) float32[i] = int16[i] / 32768.0;

  const nowT = ctx.currentTime;
  const isNewBurst = !(prismaLiveEngine.nextPlayTime && prismaLiveEngine.nextPlayTime > nowT + 0.008);
  // 2ms soft ramp on burst onset prevents click/pop on mobile speaker without dulling continuous speech
  if (isNewBurst && float32.length > 64) {
    const fadeN = Math.min(48, Math.floor(float32.length * 0.15));
    for (let i = 0; i < fadeN; i++) float32[i] *= (i / fadeN);
  }
  const buf = ctx.createBuffer(1, float32.length, pcmRate);
  buf.getChannelData(0).set(float32);
  const src = ctx.createBufferSource();
  src.buffer = buf;
  const outNode = _ensureLiveAudioOutputChain(ctx);
  src.connect(outNode);
  // v247: Adaptive Network Jitter Buffer (RFC 3550 EWMA) on top of 95ms base prevents bursty audio stalls
  const _pktNowMs = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
  if (prismaLiveEngine._lastAudioPktMs) {
    const _iat = Math.max(0, _pktNowMs - prismaLiveEngine._lastAudioPktMs);
    if (_iat < 1200) {
      const _dev = Math.abs(_iat - (prismaLiveEngine._avgAudioIatMs || _iat));
      prismaLiveEngine._avgAudioIatMs = (prismaLiveEngine._avgAudioIatMs || _iat) * 0.85 + _iat * 0.15;
      prismaLiveEngine._netJitterMs = (prismaLiveEngine._netJitterMs || 0) * 0.88 + _dev * 0.12;
    }
  }
  prismaLiveEngine._lastAudioPktMs = _pktNowMs;
  const _extraJitterSec = Math.min(0.165, Math.max(0, ((prismaLiveEngine._netJitterMs || 0) - 25) / 1000));
  const startAt = isNewBurst ? (nowT + 0.095 + _extraJitterSec) : prismaLiveEngine.nextPlayTime;
  src.start(startAt);
  if (typeof _aecPushRefPcm === 'function') _aecPushRefPcm(float32, pcmRate, Math.max(0, startAt - nowT));
  prismaLiveEngine.nextPlayTime = startAt + buf.duration;
  prismaLiveEngine.activeSources.push(src);
  src.onended = () => {
    prismaLiveEngine.activeSources = prismaLiveEngine.activeSources.filter(x => x !== src);
    if (!prismaLiveEngine.activeSources.length) {
      prismaLiveEngine.isSpeaking = false;
      const isMob = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '');
      prismaLiveEngine.echoGuardUntil = Date.now() + (isMob ? 650 : 380);
      setTimeout(_flushPendingVoiceNotices, 350);
    }
  };
}

function _appendLiveTranscript(role, chunk, reset) {
  if (!chunk) return;
  if (role === 'user') {
    chunk = String(chunk).replace(/[\u0600-\u06FF\u0900-\u097F\u0980-\u0D7F\u0400-\u04FF]+/g, '').trim();
    const isEuroHalluc = /[¿¡ñáéíóúüàèìòùç]/i.test(chunk) || ((typeof activeVoiceCfg === 'undefined' || (activeVoiceCfg.lang || 'en-US').startsWith('th')) && chunk.length > 20 && !/[\u0E00-\u0E7F]/.test(chunk) && /\b(?:noticias|relacionadas|políticas|generales|gracias|hola|cómo|qué|para|con|las|los|una|por|estás|buenos)\b/i.test(chunk));
    if (!chunk || isEuroHalluc) return;
    prismaLiveEngine.pendingUserText = reset ? chunk : (prismaLiveEngine.pendingUserText + chunk);
  } else {
    prismaLiveEngine.pendingAssistantText = reset ? chunk : (prismaLiveEngine.pendingAssistantText + chunk);
  }
  const box = document.getElementById('voiceChatMsgs');
  if (!box) return;
  const key = role === 'user' ? 'liveUserBubble' : 'liveAssistantBubble';
  if (reset || !prismaLiveEngine[key]) {
    const el = document.createElement('div');
    el.className = 'dock-msg ' + (role === 'user' ? 'user' : 'assistant');
    el.textContent = '🎙️ ' + chunk;
    if (role === 'user' && Array.isArray(window.voicePendingImages) && window.voicePendingImages.length) {
      const spokenImgs = [...window.voicePendingImages];
      window.voicePendingImages = [];
      if (typeof renderVoiceAttachments === 'function') renderVoiceAttachments();
      if (typeof _attachImagesToVoiceBubble === 'function') _attachImagesToVoiceBubble(el, spokenImgs);
    }
    box.appendChild(el);
    prismaLiveEngine[key] = el;
  } else {
    prismaLiveEngine[key].textContent += chunk;
  }
  box.scrollTop = box.scrollHeight;
}

function _looksLikeGarbledThaiAsr(txt) {
  const s = String(txt || '').trim();
  if (!s || s.length < 4) return true;
  if (/^([a-zA-Z])\1{1,6}[\s?!.,]*$/.test(s)) return true;
  if (/[\u0600-\u06FF\u0900-\u097F\u0980-\u0D7F\u0400-\u04FF]/.test(s)) return true;
  const hasThai = /[\u0E00-\u0E7F]/.test(s);
  if (!hasThai) return true;
  return false;
}

function _downsampleInt16ChunksTo24k(chunks, srcRate) {
  if (!Array.isArray(chunks) || !chunks.length || !srcRate || srcRate <= 24000) {
    return { chunks, sampleRate: srcRate || 16000 };
  }
  const targetRate = 24000;
  const ratio = srcRate / targetRate;
  let totalIn = 0;
  for (let i = 0; i < chunks.length; i++) totalIn += chunks[i].length;
  const flat = new Int16Array(totalIn);
  let pos = 0;
  for (let i = 0; i < chunks.length; i++) {
    flat.set(chunks[i], pos);
    pos += chunks[i].length;
  }
  const outLen = Math.max(1, Math.floor(totalIn / ratio));
  const out = new Int16Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(totalIn, Math.floor((i + 1) * ratio));
    let acc = 0, cnt = 0;
    for (let j = start; j < end; j++) { acc += flat[j]; cnt++; }
    out[i] = cnt ? Math.round(acc / cnt) : flat[Math.min(totalIn - 1, start)];
  }
  return { chunks: [out], sampleRate: targetRate };
}

function _encodePcm16ChunksToWavBase64(chunks, sampleRate) {
  if (!Array.isArray(chunks) || !chunks.length) return '';
  let totalSamples = 0;
  for (let i = 0; i < chunks.length; i++) totalSamples += chunks[i].length;
  const sr = sampleRate || 16000;
  if (totalSamples < Math.round(sr * 0.35)) return ''; // < 0.35s -> skip mic clicks
  const dataLen = totalSamples * 2;
  const buf = new ArrayBuffer(44 + dataLen);
  const view = new DataView(buf);
  const writeStr = (off, str) => { for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i)); };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + dataLen, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sr, true);
  view.setUint32(28, sr * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, dataLen, true);
  const outSamples = new Int16Array(buf, 44, totalSamples);
  let pos = 0;
  for (let i = 0; i < chunks.length; i++) {
    outSamples.set(chunks[i], pos);
    pos += chunks[i].length;
  }
  const bytes = new Uint8Array(buf);
  let bin = '';
  const step = 0x8000;
  for (let i = 0; i < bytes.length; i += step) {
    bin += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
  }
  return btoa(bin);
}

async function _flushVoiceTurnToSession(forceSid) {
  const uTxt = (prismaLiveEngine.pendingUserText || '').trim();
  const aTxt = (prismaLiveEngine.pendingAssistantText || '').trim();
  const pcmChunks = Array.isArray(prismaLiveEngine.turnPcmChunks) ? prismaLiveEngine.turnPcmChunks.slice() : [];
  const wavRate = prismaLiveEngine.turnWavSampleRate || 16000;
  prismaLiveEngine.pendingUserText = '';
  prismaLiveEngine.pendingAssistantText = '';
  prismaLiveEngine.turnPcmChunks = [];
  prismaLiveEngine.turnPcmSamples = 0;
  prismaLiveEngine._turnSpeechHang = 0;
  prismaLiveEngine._turnSpeechStarted = false;
  if (prismaLiveEngine.incognito) return;

  const shadowMode = (localStorage.getItem('prisma_voice_shadow_asr') || 'always').toLowerCase();
  const shouldAttachWav = shadowMode !== 'off' && pcmChunks.length > 0 && (shadowMode === 'always' || _looksLikeGarbledThaiAsr(uTxt));
  const ds = shouldAttachWav ? _downsampleInt16ChunksTo24k(pcmChunks, wavRate) : { chunks: pcmChunks, sampleRate: wavRate };
  const wavB64 = shouldAttachWav ? _encodePcm16ChunksToWavBase64(ds.chunks, ds.sampleRate) : '';
  if (!uTxt && !aTxt && !wavB64) return;

  const sid = forceSid || prismaLiveEngine.activeSessionId || (lastStateCache && lastStateCache.session_id) || '';
  const prof = prismaLiveEngine.activeProfileId || (lastStateCache && lastStateCache.active_profile) || 'prisma';
  if (!sid) return;
  try {
    if (lastStateCache && Array.isArray(lastStateCache.messages) && lastStateCache.session_id === sid) {
      if (uTxt) lastStateCache.messages.push({ role: 'user', content: uTxt, channel: 'voice' });
      if (aTxt) lastStateCache.messages.push({ role: 'assistant', content: aTxt, channel: 'voice' });
    }
    const _smPreset = localStorage.getItem('prisma_voice_shadow_model') || (typeof activeVoiceCfg !== 'undefined' && activeVoiceCfg.asr_model) || '';
    const _smEff = _smPreset === 'custom' ? (localStorage.getItem('prisma_voice_shadow_model_custom') || 'gemini-3.5-flash-lite').trim() : _smPreset;
    const _epPreset = localStorage.getItem('prisma_voice_shadow_endpoint') || (typeof activeVoiceCfg !== 'undefined' && activeVoiceCfg.asr_endpoint) || 'google_direct';
    const _epEff = _epPreset === 'custom' ? (localStorage.getItem('prisma_voice_shadow_endpoint_custom') || 'google_direct').trim() : _epPreset;
    const payload = { user_text: uTxt, assistant_text: aTxt, profile_id: prof, shadow_asr_mode: shadowMode, shadow_asr_model: _smEff, shadow_asr_endpoint: _epEff };
    if (wavB64) payload.user_audio_wav_b64 = wavB64;
    const vtResp = await api('/api/sessions/' + encodeURIComponent(sid) + '/voice-turn', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (typeof refreshState === 'function') await refreshState();
    if (vtResp && vtResp.shadow_asr_queued && typeof refreshState === 'function') {
      [3000, 6000, 10000, 15000, 22000].forEach(ms => {
        setTimeout(() => {
          const msgs = (lastStateCache && lastStateCache.messages) || [];
          const hasPending = msgs.some(m => m && m.content === '🎤 กำลังถอดเสียง...');
          if (hasPending) refreshState().catch(() => {});
        }, ms);
      });
    }
  } catch (_) {}
}



// === PRISMA v247: RESILIENT MULTI-HYPOTHESIS AEC (2-WAY SIGNED HISTOGRAM + KALMAN + VFF + PROBABILISTIC HYSTERESIS) ===
const _PRISMA_AEC_SR = 16000;
const _PRISMA_AEC_REF_LEN = 48000; // 3.0s circular 16kHz reference buffer (supports up to 1000ms delay)
const _PRISMA_AEC_TAPS = 64;       // 4ms local adaptive phase/reverb window (~0.5% CPU)
const _PRISMA_AEC_MIC_MAX = 16000; // 1000ms max mic input delay buffer
const _PRISMA_ENV_BIN_SAMP = 64;   // 4ms per bin at 16kHz (250Hz envelope)
const _PRISMA_ENV_RING_LEN = 512;  // 2.048s envelope history for live delay tracking
const _PRISMA_HIST_MIN_MS = -300;  // Signed bidirectional delay scan: -300ms (mic lag) .. +1000ms (speaker lag)
const _PRISMA_HIST_MAX_MS = 1000;
const _PRISMA_HIST_STEP_MS = 4;
const _PRISMA_HIST_BINS = Math.floor((_PRISMA_HIST_MAX_MS - _PRISMA_HIST_MIN_MS) / _PRISMA_HIST_STEP_MS) + 1;

const prismaAecState = {
  refBuf: new Float32Array(_PRISMA_AEC_REF_LEN),
  refOriginMs: 0,
  refHasData: false,
  micDelayBuf: new Float32Array(_PRISMA_AEC_MIC_MAX),
  micDelayWrite: 0,
  weights: new Float32Array(_PRISMA_AEC_TAPS),
  xHist: new Float32Array(_PRISMA_AEC_TAPS),
  xHistPos: 0,
  smoothRefEnv: 0,
  smoothResEnv: 0,
  lastSuppressionDb: 0,
  // v246/v247: Real-time 250Hz envelope rings + Cumulative Histogram + 1D Kalman + VFF + Shadow Hypotheses
  refEnvRing: new Float32Array(_PRISMA_ENV_RING_LEN),
  micEnvRing: new Float32Array(_PRISMA_ENV_RING_LEN),
  envWritePos: 0,
  envFilled: 0,
  lastLiveTrackMs: 0,
  lastLiveSaveMs: 0,
  liveTrackHits: 0,
  liveTrackHistory: [],
  liveTrackConf: 0,
  liveTrackDelayMs: 0,
  // v247 Mathematical State
  delayHist: new Float32Array(_PRISMA_HIST_BINS),
  kalmanMu: 95,          // Signed delay estimate (ms): >=0 -> aiDelayMs, <0 -> micDelayMs
  kalmanP: 900,          // Kalman uncertainty variance (ms^2)
  sigmaMs: 30,           // Live standard deviation around mode (ms)
  vffLambda: 0.985,      // Variable Forgetting Factor [0.90 .. 0.992]
  driftStreak: 0,        // Consecutive >3-sigma shift readings (auto-unlocks Kalman)
  noiseFloorRms: 0.008,  // Adaptive room noise floor (Minimum Statistics)
  bargeProb: 0,          // Continuous Bayesian/Sigmoid barge-in probability [0..1]
  bargeActive: false,    // Hysteresis latch state (enter >0.78, exit <0.35)
  shadowWeights: [0.6, 0.2, 0.2], // Softmax weights for [center, +span, -span] hypotheses
  shadowSpanMs: 24,      // Dynamic uncertainty span (~1.5 * sigma, 12..48ms)
  cpuThrottleMs: 340,    // Self-throttling scan interval (340ms normal -> 950ms when hot)
  lastProcMs: 0,
};

function getPrismaAecConfig() {
  const def = { enabled: true, autoTrack: true, aiDelayMs: 95, micDelayMs: 0, strength: 0.85, echoGain: 0.65, confidence: 0, calibratedAt: 0 };
  try {
    const raw = localStorage.getItem('prisma_voice_aec_cfg');
    if (raw) {
      const p = JSON.parse(raw);
      return {
        enabled: p.enabled !== false,
        autoTrack: p.autoTrack !== false,
        aiDelayMs: Math.max(0, Math.min(1000, Number(p.aiDelayMs) || 0)),
        micDelayMs: Math.max(0, Math.min(1000, Number(p.micDelayMs) || 0)),
        strength: Math.max(0, Math.min(1, typeof p.strength === 'number' ? p.strength : 0.85)),
        echoGain: Math.max(0.15, Math.min(2.0, typeof p.echoGain === 'number' ? p.echoGain : 0.65)),
        confidence: Math.max(0, Math.min(100, Number(p.confidence) || 0)),
        calibratedAt: Number(p.calibratedAt) || 0,
      };
    }
  } catch (_) {}
  return def;
}

function savePrismaAecConfig(patch) {
  const cur = Object.assign(getPrismaAecConfig(), patch || {});
  try { localStorage.setItem('prisma_voice_aec_cfg', JSON.stringify(cur)); } catch (_) {}
  return cur;
}

function resetPrismaAecState() {
  const cfg = getPrismaAecConfig();
  prismaAecState.weights.fill(0);
  prismaAecState.xHist.fill(0);
  prismaAecState.xHistPos = 0;
  prismaAecState.micDelayBuf.fill(0);
  prismaAecState.micDelayWrite = 0;
  prismaAecState.smoothRefEnv = 0;
  prismaAecState.smoothResEnv = 0;
  prismaAecState.lastSuppressionDb = 0;
  prismaAecState.refEnvRing.fill(0);
  prismaAecState.micEnvRing.fill(0);
  prismaAecState.envWritePos = 0;
  prismaAecState.envFilled = 0;
  prismaAecState.liveTrackHits = 0;
  prismaAecState.liveTrackHistory = [];
  prismaAecState.delayHist.fill(0);
  prismaAecState.kalmanMu = (cfg.aiDelayMs || 0) - (cfg.micDelayMs || 0);
  prismaAecState.kalmanP = 625;
  prismaAecState.sigmaMs = 25;
  prismaAecState.vffLambda = 0.985;
  prismaAecState.driftStreak = 0;
  prismaAecState.bargeProb = 0;
  prismaAecState.bargeActive = false;
  prismaAecState.shadowWeights = [0.6, 0.2, 0.2];
  prismaAecState.shadowSpanMs = 24;
}

function _aecClearRefBuffer() {
  prismaAecState.refBuf.fill(0);
  prismaAecState.refHasData = false;
  prismaAecState.smoothRefEnv = 0;
  prismaAecState.bargeProb = 0;
  prismaAecState.bargeActive = false;
}

function _aecPushRefPcm(float32, srcRate, startOffsetSec) {
  if (!float32 || !float32.length) return;
  const sr = srcRate || 24000;
  const ratio = sr / _PRISMA_AEC_SR;
  const outLen = Math.max(1, Math.floor(float32.length / ratio));
  const nowMs = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
  const playStartMs = nowMs + (Math.max(0, startOffsetSec || 0) * 1000);
  if (!prismaAecState.refHasData || Math.abs(playStartMs - prismaAecState.refOriginMs) > 600000) {
    prismaAecState.refOriginMs = playStartMs;
    prismaAecState.refBuf.fill(0);
    prismaAecState.refHasData = true;
  }
  const baseIdx = Math.round(((playStartMs - prismaAecState.refOriginMs) / 1000) * _PRISMA_AEC_SR);
  const ring = prismaAecState.refBuf;
  for (let i = 0; i < outLen; i++) {
    const srcPos = Math.min(float32.length - 1, Math.floor(i * ratio));
    const idx = ((baseIdx + i) % _PRISMA_AEC_REF_LEN + _PRISMA_AEC_REF_LEN) % _PRISMA_AEC_REF_LEN;
    ring[idx] = float32[srcPos];
  }
}

function _downsampleTo16kFloat32(float32, srcRate) {
  if (!float32 || !float32.length) return new Float32Array(0);
  const sr = srcRate || 48000;
  if (sr === _PRISMA_AEC_SR) return new Float32Array(float32);
  const ratio = sr / _PRISMA_AEC_SR;
  const outLen = Math.max(1, Math.floor(float32.length / ratio));
  const out = new Float32Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const start = Math.floor(i * ratio);
    const end = Math.min(float32.length, Math.floor((i + 1) * ratio));
    let acc = 0, cnt = 0;
    for (let j = start; j < end; j++) { acc += float32[j]; cnt++; }
    out[i] = cnt ? (acc / cnt) : float32[Math.min(float32.length - 1, start)];
  }
  return out;
}

function _float32ToInt16Pcm(float32) {
  const out = new Int16Array(float32.length);
  for (let i = 0; i < float32.length; i++) {
    const s = Math.max(-1, Math.min(1, float32[i]));
    out[i] = s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7FFF);
  }
  return out;
}

function _aecSigmoid(x) {
  return 1 / (1 + Math.exp(-Math.max(-12, Math.min(12, x))));
}

function _aecProcessMicFrame16k(micFloat16k, nowMs, skipTrackDueToCpuStutter) {
  const _t0 = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
  const n = micFloat16k.length;
  const cfg = getPrismaAecConfig();
  const out = new Float32Array(n);
  if (!n) return { cleanedFloat16k: out, cleanedRms: 0, rawRms: 0, refRms: 0, userSpeechOverEcho: false, bargeProb: 0, suppressionDb: 0 };

  const aiDelaySamp = Math.round((cfg.aiDelayMs / 1000) * _PRISMA_AEC_SR);
  const micDelaySamp = Math.min(_PRISMA_AEC_MIC_MAX - 1, Math.round((cfg.micDelayMs / 1000) * _PRISMA_AEC_SR));
  const frameStartMs = (nowMs || _t0) - (n / _PRISMA_AEC_SR) * 1000;
  const zeroLagRefIdx = prismaAecState.refHasData
    ? Math.round(((frameStartMs - prismaAecState.refOriginMs) / 1000) * _PRISMA_AEC_SR)
    : 0;
  const refStartIdx = zeroLagRefIdx - aiDelaySamp;

  // v247: 3-Hypothesis Parallel Shadow Filter Bank ([center, +span, -span] around current uncertainty band)
  const spanSamp = Math.round((prismaAecState.shadowSpanMs / 1000) * _PRISMA_AEC_SR);
  const ring = prismaAecState.refBuf;
  const mBuf = prismaAecState.micDelayBuf;
  const w = prismaAecState.weights;
  const xh = prismaAecState.xHist;
  let xPos = prismaAecState.xHistPos;
  let mWr = prismaAecState.micDelayWrite;
  const strength = cfg.strength;
  const mu = 0.24 * strength;
  const dtThresh = cfg.echoGain * 2.3 + 0.35;

  let sumRawSq = 0, sumRefSq = 0, sumErrSq = 0, zcrCount = 0;
  let errH0Sq = 0, errH1Sq = 0, errH2Sq = 0;
  let prevD = 0;

  for (let i = 0; i < n; i++) {
    // 1. Apply Mic Input Delay (2-Way Delay Balance)
    mBuf[mWr] = micFloat16k[i];
    const mRd = (mWr - micDelaySamp + _PRISMA_AEC_MIC_MAX) % _PRISMA_AEC_MIC_MAX;
    const d = mBuf[mRd];
    mWr = (mWr + 1) % _PRISMA_AEC_MIC_MAX;
    sumRawSq += d * d;
    if ((d >= 0 && prevD < 0) || (d < 0 && prevD >= 0)) zcrCount++;
    prevD = d;

    // 2. Read aligned AI speaker reference + 2 shadow hypotheses (+span / -span)
    let x = 0, xPlus = 0, xMinus = 0;
    if (prismaAecState.refHasData) {
      const rIdx = ((refStartIdx + i) % _PRISMA_AEC_REF_LEN + _PRISMA_AEC_REF_LEN) % _PRISMA_AEC_REF_LEN;
      x = ring[rIdx];
      xPlus = ring[((refStartIdx - spanSamp + i) % _PRISMA_AEC_REF_LEN + _PRISMA_AEC_REF_LEN) % _PRISMA_AEC_REF_LEN];
      xMinus = ring[((refStartIdx + spanSamp + i) % _PRISMA_AEC_REF_LEN + _PRISMA_AEC_REF_LEN) % _PRISMA_AEC_REF_LEN];
    }
    sumRefSq += x * x;

    // 3. 64-tap NLMS Adaptive Echo Filter on primary hypothesis + Shadow Residual Scoring
    xh[xPos] = x;
    let y = 0;
    let xPow = 1e-4;
    for (let k = 0; k < _PRISMA_AEC_TAPS; k++) {
      const xi = xh[(xPos - k + _PRISMA_AEC_TAPS) % _PRISMA_AEC_TAPS];
      y += w[k] * xi;
      xPow += xi * xi;
    }
    const e0 = d - y * strength;
    const e1 = d - xPlus * cfg.echoGain * strength * 0.75;
    const e2 = d - xMinus * cfg.echoGain * strength * 0.75;
    errH0Sq += e0 * e0;
    errH1Sq += e1 * e1;
    errH2Sq += e2 * e2;

    // Softmax-weighted blend of primary + shadow hypotheses (0ms handoff when CPU jitters!)
    const sw = prismaAecState.shadowWeights;
    const eBlend = sw[0] * e0 + sw[1] * e1 + sw[2] * e2;
    out[i] = eBlend;
    sumErrSq += eBlend * eBlend;

    // Coherence-guarded NLMS weight update (freeze weights during user double-talk!)
    if (!prismaAecState.bargeActive && mu > 0.001 && xPow > 0.0006 && (d * d) < (xPow / _PRISMA_AEC_TAPS) * dtThresh * 6.0) {
      const step = (mu * e0) / xPow;
      for (let k = 0; k < _PRISMA_AEC_TAPS; k++) {
        const xi = xh[(xPos - k + _PRISMA_AEC_TAPS) % _PRISMA_AEC_TAPS];
        w[k] = Math.max(-2.0, Math.min(2.0, w[k] * 0.9996 + step * xi));
      }
    }
    xPos = (xPos + 1) % _PRISMA_AEC_TAPS;
  }
  prismaAecState.xHistPos = xPos;
  prismaAecState.micDelayWrite = mWr;

  // Update 3-Hypothesis Softmax Weights from frame residual error
  const rms0 = Math.sqrt(errH0Sq / n) + 1e-4;
  const rms1 = Math.sqrt(errH1Sq / n) + 1e-4;
  const rms2 = Math.sqrt(errH2Sq / n) + 1e-4;
  const invTemp = 18.0;
  const s0 = Math.exp(-rms0 * invTemp);
  const s1 = Math.exp(-rms1 * invTemp);
  const s2 = Math.exp(-rms2 * invTemp);
  const sTot = (s0 + s1 + s2) || 1;
  prismaAecState.shadowWeights = [
    prismaAecState.shadowWeights[0] * 0.65 + (s0 / sTot) * 0.35,
    prismaAecState.shadowWeights[1] * 0.65 + (s1 / sTot) * 0.35,
    prismaAecState.shadowWeights[2] * 0.65 + (s2 / sTot) * 0.35,
  ];

  const rawRms = Math.sqrt(sumRawSq / n);
  const refRms = Math.sqrt(sumRefSq / n);
  let errRms = Math.sqrt(sumErrSq / n);

  // 4. Adaptive Room Noise Floor Tracker (Minimum Statistics: fast drop, slow rise)
  if (rawRms < prismaAecState.noiseFloorRms) {
    prismaAecState.noiseFloorRms = prismaAecState.noiseFloorRms * 0.82 + rawRms * 0.18;
  } else if (refRms < 0.008) {
    prismaAecState.noiseFloorRms = Math.min(0.06, prismaAecState.noiseFloorRms * 0.992 + rawRms * 0.008);
  }
  const noiseFloor = Math.max(0.004, prismaAecState.noiseFloorRms);

  // 5. Continuous Probabilistic Barge-In (SNR + Echo Ratio + Speech ZCR Guard) + Hysteresis (Schmitt Trigger)
  prismaAecState.smoothRefEnv = prismaAecState.smoothRefEnv * 0.72 + refRms * 0.28;
  const estResidualEcho = prismaAecState.smoothRefEnv * cfg.echoGain * 0.82;
  const zcrRate = zcrCount / n; // Human speech at 16kHz typically has ZCR in [0.02 .. 0.26]
  const isSpeechLikeZcr = (zcrRate >= 0.015 && zcrRate <= 0.32);
  const snrRatio = errRms / Math.max(noiseFloor * 2.2, estResidualEcho * (2.15 - 0.30 * (1 - strength)) + 0.018);
  const rawProb = _aecSigmoid((snrRatio - 1.12) * 3.8 + (isSpeechLikeZcr ? 0.55 : -1.1));
  prismaAecState.bargeProb = prismaAecState.bargeProb * 0.45 + rawProb * 0.55;

  // Hysteresis latch: Enter > 0.78, Exit < 0.35 -> mathematically eliminates CD-skipping chatter!
  if (!prismaAecState.bargeActive && prismaAecState.bargeProb > 0.78) {
    prismaAecState.bargeActive = true;
  } else if (prismaAecState.bargeActive && prismaAecState.bargeProb < 0.35) {
    prismaAecState.bargeActive = false;
  }
  const userSpeechOverEcho = prismaAecState.bargeActive;

  // 6. Residual Echo Nonlinear Suppression (NLP) when AI echo dominates
  if (prismaAecState.smoothRefEnv > 0.006 && strength > 0.05 && !userSpeechOverEcho) {
    const echoRatio = Math.min(1.0, (estResidualEcho * 1.38) / (errRms + 1e-5));
    const gain = Math.max(1.0 - strength * 0.96, 1.0 - strength * echoRatio);
    for (let i = 0; i < n; i++) out[i] *= gain;
    errRms *= gain;
  }
  prismaAecState.smoothResEnv = prismaAecState.smoothResEnv * 0.7 + errRms * 0.3;
  const suppDb = rawRms > 1e-4 ? Math.max(0, 20 * Math.log10((rawRms + 1e-5) / (errRms + 1e-5))) : 0;
  prismaAecState.lastSuppressionDb = suppDb;

  // 7. Variable Forgetting Factor (VFF) adjusts automatically if suppression drops (regime shift / volume change)
  if (prismaAecState.smoothRefEnv > 0.018 && !userSpeechOverEcho) {
    const targetVff = suppDb < 4.0 ? 0.91 : (suppDb < 8.0 ? 0.955 : 0.988);
    prismaAecState.vffLambda = prismaAecState.vffLambda * 0.85 + targetVff * 0.15;
  }

  // 8. Feed 250Hz envelope rings & run Bidirectional Histogram + Kalman Tracker (with CPU Self-Throttling!)
  if (cfg.autoTrack !== false && prismaAecState.refHasData && !skipTrackDueToCpuStutter) {
    const numBins = Math.floor(n / _PRISMA_ENV_BIN_SAMP);
    let ePos = prismaAecState.envWritePos;
    const rEnv = prismaAecState.refEnvRing;
    const mEnv = prismaAecState.micEnvRing;
    for (let b = 0; b < numBins; b++) {
      let rSq = 0, mSq = 0;
      const base = b * _PRISMA_ENV_BIN_SAMP;
      for (let j = 0; j < _PRISMA_ENV_BIN_SAMP; j += 2) {
        const mv = micFloat16k[base + j];
        mSq += mv * mv;
        const rIdx = ((zeroLagRefIdx + base + j) % _PRISMA_AEC_REF_LEN + _PRISMA_AEC_REF_LEN) % _PRISMA_AEC_REF_LEN;
        const rv = ring[rIdx];
        rSq += rv * rv;
      }
      rEnv[ePos] = Math.sqrt(rSq / (_PRISMA_ENV_BIN_SAMP / 2));
      mEnv[ePos] = Math.sqrt(mSq / (_PRISMA_ENV_BIN_SAMP / 2));
      ePos = (ePos + 1) % _PRISMA_ENV_RING_LEN;
      if (prismaAecState.envFilled < _PRISMA_ENV_RING_LEN) prismaAecState.envFilled++;
    }
    prismaAecState.envWritePos = ePos;
    const curNow = nowMs || _t0;
    if (!userSpeechOverEcho && prismaAecState.envFilled >= 200 && (curNow - prismaAecState.lastLiveTrackMs) >= prismaAecState.cpuThrottleMs) {
      prismaAecState.lastLiveTrackMs = curNow;
      _aecLiveTrackDelayFromAiSpeech(curNow);
    }
  }

  // Self-Throttling DSP CPU Budget Guard (keeps phone cool if CPU heats up!)
  const procMs = ((typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now()) - _t0;
  prismaAecState.lastProcMs = prismaAecState.lastProcMs * 0.8 + procMs * 0.2;
  prismaAecState.cpuThrottleMs = prismaAecState.lastProcMs > 12 ? 950 : (prismaAecState.lastProcMs > 7 ? 560 : 340);

  return { cleanedFloat16k: out, cleanedRms: errRms, rawRms, refRms, userSpeechOverEcho, bargeProb: prismaAecState.bargeProb, suppressionDb: suppDb };
}

function _aecLiveTrackDelayFromAiSpeech(nowMs) {
  // v247: Signed Bidirectional Scan (-300ms .. +1000ms) + Cumulative VFF Histogram + 1D Kalman + Sigma Gate + Drift Auto-Unlock
  const win = 96; // 384ms syllable rhythm window at 250Hz
  const minLagBins = Math.round(_PRISMA_HIST_MIN_MS / _PRISMA_HIST_STEP_MS); // -75 bins (-300ms)
  const maxLagBins = Math.round(_PRISMA_HIST_MAX_MS / _PRISMA_HIST_STEP_MS); // +250 bins (+1000ms)
  const negHeadroom = Math.abs(minLagBins); // Shift mic window back by 75 bins so negative lags are causal!
  const avail = Math.min(prismaAecState.envFilled, _PRISMA_ENV_RING_LEN - 2);
  if (avail < win + negHeadroom + 20) return null;
  const scanMax = Math.min(maxLagBins, avail - win - negHeadroom);
  const wPos = prismaAecState.envWritePos;
  const rEnv = prismaAecState.refEnvRing;
  const mEnv = prismaAecState.micEnvRing;
  const micBaseOffset = wPos - win - negHeadroom;

  let mMean = 0;
  for (let i = 0; i < win; i++) {
    mMean += mEnv[(micBaseOffset + i + _PRISMA_ENV_RING_LEN * 2) % _PRISMA_ENV_RING_LEN];
  }
  mMean /= win;
  let mVar = 0;
  for (let i = 0; i < win; i++) {
    const d = mEnv[(micBaseOffset + i + _PRISMA_ENV_RING_LEN * 2) % _PRISMA_ENV_RING_LEN] - mMean;
    mVar += d * d;
  }
  const mStd = Math.sqrt(mVar / win);
  if (mStd < Math.max(0.005, prismaAecState.noiseFloorRms * 0.6)) return null;

  let bestLag = 0;
  let bestCorr = 0;
  let bestRefStd = 0;
  for (let lag = minLagBins; lag <= scanMax; lag++) {
    const refBase = micBaseOffset - lag;
    let rMean = 0;
    for (let i = 0; i < win; i++) {
      rMean += rEnv[(refBase + i + _PRISMA_ENV_RING_LEN * 3) % _PRISMA_ENV_RING_LEN];
    }
    rMean /= win;
    let rVar = 0, cov = 0;
    for (let i = 0; i < win; i++) {
      const md = mEnv[(micBaseOffset + i + _PRISMA_ENV_RING_LEN * 2) % _PRISMA_ENV_RING_LEN] - mMean;
      const rd = rEnv[(refBase + i + _PRISMA_ENV_RING_LEN * 3) % _PRISMA_ENV_RING_LEN] - rMean;
      rVar += rd * rd;
      cov += md * rd;
    }
    const rStd = Math.sqrt(rVar / win);
    if (rStd < 0.008) continue;
    const corr = cov / (win * mStd * rStd);
    if (corr > bestCorr) {
      bestCorr = corr;
      bestLag = lag;
      bestRefStd = rStd;
    }
  }
  if (bestCorr < 0.50) return null;

  const measuredSignedMs = bestLag * _PRISMA_HIST_STEP_MS;
  const measuredGain = Math.max(0.2, Math.min(1.6, mStd / (bestRefStd || 0.01)));
  const conf = Math.round(Math.min(100, bestCorr * 114));

  // 1. Update Cumulative Histogram with Variable Forgetting Factor (VFF)
  const hist = prismaAecState.delayHist;
  const lam = prismaAecState.vffLambda;
  for (let i = 0; i < hist.length; i++) hist[i] *= lam;
  const bIdx = Math.max(0, Math.min(hist.length - 1, bestLag - minLagBins));
  const voteW = bestCorr * bestCorr;
  hist[bIdx] += voteW;
  if (bIdx > 0) hist[bIdx - 1] += voteW * 0.35;
  if (bIdx + 1 < hist.length) hist[bIdx + 1] += voteW * 0.35;

  // 2. Find Mode Peak & Local Weighted Mean + Standard Deviation (sigma) around Mode (±60ms)
  let peakBin = bIdx, peakVal = 0;
  for (let i = 0; i < hist.length; i++) {
    if (hist[i] > peakVal) { peakVal = hist[i]; peakBin = i; }
  }
  if (peakVal < 0.45) return null;

  const rad = 15; // ±60ms around histogram mode
  let wSum = 0, meanSum = 0;
  for (let i = Math.max(0, peakBin - rad); i <= Math.min(hist.length - 1, peakBin + rad); i++) {
    const ms = _PRISMA_HIST_MIN_MS + i * _PRISMA_HIST_STEP_MS;
    wSum += hist[i];
    meanSum += hist[i] * ms;
  }
  const modeMeanMs = meanSum / (wSum || 1);
  let varSum = 0;
  for (let i = Math.max(0, peakBin - rad); i <= Math.min(hist.length - 1, peakBin + rad); i++) {
    const ms = _PRISMA_HIST_MIN_MS + i * _PRISMA_HIST_STEP_MS;
    const diff = ms - modeMeanMs;
    varSum += hist[i] * diff * diff;
  }
  const sigmaMs = Math.max(4, Math.min(60, Math.sqrt(varSum / (wSum || 1))));
  prismaAecState.sigmaMs = Math.round(sigmaMs);
  prismaAecState.shadowSpanMs = Math.max(12, Math.min(48, Math.round(sigmaMs * 1.5)));

  // 3. Drift / Regime-Shift Auto-Unlock Detector (>3-sigma shift for 3 consecutive readings)
  const innov = Math.abs(measuredSignedMs - prismaAecState.kalmanMu);
  if (innov > Math.max(28, sigmaMs * 3.0)) {
    prismaAecState.driftStreak++;
    if (prismaAecState.driftStreak >= 3) {
      prismaAecState.kalmanP = 625; // Unlock Kalman for fast re-lock!
      prismaAecState.vffLambda = 0.90;
      prismaAecState.driftStreak = 0;
    }
  } else {
    prismaAecState.driftStreak = 0;
  }

  // 4. Sigma Gate + 1D Kalman Filter Update (Q = process drift, R = measurement variance from sigma^2)
  if (sigmaMs > 28 && prismaAecState.liveTrackHits >= 3) {
    return null; // Too noisy/uncertain -> hold current lock steady!
  }
  const Q = 4.0; // Allow small continuous clock/thermal drift
  const R = Math.max(25, sigmaMs * sigmaMs * (1.4 - bestCorr));
  const Ppred = prismaAecState.kalmanP + Q;
  const K = Ppred / (Ppred + R);
  prismaAecState.kalmanMu = prismaAecState.kalmanMu + K * (modeMeanMs - prismaAecState.kalmanMu);
  prismaAecState.kalmanP = Math.max(9, (1 - K) * Ppred);

  const signedFinal = Math.max(_PRISMA_HIST_MIN_MS, Math.min(_PRISMA_HIST_MAX_MS, Math.round(prismaAecState.kalmanMu)));
  const nextAiDelay = signedFinal >= 0 ? signedFinal : 0;
  const nextMicDelay = signedFinal < 0 ? Math.abs(signedFinal) : 0;
  const curCfg = getPrismaAecConfig();
  const nextGain = Number((curCfg.echoGain * 0.78 + measuredGain * 0.22).toFixed(2));

  prismaAecState.liveTrackHits++;
  prismaAecState.liveTrackConf = conf;
  prismaAecState.liveTrackDelayMs = signedFinal;

  if ((nowMs - prismaAecState.lastLiveSaveMs) >= 900 || Math.abs(nextAiDelay - curCfg.aiDelayMs) >= 4 || Math.abs(nextMicDelay - curCfg.micDelayMs) >= 4) {
    prismaAecState.lastLiveSaveMs = nowMs;
    savePrismaAecConfig({ aiDelayMs: nextAiDelay, micDelayMs: nextMicDelay, echoGain: nextGain, confidence: conf, calibratedAt: Date.now() });
    if (typeof syncPrismaAecUi === 'function') syncPrismaAecUi();
  }
  return { delayMs: signedFinal, aiDelayMs: nextAiDelay, micDelayMs: nextMicDelay, sigmaMs: prismaAecState.sigmaMs, confidence: conf };
}

function _buildCalibrationChirp16k(durationMs) {
  const len = Math.max(320, Math.round(((durationMs || 120) / 1000) * _PRISMA_AEC_SR));
  const buf = new Float32Array(len);
  const f0 = 480, f1 = 2500;
  const T = len / _PRISMA_AEC_SR;
  const k = Math.log(f1 / f0) / T;
  for (let i = 0; i < len; i++) {
    const t = i / _PRISMA_AEC_SR;
    const win = 0.5 * (1 - Math.cos((2 * Math.PI * i) / (len - 1)));
    buf[i] = 0.55 * win * Math.sin((2 * Math.PI * f0 / k) * (Math.exp(k * t) - 1));
  }
  return buf;
}

function _computeEnergyEnvelope16k(samples, winSamp) {
  const w = Math.max(16, winSamp || 64);
  const len = Math.max(1, Math.floor(samples.length / w));
  const env = new Float32Array(len);
  for (let b = 0; b < len; b++) {
    let s = 0;
    const base = b * w;
    for (let i = 0; i < w; i++) { const v = samples[base + i]; s += v * v; }
    env[b] = Math.sqrt(s / w);
  }
  return env;
}

function _estimateLagCrossCorr16k(recorded, template, expectedStartSamp, minLagMs, maxLagMs, stepMs) {
  const minMs = Math.max(-300, Number(minLagMs) || 0);
  const maxMs = Math.min(1000, Math.max(minMs + 10, Number(maxLagMs) || 1000));
  const sMs = Math.max(0.5, Number(stepMs) || 2);

  const envWin = 32;
  const tplEnv = _computeEnergyEnvelope16k(template, envWin);
  let tplEnvMean = 0;
  for (let i = 0; i < tplEnv.length; i++) tplEnvMean += tplEnv[i];
  tplEnvMean /= (tplEnv.length || 1);
  let tplEnvNorm = 0;
  for (let i = 0; i < tplEnv.length; i++) { const d = tplEnv[i] - tplEnvMean; tplEnvNorm += d * d; }
  tplEnvNorm = Math.sqrt(tplEnvNorm) || 1e-6;

  let tplRawPow = 0;
  for (let i = 0; i < template.length; i += 2) tplRawPow += template[i] * template[i];
  tplRawPow = Math.sqrt(tplRawPow) || 1e-6;

  const stepSamp = Math.max(8, Math.round((sMs / 1000) * _PRISMA_AEC_SR));
  const minLag = Math.round((minMs / 1000) * _PRISMA_AEC_SR);
  const maxLag = Math.round((maxMs / 1000) * _PRISMA_AEC_SR);

  let bestLag = Math.round(((minMs + maxMs) / 2000) * _PRISMA_AEC_SR);
  let bestScore = -1;
  let bestGain = 0.65;

  for (let lag = minLag; lag <= maxLag; lag += stepSamp) {
    const off = expectedStartSamp + lag;
    if (off < 0 || off + template.length >= recorded.length) continue;

    let rEnvMean = 0;
    const rEnv = new Float32Array(tplEnv.length);
    for (let b = 0; b < tplEnv.length; b++) {
      let sq = 0;
      const base = off + b * envWin;
      for (let j = 0; j < envWin; j += 2) { const v = recorded[base + j]; sq += v * v; }
      const val = Math.sqrt(sq / (envWin / 2));
      rEnv[b] = val;
      rEnvMean += val;
    }
    rEnvMean /= (tplEnv.length || 1);
    let envDot = 0, rEnvNorm = 0;
    for (let b = 0; b < tplEnv.length; b++) {
      const td = tplEnv[b] - tplEnvMean;
      const rd = rEnv[b] - rEnvMean;
      envDot += td * rd;
      rEnvNorm += rd * rd;
    }
    const envCorr = envDot / (tplEnvNorm * (Math.sqrt(rEnvNorm) || 1e-6));

    let rawDot = 0, recRawPow = 0;
    for (let i = 0; i < template.length; i += 2) {
      const r = recorded[off + i];
      rawDot += r * template[i];
      recRawPow += r * r;
    }
    const recRmsRatio = Math.sqrt(recRawPow) / tplRawPow;
    const rawCorr = Math.abs(rawDot) / (tplRawPow * (Math.sqrt(recRawPow) || 1e-6));
    const score = (Math.max(0, envCorr) * 0.72 + rawCorr * 0.28) * Math.min(1.0, recRmsRatio * 3.5);
    if (score > bestScore) {
      bestScore = score;
      bestLag = lag;
      bestGain = recRmsRatio;
    }
  }
  const conf = Math.round(Math.max(0, Math.min(100, bestScore * 125)));
  return {
    delayMs: Math.max(-300, Math.min(1000, Math.round((bestLag / _PRISMA_AEC_SR) * 1000))),
    confidence: conf,
    echoGain: Math.max(0.2, Math.min(1.6, bestGain)),
  };
}

function _computeTrimmedMeanDelay(readings) {
  if (!Array.isArray(readings) || !readings.length) return { avgDelayMs: 95, spreadMs: 0, avgConf: 0, avgGain: 0.65 };
  const valid = readings.filter(r => r && r.confidence >= 15);
  const pool = valid.length ? valid : readings;
  const sortedDelays = pool.map(r => r.delayMs).sort((a, b) => a - b);
  const median = sortedDelays[Math.floor(sortedDelays.length / 2)];
  const inliers = pool.filter(r => Math.abs(r.delayMs - median) <= 45);
  const finalPool = inliers.length ? inliers : pool;
  let wSum = 0, dSum = 0, cSum = 0, gSum = 0;
  let minD = 1000, maxD = -300;
  for (let i = 0; i < finalPool.length; i++) {
    const r = finalPool[i];
    const w = Math.max(10, r.confidence);
    wSum += w;
    dSum += r.delayMs * w;
    cSum += r.confidence;
    gSum += r.echoGain;
    if (r.delayMs < minD) minD = r.delayMs;
    if (r.delayMs > maxD) maxD = r.delayMs;
  }
  return {
    avgDelayMs: Math.max(-300, Math.min(1000, Math.round(dSum / (wSum || 1)))),
    spreadMs: Math.round((maxD - minD) / 2),
    avgConf: Math.round(cSum / finalPool.length),
    avgGain: Number((gSum / finalPool.length).toFixed(2)),
  };
}

async function runPrismaAecAutoAdjust() {
  const btn = document.getElementById('vqsAecAutoBtn');
  const stEl = document.getElementById('vqsAecStatus');
  if (prismaLiveEngine._calibratingAec) return;
  prismaLiveEngine._calibratingAec = true;
  if (typeof _stopLivePlaybackQueue === 'function') _stopLivePlaybackQueue();
  if (btn) { btn.disabled = true; btn.textContent = 'กำลังปรับจูน 3 ขั้น (เงียบ ~6 วิ)...'; }
  if (stEl) stEl.textContent = 'ขั้น 1/3: เตรียมไมค์และลำโพง (สแกนกว้าง 0–1000 ms)...';
  let tempStream = null, tempCtx = null, tempProc = null, tempGain = null;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) throw new Error('เบราว์เซอร์ไม่รองรับ WebAudio');
    const playCtx = prismaLiveEngine.playCtx || new AudioCtx({ latencyHint: 'playback' });
    prismaLiveEngine.playCtx = playCtx;
    if (playCtx.state === 'suspended') await playCtx.resume();

    let stream = prismaLiveEngine.stream;
    if (!stream || !stream.active) {
      tempStream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
      stream = tempStream;
    }
    tempCtx = new AudioCtx();
    if (tempCtx.state === 'suspended') await tempCtx.resume();
    const src = tempCtx.createMediaStreamSource(stream);
    tempProc = tempCtx.createScriptProcessor(2048, 1, 1);
    tempGain = tempCtx.createGain();
    tempGain.gain.value = 0;

    let activeRecChunks = [];
    let activeRecStartMs = 0;
    tempProc.onaudioprocess = (ev) => {
      const durMs = (ev.inputBuffer.duration || (2048 / (tempCtx.sampleRate || 48000))) * 1000;
      if (!activeRecStartMs) activeRecStartMs = performance.now() - durMs;
      activeRecChunks.push(_downsampleTo16kFloat32(ev.inputBuffer.getChannelData(0), tempCtx.sampleRate || 48000));
    };
    src.connect(tempProc);
    tempProc.connect(tempGain);
    tempGain.connect(tempCtx.destination);

    await new Promise(r => setTimeout(r, 180));
    const chirp16k = _buildCalibrationChirp16k(120);
    const playBuf = playCtx.createBuffer(1, chirp16k.length, _PRISMA_AEC_SR);
    playBuf.getChannelData(0).set(chirp16k);

    const runOneChirpMeasure = async (minMs, maxMs, stepMs) => {
      activeRecChunks = [];
      activeRecStartMs = 0;
      await new Promise(r => setTimeout(r, 90));
      const s = playCtx.createBufferSource();
      s.buffer = playBuf;
      s.connect(_ensureLiveAudioOutputChain(playCtx));
      const startMs = performance.now();
      s.start();
      await new Promise(r => setTimeout(r, Math.max(420, Math.min(1200, maxMs + 260))));
      let total = 0;
      activeRecChunks.forEach(c => { total += c.length; });
      const fullRec = new Float32Array(total);
      let pos = 0;
      activeRecChunks.forEach(c => { fullRec.set(c, pos); pos += c.length; });
      const expStart = Math.round(((startMs - activeRecStartMs) / 1000) * _PRISMA_AEC_SR);
      return _estimateLagCrossCorr16k(fullRec, chirp16k, expStart, minMs, maxMs, stepMs);
    };

    const allReadings = [];
    if (stEl) stEl.textContent = 'ขั้น 1/3: สแกนช่วงกว้าง 0–1000 ms...';
    const w1 = await runOneChirpMeasure(0, 1000, 4);
    const w2 = await runOneChirpMeasure(0, 1000, 4);
    allReadings.push(w1, w2);
    const s1 = _computeTrimmedMeanDelay([w1, w2]);
    savePrismaAecConfig({ enabled: true, aiDelayMs: Math.max(0, s1.avgDelayMs), micDelayMs: s1.avgDelayMs < 0 ? Math.abs(s1.avgDelayMs) : 0, confidence: s1.avgConf });
    if (typeof syncPrismaAecUi === 'function') syncPrismaAecUi();

    const min2 = Math.max(0, s1.avgDelayMs - 120);
    const max2 = Math.min(1000, s1.avgDelayMs + 120);
    if (stEl) stEl.textContent = `ขั้น 2/3: บีบช่วงเหลือ ${min2}–${max2} ms (ได้ค่าเบื้องต้น ${s1.avgDelayMs} ms)...`;
    const m1 = await runOneChirpMeasure(min2, max2, 2);
    const m2 = await runOneChirpMeasure(min2, max2, 2);
    allReadings.push(m1, m2);
    const s2 = _computeTrimmedMeanDelay([w1, w2, m1, m2]);
    savePrismaAecConfig({ enabled: true, aiDelayMs: Math.max(0, s2.avgDelayMs), micDelayMs: s2.avgDelayMs < 0 ? Math.abs(s2.avgDelayMs) : 0, confidence: s2.avgConf });
    if (typeof syncPrismaAecUi === 'function') syncPrismaAecUi();

    const min3 = Math.max(0, s2.avgDelayMs - 35);
    const max3 = Math.min(1000, s2.avgDelayMs + 35);
    if (stEl) stEl.textContent = `ขั้น 3/3: จูนละเอียด ${min3}–${max3} ms (เฉลี่ย ${s2.avgDelayMs} ms)...`;
    const f1 = await runOneChirpMeasure(min3, max3, 0.5);
    const f2 = await runOneChirpMeasure(min3, max3, 0.5);
    allReadings.push(f1, f2);

    const finalRes = _computeTrimmedMeanDelay(allReadings);
    const saved = savePrismaAecConfig({
      enabled: true,
      aiDelayMs: Math.max(0, finalRes.avgDelayMs),
      micDelayMs: finalRes.avgDelayMs < 0 ? Math.abs(finalRes.avgDelayMs) : 0,
      echoGain: finalRes.avgGain,
      confidence: finalRes.avgConf,
      calibratedAt: Date.now(),
    });
    resetPrismaAecState();
    prismaAecState.kalmanMu = finalRes.avgDelayMs;
    prismaAecState.sigmaMs = Math.max(6, finalRes.spreadMs || 10);
    if (typeof syncPrismaAecUi === 'function') syncPrismaAecUi();
    if (stEl) {
      stEl.textContent = finalRes.avgConf >= 20
        ? `จูนสำเร็จ (6 รอบ)! ดีเลย์เฉลี่ย ${saved.aiDelayMs} ms (±${finalRes.spreadMs} ms) · แม่นยำ ${finalRes.avgConf}%`
        : `จูนเสร็จแล้ว: ${saved.aiDelayMs} ms (เสียงลำโพงอาจเบาไป ลองเร่งเสียงแล้วจูนซ้ำได้)`;
    }
    toast(`Auto-Adjust complete: avg delay ${saved.aiDelayMs} ms (${finalRes.avgConf}%)`, 'ok');
  } catch (e) {
    if (stEl) stEl.textContent = 'จูนไม่สำเร็จ: ' + (e.message || 'กรุณาอนุญาตไมโครโฟน');
    toast('Auto-Adjust failed: ' + (e.message || ''), 'err');
  } finally {
    if (tempProc) { try { tempProc.disconnect(); } catch (_) {} }
    if (tempGain) { try { tempGain.disconnect(); } catch (_) {} }
    if (tempCtx) { try { tempCtx.close(); } catch (_) {} }
    if (tempStream) { try { tempStream.getTracks().forEach(t => t.stop()); } catch (_) {} }
    prismaLiveEngine._calibratingAec = false;
    if (btn) { btn.disabled = false; btn.textContent = 'ปรับจูนอัตโนมัติ (3 ขั้น · 6 วิ)'; }
  }
}
