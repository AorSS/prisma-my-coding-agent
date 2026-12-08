
function setPrismaTabNotiFavicon(active) {
  try {
    const link = document.querySelector('link[rel="icon"][type="image/svg+xml"]') || document.querySelector('link[rel="icon"]');
    if (!link) return;
    if (!active) {
      link.href = '/favicon.svg?v=241';
      return;
    }
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
      + '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#6366f1"/><stop offset="100%" stop-color="#06b6d4"/></linearGradient></defs>'
      + '<rect width="64" height="64" rx="16" fill="url(#g)"/>'
      + '<polygon points="32,14 50,48 14,48" fill="none" stroke="#ffffff" stroke-width="4" stroke-linejoin="round"/>'
      + '<circle cx="50" cy="14" r="10" fill="#f43f5e" stroke="#ffffff" stroke-width="3"/>'
      + '</svg>';
    link.href = 'data:image/svg+xml,' + encodeURIComponent(svg);
  } catch (_) {}
}

function _tNoti(text) {
  const s = String(text == null ? '' : text);
  if (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') {
    return window.PrismaI18n.translateText(s);
  }
  return s;
}
/* Prisma Component: OS & In-App Notification Center (v266: Rich Android Details + AI Voice Notification TTS) */
/* === PRISMA v168: LIVE MULTI-SESSION RUNNING NOTIFICATIONS & EQUALIZER SYNC === */
window._runningSessionsMap = {};
/* === PRISMA v180–v266: UNIVERSAL OS/IN-APP NOTIFICATION CENTER, AI VOICE TTS & SESSION DEEP-LINK === */
const prismaNotify = {
  items: [],
  unread: 0,
  swReg: null,
  bannerSid: '',
  bannerTimer: null,
  origTitle: document.title || 'Prisma',
  seededVoiceJobs: false,
  notifiedVoiceJobs: new Set(),
  notifiedVoiceApprovals: new Set(),
  lastVoiceSpeakAt: 0,
};

function _isPrismaOsNotiEnabled() {
  return localStorage.getItem('prisma_noti_os') === '1';
}
function _isPrismaNotiSoundEnabled() {
  return localStorage.getItem('prisma_noti_sound') !== '0';
}
function _isPrismaNotiVoiceEnabled() {
  return localStorage.getItem('prisma_noti_voice') === '1';
}
function getPrismaNotiMode() {
  if (_isPrismaNotiVoiceEnabled()) return 'ai';
  if (_isPrismaNotiSoundEnabled()) return 'chime';
  return 'off';
}
function _getPrismaNotiVoiceTemplate() {
  return String(localStorage.getItem('prisma_noti_voice_tpl') || '').trim();
}

function _buildPrismaNotiVoiceText(title, body) {
  const cleanTitle = (typeof cleanTextForTTS === 'function' ? cleanTextForTTS(title) : String(title || '').trim());
  const cleanBody = (typeof cleanTextForTTS === 'function' ? cleanTextForTTS(body) : String(body || '').trim());
  const tpl = _getPrismaNotiVoiceTemplate();
  let spoken = '';
  if (tpl) {
    spoken = tpl.replace(/\{title\}/gi, cleanTitle).replace(/\{body\}/gi, cleanBody).trim();
  } else {
    spoken = cleanBody && cleanBody !== cleanTitle ? `${cleanTitle} ${cleanBody}` : (cleanTitle || cleanBody);
  }
  return spoken.replace(/\s+/g, ' ').trim().slice(0, 1200);
}

// v267: Persistent gesture-unlocked <audio> player so async TTS playback NEVER fails on Android Chrome
const _PRISMA_SILENT_WAV = 'data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA';
let _prismaNotiAudioEl = null;
let _prismaNotiAudioUnlocked = false;
let _prismaNotiAudioUrl = '';

function _ensurePrismaNotiAudioUnlocked() {
  try {
    if (typeof unlockPrismaTtsAudio === 'function') unlockPrismaTtsAudio();
  } catch (_) {}
  try {
    if (!_prismaNotiAudioEl) {
      _prismaNotiAudioEl = new Audio();
      _prismaNotiAudioEl.preload = 'auto';
      _prismaNotiAudioEl.setAttribute('playsinline', '');
    }
    if (!_prismaNotiAudioUnlocked) {
      _prismaNotiAudioEl.muted = true;
      _prismaNotiAudioEl.src = _PRISMA_SILENT_WAV;
      const p = _prismaNotiAudioEl.play();
      if (p && typeof p.then === 'function') {
        p.then(() => {
          _prismaNotiAudioEl.pause();
          _prismaNotiAudioEl.currentTime = 0;
          _prismaNotiAudioEl.muted = false;
          _prismaNotiAudioUnlocked = true;
        }).catch(() => { _prismaNotiAudioEl.muted = false; });
      } else {
        _prismaNotiAudioEl.muted = false;
        _prismaNotiAudioUnlocked = true;
      }
    }
  } catch (_) {}
}

// Unlock audio on the very first tap/click/key anywhere in the app
(function _bindPrismaNotiGestureUnlock() {
  const unlockOnce = () => {
    _ensurePrismaNotiAudioUnlocked();
    if (_prismaNotiAudioUnlocked) {
      document.removeEventListener('pointerdown', unlockOnce, true);
      document.removeEventListener('touchstart', unlockOnce, true);
      document.removeEventListener('keydown', unlockOnce, true);
    }
  };
  document.addEventListener('pointerdown', unlockOnce, true);
  document.addEventListener('touchstart', unlockOnce, true);
  document.addEventListener('keydown', unlockOnce, true);
})();

// v269: Exact Gemini 3.8 Live One-Shot Voice Synthesizer (mirrors Voice Mode voice_name/default/model 100%)
let _prismaNotiLiveSessCache = { profile: '', ts: 0, sess: null };
window.invalidatePrismaNotiVoiceCache = function () {
  _prismaNotiLiveSessCache = { profile: '', ts: 0, sess: null };
};

function _pcm16ChunksToWavBlob(chunks, sampleRate) {
  const rate = Number(sampleRate) || 24000;
  let totalBytes = 0;
  for (const c of chunks) totalBytes += c.byteLength;
  const wav = new ArrayBuffer(44 + totalBytes);
  const view = new DataView(wav);
  const writeStr = (off, s) => { for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); };
  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + totalBytes, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, 'data');
  view.setUint32(40, totalBytes, true);
  const out = new Uint8Array(wav, 44);
  let offset = 0;
  for (const c of chunks) {
    out.set(c, offset);
    offset += c.byteLength;
  }
  return new Blob([wav], { type: 'audio/wav' });
}

async function _getNotiGeminiLiveSession(forceFresh, preferredProfile) {
  const effProf = String(preferredProfile || (typeof lastStateCache !== 'undefined' && lastStateCache && lastStateCache.active_profile) || 'prisma').trim() || 'prisma';
  const now = Date.now();
  if (!forceFresh && _prismaNotiLiveSessCache.sess && _prismaNotiLiveSessCache.profile === effProf && (now - _prismaNotiLiveSessCache.ts) < 120000) {
    return _prismaNotiLiveSessCache.sess;
  }
  if (typeof api !== 'function') return null;
  // v271: Try target/active profile first, then fallback to 'prisma' so switching to another room/profile STILL uses Gemini 3.8 Live!
  const candidates = effProf === 'prisma' ? ['prisma'] : [effProf, 'prisma'];
  for (const pid of candidates) {
    try {
      const sess = await api('/api/profiles/' + encodeURIComponent(pid) + '/voice-session', {
        method: 'POST',
        body: JSON.stringify({ session_id: '', incognito: true }),
      });
      if (sess && sess.has_key && sess.ws_url && sess.api_key && sess.provider === 'gemini_live') {
        _prismaNotiLiveSessCache = { profile: effProf, ts: now, sess };
        return sess;
      }
    } catch (_) {}
  }
  return null;
}

function _synthGeminiLiveNotificationWav(spokenText, sess) {
  return new Promise((resolve) => {
    if (!sess || !sess.ws_url || !sess.api_key || typeof WebSocket === 'undefined') {
      resolve({ blob: null, model: '', voiceName: '', error: 'no_live_key' });
      return;
    }
    const model = String(sess.model || 'gemini-3.8-live').trim();
    if (model.includes('transcribe')) {
      resolve({ blob: null, model, voiceName: '', error: 'transcribe_model' });
      return;
    }
    // v269: Respect exact configured voice_name — if "" (default), omit speechConfig just like Voice Mode!
    const rawVoice = String(sess.voice_name == null ? '' : sess.voice_name).trim();
    const voiceName = rawVoice.toLowerCase() === 'default' ? '' : rawVoice;
    const wsUrl = `${sess.ws_url}?key=${encodeURIComponent(sess.api_key)}`;
    const pcmChunks = [];
    let sampleRate = 24000;
    let settled = false;
    let closeReason = '';
    let ws = null;

    const finish = (ok) => {
      if (settled) return;
      settled = true;
      if (idleTimerId) clearTimeout(idleTimerId);
      try { if (ws && ws.readyState <= 1) ws.close(1000, 'noti_done'); } catch (_) {}
      if (ok && pcmChunks.length > 0) {
        resolve({ blob: _pcm16ChunksToWavBlob(pcmChunks, sampleRate), model, voiceName: voiceName || 'default', error: '' });
      } else {
        resolve({ blob: null, model, voiceName: voiceName || 'default', error: closeReason || 'no_audio' });
      }
    };

    let idleTimerId = null;
    const resetIdleWatchdog = () => {
      if (idleTimerId) clearTimeout(idleTimerId);
      idleTimerId = setTimeout(() => finish(pcmChunks.length > 0), 20000);
    };
    resetIdleWatchdog();

    try {
      ws = new WebSocket(wsUrl);
    } catch (e) {
      closeReason = String((e && e.message) || 'ws_init_err');
      finish(false);
      return;
    }

    ws.onopen = () => {
      try {
        // v270: Match rooms-avatars-view.js setupConfig 100% (NO temperature field in BidiGenerateContentSetup!)
        const genCfg = voiceName
          ? {
              responseModalities: ['AUDIO'],
              speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName } } },
            }
          : { responseModalities: ['AUDIO'] };
        const setupPayload = {
          setup: {
            model: `models/${model}`,
            generationConfig: genCfg,
            systemInstruction: {
              parts: [{ text: 'You are Prisma\'s notification voice. Speak naturally, clearly, and steadily in English (or the language of the notification text). Read the notification completely without truncating, skipping words, or asking follow-up questions.' }],
            },
          },
        };
        ws.send(JSON.stringify(setupPayload));
      } catch (e) {
        closeReason = String((e && e.message) || 'ws_send_err');
        finish(false);
      }
    };

    ws.onmessage = async (ev) => {
      try {
        const raw = (typeof ev.data === 'string') ? ev.data : (ev.data && typeof ev.data.text === 'function' ? await ev.data.text() : '');
        if (!raw) return;
        const msg = JSON.parse(raw);
        resetIdleWatchdog();
        if (msg.setupComplete) {
          ws.send(JSON.stringify({
            clientContent: {
              turns: [{ role: 'user', parts: [{ text: `Read this notification aloud: ${spokenText}` }] }],
              turnComplete: true,
            },
          }));
          return;
        }
        const sc = msg.serverContent;
        if (sc && sc.modelTurn && Array.isArray(sc.modelTurn.parts)) {
          for (const part of sc.modelTurn.parts) {
            if (part && part.inlineData && part.inlineData.mimeType && part.inlineData.mimeType.startsWith('audio/pcm') && part.inlineData.data) {
              const rateMatch = String(part.inlineData.mimeType).match(/rate=(\d+)/i);
              if (rateMatch) sampleRate = parseInt(rateMatch[1], 10) || 24000;
              const bin = atob(part.inlineData.data);
              const bytes = new Uint8Array(bin.length);
              for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
              pcmChunks.push(bytes);
              resetIdleWatchdog();
            }
          }
        }
        if (sc && sc.turnComplete) {
          setTimeout(() => finish(pcmChunks.length > 0), 350);
        }
      } catch (_) {}
    };

    ws.onerror = () => { closeReason = 'ws_error'; finish(pcmChunks.length > 0); };
    ws.onclose = (ev) => {
      if (!closeReason && ev && ev.code && ev.code !== 1000) {
        closeReason = `ws_${ev.code}` + (ev.reason ? ':' + String(ev.reason).slice(0, 60) : '');
      }
      finish(pcmChunks.length > 0);
    };
  });
}

async function _playNotiAudioBlob(blob) {
  if (!blob || blob.size < 64) return false;
  // 1. v271: Prefer already-unlocked Web AudioContext + v264 Studio Mastering EQ FIRST
  //    (stays unlocked across room switches, background tabs & async fetches on Mobile Chrome!)
  if (typeof unlockPrismaTtsAudio === 'function') {
    const ctx = unlockPrismaTtsAudio();
    if (ctx && typeof ctx.decodeAudioData === 'function') {
      try {
        if (ctx.state === 'suspended') {
          await Promise.race([
            ctx.resume(),
            new Promise((_, rej) => setTimeout(() => rej(new Error('ctx_resume_timeout')), 900)),
          ]);
        }
        if (ctx.state === 'running') {
          const arrBuf = await blob.arrayBuffer();
          const audioBuf = await ctx.decodeAudioData(arrBuf.slice(0));
          if (window._prismaNotiActiveSrc) { try { window._prismaNotiActiveSrc.stop(0); } catch (_) {} }
          const src = ctx.createBufferSource();
          window._prismaNotiActiveSrc = src;
          src.buffer = audioBuf;
          const outNode = (typeof _ensureLiveAudioOutputChain === 'function') ? _ensureLiveAudioOutputChain(ctx) : ctx.destination;
          src.connect(outNode || ctx.destination);
          src.start(0);
          return true;
        }
      } catch (_) {}
    }
  }
  // 2. Fallback to persistent gesture-unlocked <audio> element
  try {
    if (!_prismaNotiAudioEl) {
      _prismaNotiAudioEl = new Audio();
      _prismaNotiAudioEl.setAttribute('playsinline', '');
    }
    if (_prismaNotiAudioUrl) { try { URL.revokeObjectURL(_prismaNotiAudioUrl); } catch (_) {} }
    _prismaNotiAudioUrl = URL.createObjectURL(blob);
    _prismaNotiAudioEl.muted = false;
    _prismaNotiAudioEl.volume = 1.0;
    _prismaNotiAudioEl.src = _prismaNotiAudioUrl;
    await _prismaNotiAudioEl.play();
    return true;
  } catch (_) {}
  return false;
}

async function _speakPrismaNotification(title, body, speakOpts) {
  const force = Boolean(speakOpts && speakOpts.force);
  if (!force && !_isPrismaNotiVoiceEnabled()) return;
  // Do not interrupt or overlap with active Voice Mode (Gemini Live handles job completion speech directly)
  const _voiceOpen = (typeof prismaVoice !== 'undefined' && !!prismaVoice.open);
  const _liveBusy = (typeof prismaLiveEngine !== 'undefined' && (
    prismaLiveEngine.connected
    || prismaLiveEngine.isSpeaking
    || (Array.isArray(prismaLiveEngine.activeSources) && prismaLiveEngine.activeSources.length > 0)
    || Date.now() < (prismaLiveEngine._serverRtcQueuedUntil || 0)
  ));
  if (!force && _voiceOpen && (_liveBusy || !document.hidden)) {
    return;
  }
  const now = Date.now();
  if (!force && now - prismaNotify.lastVoiceSpeakAt < 1800) return;
  prismaNotify.lastVoiceSpeakAt = now;

  const spokenBody = String((speakOpts && speakOpts.spokenBody) || body || '');
  const spoken = _buildPrismaNotiVoiceText(title, spokenBody);
  if (!spoken) return;

  const lang = ((typeof activeVoiceCfg !== 'undefined' && activeVoiceCfg && activeVoiceCfg.lang) || '')
    || ((document.getElementById('ttsLang') || {}).value)
    || 'en-US';
  const voiceName = ((typeof activeVoiceCfg !== 'undefined' && activeVoiceCfg && activeVoiceCfg.voice_name) || '');
  const hintEl = document.getElementById('prismaNotiPermHint');

  try {
    if ('mediaSession' in navigator && typeof MediaMetadata === 'function') {
      navigator.mediaSession.metadata = new MediaMetadata({
        title: String(title || 'Prisma Notification').slice(0, 80),
        artist: 'Prisma Gemini Live Voice',
        album: 'Notification',
        artwork: [{ src: '/icon-192.png', sizes: '192x192', type: 'image/png' }],
      });
    }
  } catch (_) {}

  // Priority 1 (v271): Exact Gemini 3.8 Live AI Voice configured on the profile (with 'prisma' fallback + 1 retry)
  let liveDiag = '';
  try {
    const liveSess = await _getNotiGeminiLiveSession(force, speakOpts && speakOpts.profileId);
    if (liveSess) {
      let resLive = await _synthGeminiLiveNotificationWav(spoken, liveSess);
      if ((!resLive || !resLive.blob) && resLive && resLive.error !== 'no_live_key' && resLive.error !== 'transcribe_model') {
        // Quick 1-time retry on transient WS disconnect
        resLive = await _synthGeminiLiveNotificationWav(spoken, liveSess);
      }
      if (resLive && resLive.blob) {
        const played = await _playNotiAudioBlob(resLive.blob);
        if (played) {
          const msgOk = `Notification voice: ${resLive.model} · Voice ${resLive.voiceName}`;
          if (hintEl) hintEl.textContent = msgOk;
          if (force && typeof toast === 'function') toast(msgOk, 'ok');
          return;
        }
        // v271: Gemini Live WAV succeeded but browser blocked autoplay — NEVER substitute robotic Browser TTS!
        // Queue it to play on the very next tap instead.
        const pendingBlob = resLive.blob;
        const playOnNextTap = () => {
          document.removeEventListener('pointerdown', playOnNextTap, true);
          document.removeEventListener('touchstart', playOnNextTap, true);
          _ensurePrismaNotiAudioUnlocked();
          _playNotiAudioBlob(pendingBlob);
        };
        document.addEventListener('pointerdown', playOnNextTap, true);
        document.addEventListener('touchstart', playOnNextTap, true);
        if (hintEl) hintEl.textContent = `Ready (${resLive.model}) — tap screen to play`;
        return;
      }
      liveDiag = (resLive && resLive.error) ? `${resLive.model} (${resLive.error})` : 'live_no_audio';
    } else {
      liveDiag = 'no_gemini_live_key';
    }
  } catch (_) {
    liveDiag = 'live_exception';
  }

  // Priority 2: Backend /api/tts (Edge Neural TTS / Google TTS)
  try {
    const ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
    const timer = ctrl ? setTimeout(() => { try { ctrl.abort(); } catch (_) {} }, 8000) : null;
    const res = await fetch('/api/tts', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: spoken, lang, voice: voiceName, prefer_ai_voice: true }),
      signal: ctrl ? ctrl.signal : undefined,
    });
    if (timer) clearTimeout(timer);
    if (res.ok) {
      const arrBuf = await res.arrayBuffer();
      if (arrBuf && arrBuf.byteLength > 128) {
        const mp3Blob = new Blob([arrBuf], { type: 'audio/mpeg' });
        if (await _playNotiAudioBlob(mp3Blob)) {
          const msgFb = `Switched to fallback /api/tts (Gemini Live: ${liveDiag || 'fallback'})`;
          if (hintEl) hintEl.textContent = msgFb;
          if (force && typeof toast === 'function') toast(msgFb, 'warn');
          return;
        }
      }
    }
  } catch (_) {}

  // Priority 3: Final fallback — Browser Web Speech API
  if ('speechSynthesis' in window) {
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(spoken);
      window._prismaNotiUtter = utter;
      utter.lang = lang;
      if (typeof pickBestVoice === 'function') {
        const v = pickBestVoice(lang);
        if (v) utter.voice = v;
      }
      window.speechSynthesis.speak(utter);
      if (hintEl && liveDiag) hintEl.textContent = `Switched to browser TTS (Gemini Live: ${liveDiag})`;
      return;
    } catch (_) {}
  }
  if (force && typeof toast === 'function') {
    toast('Browser blocked autoplay audio — tap anywhere once and retry', 'warn');
  }
}

function togglePrismaNotiSound(checked) {
  localStorage.setItem('prisma_noti_sound', checked ? '1' : '0');
  if (checked) _ensurePrismaNotiAudioUnlocked();
  _syncPrismaNotifyUI();
}
function togglePrismaNotiVoice(checked) {
  localStorage.setItem('prisma_noti_voice', checked ? '1' : '0');
  if (checked) _ensurePrismaNotiAudioUnlocked();
  _syncPrismaNotifyUI();
}
function setPrismaNotiMode(mode) {
  const m = String(mode || 'ai').trim();
  if (m === 'off') {
    localStorage.setItem('prisma_noti_sound', '0');
    localStorage.setItem('prisma_noti_voice', '0');
  } else if (m === 'chime') {
    localStorage.setItem('prisma_noti_sound', '1');
    localStorage.setItem('prisma_noti_voice', '0');
    _ensurePrismaNotiAudioUnlocked();
  } else {
    localStorage.setItem('prisma_noti_sound', '1');
    localStorage.setItem('prisma_noti_voice', '1');
    _ensurePrismaNotiAudioUnlocked();
  }
  _syncPrismaNotifyUI();
}

async function _playPrismaNotiChime() {
  if (!_isPrismaNotiSoundEnabled()) return;
  try {
    let ctx = (typeof unlockPrismaTtsAudio === 'function') ? unlockPrismaTtsAudio() : null;
    let owned = false;
    if (!ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      ctx = new AudioCtx();
      owned = true;
    }
    if (ctx.state === 'suspended' && typeof ctx.resume === 'function') {
      try { await ctx.resume(); } catch (_) {}
    }
    const now = ctx.currentTime + 0.01;
    const playTone = (freq, start, dur) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, start);
      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(0.22, start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + dur);
      osc.connect(gain); gain.connect(ctx.destination);
      osc.start(start); osc.stop(start + dur + 0.03);
    };
    playTone(1046.5, now, 0.18);        // C6
    playTone(1318.5, now + 0.11, 0.22); // E6
    playTone(1567.98, now + 0.22, 0.30); // G6
    if (owned) setTimeout(() => { try { ctx.close(); } catch (_) {} }, 750);
  } catch (_) {}
}

async function initPrismaNotificationServiceWorker() {
  if ('serviceWorker' in navigator) {
    try {
      prismaNotify.swReg = (await navigator.serviceWorker.getRegistration('/')) || (await navigator.serviceWorker.register('/sw.js', { scope: '/' }));
    } catch (_) {}
    try {
      navigator.serviceWorker.addEventListener('message', (ev) => {
        const d = ev && ev.data;
        if (d && d.type === 'PRISMA_JUMP_SESSION' && d.session_id) {
          jumpToNotifiedSession(d.session_id);
        }
      });
    } catch (_) {}
  }
  _syncPrismaNotifyUI();
}

function _syncPrismaNotifyUI() {
  const btn = document.getElementById('btnPrismaNotify');
  const dot = document.getElementById('prismaNotifyDot');
  const chkOs = document.getElementById('chkPrismaOsNoti');
  const chkSnd = document.getElementById('chkPrismaNotiSound');
  const chkVoice = document.getElementById('chkPrismaNotiVoice');
  const inpTpl = document.getElementById('inpPrismaNotiVoiceTpl');
  const hint = document.getElementById('prismaNotiPermHint');
  const perm = (typeof Notification !== 'undefined') ? Notification.permission : 'unsupported';
  const osOn = _isPrismaOsNotiEnabled() && perm === 'granted';
  if (btn) btn.classList.toggle('noti-on', osOn || _isPrismaNotiVoiceEnabled());
  if (dot) dot.classList.toggle('show', prismaNotify.unread > 0);
  // v266: ONLY clear OS badge/notifications when user is actively viewing the app (never while hidden!)
  if (!document.hidden && document.hasFocus() && typeof _syncPrismaAppBadge === 'function') {
    _syncPrismaAppBadge(prismaNotify.unread);
  }
  if (chkOs) chkOs.checked = _isPrismaOsNotiEnabled() && perm !== 'denied';
  if (chkSnd) chkSnd.checked = _isPrismaNotiSoundEnabled();
  if (chkVoice) chkVoice.checked = _isPrismaNotiVoiceEnabled();
  const selMode = document.getElementById('selPrismaNotiMode');
  if (selMode) {
    selMode.value = _isPrismaNotiVoiceEnabled() ? 'ai' : (_isPrismaNotiSoundEnabled() ? 'chime' : 'off');
    if (window.PrismaSelect && typeof window.PrismaSelect.sync === 'function') {
      window.PrismaSelect.sync(selMode);
    }
  }
  if (inpTpl && document.activeElement !== inpTpl) {
    inpTpl.value = _getPrismaNotiVoiceTemplate();
  }
  if (hint) {
    if (perm === 'granted') hint.textContent = 'System notifications enabled — showing title + details (AI voice active in-app)';
    else if (perm === 'denied') hint.textContent = 'Notifications blocked by browser — click the lock icon next to the URL to allow';
    else if (perm === 'unsupported') hint.textContent = 'This browser supports in-app notifications + chime/AI voice only';
    else hint.textContent = 'Enable the toggle above to request OS-level notification permission';
  }
  const listEl = document.getElementById('prismaNotiList');
  if (listEl) {
    if (!prismaNotify.items.length) {
      listEl.innerHTML = '<div style="font-size:11.5px;color:var(--text-3);text-align:center;padding:12px 6px">No new notifications yet — completed voice or chat tasks will appear here</div>';
    } else {
      listEl.innerHTML = prismaNotify.items.slice(0, 15).map((it) => `
        <button type="button" class="prisma-noti-item" onclick="jumpToNotifiedSession('${escapeHtml(it.sessionId || '')}');togglePrismaNotifyPop(null,false)">
          <strong><span>${escapeHtml(it.title)}</span><span style="font-size:10px;color:var(--text-3);font-weight:400">${escapeHtml(it.time)}</span></strong>
          <span>${escapeHtml(it.body)}</span>
        </button>
      `).join('');
    }
  }
}

async function togglePrismaOsNoti(checked) {
  localStorage.setItem('prisma_noti_os', checked ? '1' : '0');
  if (checked && typeof Notification !== 'undefined' && Notification.permission === 'default') {
    try {
      const res = await Notification.requestPermission();
      if (res === 'granted') {
        toast('System notifications enabled — task updates will appear immediately', 'ok');
      } else {
        toast('System notification permission not granted (in-app notifications remain active)', 'warn');
      }
    } catch (_) {}
  }
  _syncPrismaNotifyUI();
}

function togglePrismaNotifyPop(ev, force) {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById('prismaNotifyPop');
  if (!pop) return;
  const open = typeof force === 'boolean' ? force : !pop.classList.contains('open');
  pop.classList.toggle('open', open);
  if (open) {
    prismaNotify.unread = 0;
    _syncPrismaNotifyUI();
    if (typeof Notification !== 'undefined' && Notification.permission === 'default' && _isPrismaOsNotiEnabled()) {
      Notification.requestPermission().then(() => _syncPrismaNotifyUI()).catch(() => {});
    }
  }
}

function clearPrismaNotifications() {
  prismaNotify.items = [];
  prismaNotify.unread = 0;
  _syncPrismaNotifyUI();
}

function hidePrismaNotiBanner() {
  const b = document.getElementById('prismaNotiBanner');
  if (b) b.classList.remove('show');
  if (prismaNotify.bannerTimer) { clearTimeout(prismaNotify.bannerTimer); prismaNotify.bannerTimer = null; }
}

function onClickPrismaNotiBanner() {
  const sid = prismaNotify.bannerSid;
  hidePrismaNotiBanner();
  if (sid) jumpToNotifiedSession(sid);
}

async function jumpToNotifiedSession(sessionId) {
  if (!sessionId) return;
  try { window.focus(); } catch (_) {}
  if (typeof prismaVoice !== 'undefined' && prismaVoice.open && typeof closePrismaVoiceMode === 'function') {
    closePrismaVoiceMode();
  }
  try {
    if (typeof selectSession === 'function') {
      await selectSession(sessionId);
    } else {
      await api('/api/sessions/' + encodeURIComponent(sessionId) + '/resume', { method: 'POST' });
      if (typeof refreshState === 'function') await refreshState();
    }
  } catch (_) {}
}

function _buildRichOsNotiOptions(title, body, sessionId) {
  return {
    body: String(body || 'Completed successfully').slice(0, 280),
    icon: '/icon-192.png',
    badge: '/icon-192.png',
    tag: 'prisma-' + (sessionId || Date.now()),
    renotify: true,
    silent: false,
    timestamp: Date.now(),
    vibrate: [140, 70, 140],
    actions: [{ action: 'open', title: 'View Details' }],
    data: { session_id: sessionId, title, body },
  };
}

const _recentNotiFingerprints = new Map();
function firePrismaNotification(opts) {
  const title = String((opts && opts.title) || 'Prisma Notification').trim();
  const body = String((opts && opts.body) || 'Completed successfully').replace(/\s+/g, ' ').trim().slice(0, 280);
  const sessionId = String((opts && opts.sessionId) || '');
  const kind = String((opts && opts.kind) || '');
  const forceOs = Boolean(opts && opts.forceOs);
  if (kind !== 'test') {
    const fp = `${sessionId}|${title}|${body.slice(0, 80)}`;
    const nowTs = Date.now();
    const prevTs = _recentNotiFingerprints.get(fp) || 0;
    if (nowTs - prevTs < 6000) return;
    _recentNotiFingerprints.set(fp, nowTs);
    if (_recentNotiFingerprints.size > 40) {
      for (const [k, v] of _recentNotiFingerprints.entries()) {
        if (nowTs - v > 15000) _recentNotiFingerprints.delete(k);
      }
    }
  }
  const nowStr = new Date().toLocaleTimeString((window.PrismaI18n && window.PrismaI18n.locale) || 'en-US', { hour: '2-digit', minute: '2-digit' });

  prismaNotify.items.unshift({ title, body, sessionId, time: nowStr });
  if (prismaNotify.items.length > 25) prismaNotify.items.length = 25;
  prismaNotify.unread += 1;
  _syncPrismaNotifyUI();

  const forceVoice = Boolean(opts && opts.forceVoice);
  const spokenBody = String((opts && opts.spokenBody) || body || '');
  // Play AI Voice, gentle chime, or stay silent strictly based on Notification Audio Mode
  const notiMode = getPrismaNotiMode();
  if (forceVoice || notiMode === 'ai') {
    _speakPrismaNotification(title, body, { force: forceVoice, spokenBody });
  } else if (notiMode === 'chime') {
    _playPrismaNotiChime();
  }

  // In-app clickable floating banner
  const b = document.getElementById('prismaNotiBanner');
  const bt = document.getElementById('prismaNotiBannerTitle');
  const bb = document.getElementById('prismaNotiBannerBody');
  if (b && bt && bb) {
    prismaNotify.bannerSid = sessionId;
    bt.innerHTML = `<i class="ri-checkbox-circle-line" style="color:var(--accent)"></i> ${escapeHtml(title)}`;
    bb.textContent = body;
    b.classList.add('show');
    if (prismaNotify.bannerTimer) clearTimeout(prismaNotify.bannerTimer);
    prismaNotify.bannerTimer = setTimeout(hidePrismaNotiBanner, 9000);
  }

  // Tab title & vector SVG favicon badge when tab is in background
  if (document.hidden || !document.hasFocus()) {
    document.title = '(' + (prismaNotify.unread || 1) + ') ' + title + ' · Prisma';
    if (typeof setPrismaTabNotiFavicon === 'function') setPrismaTabNotiFavicon(true);
  }

  // OS / Chrome Android System Notification with full title + detailed body + icon
  const shouldShowOs = forceOs || document.hidden || !document.hasFocus();
  if (shouldShowOs && _isPrismaOsNotiEnabled() && typeof Notification !== 'undefined' && Notification.permission === 'granted') {
    const notiOpts = _buildRichOsNotiOptions(title, body, sessionId);
    const fallbackNewNoti = () => {
      try {
        const n = new Notification(title, { body: notiOpts.body, icon: notiOpts.icon, tag: notiOpts.tag, renotify: true });
        n.onclick = () => { try { window.focus(); } catch (_) {} n.close(); jumpToNotifiedSession(sessionId); };
      } catch (_) {}
    };
    if (prismaNotify.swReg && typeof prismaNotify.swReg.showNotification === 'function') {
      prismaNotify.swReg.showNotification(title, notiOpts).catch(fallbackNewNoti);
    } else if ('serviceWorker' in navigator && navigator.serviceWorker.ready) {
      navigator.serviceWorker.ready
        .then((reg) => reg.showNotification(title, notiOpts))
        .catch(fallbackNewNoti);
    } else {
      fallbackNewNoti();
    }
  }
}

async function testPrismaNotification() {
  // Unlock persistent <audio> and AudioContext synchronously inside user click gesture!
  _ensurePrismaNotiAudioUnlocked();
  if (_isPrismaOsNotiEnabled() && typeof Notification !== 'undefined' && Notification.permission === 'default') {
    try { await Notification.requestPermission(); } catch (_) {}
    _syncPrismaNotifyUI();
  }
  const activeSid = (typeof lastStateCache !== 'undefined' && lastStateCache && lastStateCache.session_id) || '';
  const mode = getPrismaNotiMode();
  firePrismaNotification({
    title: 'Prisma Test Notification',
    body: mode === 'ai'
      ? 'System analysis completed. Showing details and reading AI notification aloud.'
      : (mode === 'chime' ? 'Test notification with chime sound (Chime Only)' : 'Test notification in silent mode (Mute)'),
    sessionId: activeSid,
    kind: 'test',
    forceOs: true,
    forceVoice: mode === 'ai',
  });
  if (typeof toast === 'function') {
    if (mode === 'chime') toast('Test notification: chime played', 'ok');
    else if (mode === 'off') toast('Notification sound muted: silent mode', 'info');
  }
}

async function _resolveSessionReplyPreview(sid, fallbackRoomName) {
  try {
    // 1. Check current loaded state cache first
    if (typeof lastStateCache !== 'undefined' && lastStateCache && lastStateCache.session_id === sid && Array.isArray(lastStateCache.messages)) {
      for (let i = lastStateCache.messages.length - 1; i >= 0; i--) {
        const m = lastStateCache.messages[i];
        if (m && m.role === 'assistant' && m.content) {
          const clean = (typeof cleanTextForTTS === 'function' ? cleanTextForTTS(m.content) : String(m.content)).replace(/\s+/g, ' ').trim();
          if (clean) return clean.slice(0, 1200);
        }
      }
    }
    // 2. Fetch summary from backend for another room
    if (sid && typeof api === 'function') {
      const data = await api('/api/sessions/' + encodeURIComponent(sid));
      const msgs = (data && Array.isArray(data.messages)) ? data.messages : [];
      for (let i = msgs.length - 1; i >= 0; i--) {
        const m = msgs[i];
        if (m && m.role === 'assistant' && m.content) {
          const clean = (typeof cleanTextForTTS === 'function' ? cleanTextForTTS(m.content) : String(m.content)).replace(/\s+/g, ' ').trim();
          if (clean) return clean.slice(0, 1200);
        }
      }
    }
  } catch (_) {}
  return `Room "${fallbackRoomName}" has a new reply ready`;
}

// Detect normal chat session completions (when a running session finishes!)
function onPrismaRunningSessionsDiff(prevMap, nextMap) {
  const activeSid = (lastStateCache && lastStateCache.session_id) || '';
  Object.keys(prevMap).forEach((sid) => {
    if (!nextMap[sid]) {
      const info = prevMap[sid] || {};
      // Skip if it's already a voice_job (handled with richer result summary by voice job watcher)
      if (String(info.title || '').startsWith('🎙️ ')) return;
      const isUserLookingRightHere = !document.hidden && (typeof document.hasFocus !== 'function' || document.hasFocus()) && sid === activeSid;
      if (!isUserLookingRightHere) {
        const roomName = info.title || 'Chat Room';
        _resolveSessionReplyPreview(sid, roomName).then((preview) => {
          firePrismaNotification({
            title: `Prisma · ${roomName}`,
            body: preview.slice(0, 280),
            spokenBody: preview,
            sessionId: sid,
            kind: 'chat_done',
          });
        });
      }
    }
  });
}

// Global Voice Background Job Watcher — keeps running EVEN AFTER Voice Mode is closed or tab is backgrounded!
async function pollVoiceJobsForNotifications() {
  try {
    const r = await api('/api/voice/jobs');
    const jobs = (r && Array.isArray(r.jobs)) ? r.jobs : [];
    if (!prismaNotify.seededVoiceJobs) {
      jobs.forEach(j => {
        if (j && (j.status === 'completed' || j.status === 'error')) prismaNotify.notifiedVoiceJobs.add(j.job_id);
      });
      prismaNotify.seededVoiceJobs = true;
      return;
    }
    for (const j of jobs) {
      if (!j || !j.job_id) continue;
      if (j.status === 'awaiting_approval' && j.pending_approval) {
        const cmd = j.pending_approval.command || j.pending_approval.path || 'System command';
        const key = `${j.job_id}:${cmd}`;
        if (!prismaNotify.notifiedVoiceApprovals.has(key)) {
          prismaNotify.notifiedVoiceApprovals.add(key);
          const voiceActive = typeof prismaVoice !== 'undefined' && prismaVoice.open && !document.hidden;
          if (!voiceActive) {
            firePrismaNotification({
              title: 'Prisma Awaiting Approval',
              body: `Task "${j.title}" requests approval: ${String(cmd).slice(0, 160)}`,
              sessionId: j.session_id || '',
              kind: 'approval',
            });
          }
        }
      } else if ((j.status === 'completed' || j.status === 'error') && !prismaNotify.notifiedVoiceJobs.has(j.job_id)) {
        prismaNotify.notifiedVoiceJobs.add(j.job_id);
        const voiceOpenFocused = typeof prismaVoice !== 'undefined' && prismaVoice.open && !document.hidden && document.hasFocus();
        // Always notify when Voice Mode is closed OR tab/app is in background!
        if (!voiceOpenFocused) {
          const isOk = j.status === 'completed';
          const fullVoice = isOk
            ? String(j.result || 'Task completed successfully').replace(/\s+/g, ' ').trim()
            : ('Error: ' + String(j.error || 'unknown').trim());
          firePrismaNotification({
            title: isOk ? `Background task finished: ${j.title}` : `Background task failed: ${j.title}`,
            body: fullVoice.slice(0, 280),
            spokenBody: fullVoice.slice(0, 1200),
            sessionId: j.session_id || '',
            kind: isOk ? 'voice_job_done' : 'voice_job_err',
          });
        }
      }
    }
  } catch (_) {}
}

document.addEventListener('click', (e) => {
  const pop = document.getElementById('prismaNotifyPop');
  const wrap = document.getElementById('prismaNotifyWrap');
  if (pop && pop.classList.contains('open') && wrap && !wrap.contains(e.target)) {
    pop.classList.remove('open');
  }
});
window.addEventListener('focus', () => { if (typeof updatePrismaTabTitle === 'function') updatePrismaTabTitle(); });
document.addEventListener('visibilitychange', () => { if (!document.hidden && typeof updatePrismaTabTitle === 'function') updatePrismaTabTitle(); });

// Handle #session=<id> deep-link on load
setTimeout(() => {
  initPrismaNotificationServiceWorker();
  pollVoiceJobsForNotifications();
  let _lastVJobPollAt = 0;
  setInterval(() => {
    const vActive = !!(document.getElementById('voiceOverlay')?.classList.contains('open') || (typeof prismaNotiKnownJobs === 'object' && Object.values(prismaNotiKnownJobs).some(s => s === 'running' || s === 'awaiting_approval')));
    // v266: Keep lightweight 15s background polling when OS or Voice notification is enabled
    if (document.hidden && !_isPrismaOsNotiEnabled() && !_isPrismaNotiVoiceEnabled()) return;
    const minGap = document.hidden ? 15000 : (vActive ? 4000 : 25000);
    if (Date.now() - _lastVJobPollAt < minGap) return;
    _lastVJobPollAt = Date.now();
    pollVoiceJobsForNotifications();
  }, 4000);
  const m = String(window.location.hash || '').match(/#session=([^&]+)/);
  if (m && m[1]) {
    const sid = decodeURIComponent(m[1]);
    setTimeout(() => jumpToNotifiedSession(sid), 700);
  }
}, 600);

function _syncPrismaAppBadge(unreadCount) {
  // v266: Always clear OS app badge so Android One UI never shows a phantom stuck '1' badge,
  // but ONLY close active OS notifications when user is actively viewing the app (not in background!)
  const shouldShowBadge = false;
  try {
    if (typeof navigator.clearAppBadge === 'function') {
      navigator.clearAppBadge().catch(() => {});
    }
  } catch (_) {}
  if (!shouldShowBadge && !document.hidden && document.hasFocus() && navigator.serviceWorker) {
    try {
      if (navigator.serviceWorker.controller) {
        navigator.serviceWorker.controller.postMessage({ type: 'PRISMA_CLEAR_BADGE' });
      }
    } catch (_) {}
    if (typeof navigator.serviceWorker.getRegistrations === 'function') {
      navigator.serviceWorker.getRegistrations().then(regs => {
        regs.forEach(reg => {
          try {
            if (reg.active) reg.active.postMessage({ type: 'PRISMA_CLEAR_BADGE' });
          } catch (_) {}
          if (typeof reg.getNotifications === 'function') {
            reg.getNotifications().then(list => list.forEach(noti => { try { noti.close(); } catch (_) {} })).catch(() => {});
          }
        });
      }).catch(() => {});
    }
  }
}

(function _initPrismaBadgeAutoClear() {
  const _clearNow = () => {
    if (!document.hidden && document.hasFocus()) {
      prismaNotify.unread = 0;
      _syncPrismaAppBadge(0);
    }
  };
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      prismaNotify.unread = 0;
      _syncPrismaNotifyUI();
    }
  });
  window.addEventListener('focus', () => {
    prismaNotify.unread = 0;
    _syncPrismaNotifyUI();
  });
  window.addEventListener('pageshow', _clearNow);
  _clearNow();
  setTimeout(_clearNow, 400);
  setTimeout(_clearNow, 1500);
})();
