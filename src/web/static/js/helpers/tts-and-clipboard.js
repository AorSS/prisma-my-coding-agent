/* Prisma Helper: Clipboard & Web Speech TTS Controls */
function copyText(str, label = 'คัดลอกข้อความแล้ว') {
  navigator.clipboard.writeText(String(str || '')).then(() => toast(label, 'ok'));
}

function cleanTextForTTS(raw) {
  return String(raw || '')
    .replace(/```[\s\S]*?```/g, ' (ส่วนโค้ด) ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\[[^\]]+\]/g, '')
    .replace(/[*#_~>|]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}
function pickBestVoice(langCode) {
  const voices = window.speechSynthesis.getVoices() || [];
  const prefix = (langCode || 'en-US').toLowerCase().split('-')[0];
  const matching = voices.filter(v => (v.lang || '').toLowerCase().startsWith(prefix));
  if (!matching.length) return null;
  const preferred = matching.find(v => /premwadee|niwat|pattara|google|kanya|natural|online/i.test(v.name));
  return preferred || matching[0];
}
let currentTtsAudio = null;
let currentTtsSource = null;
let currentTtsBtn = null;
let _currentTtsOnEnd = null;
let _ttsSpeakSeq = 0;
const _TTS_PLAY_HTML = '<i class="ri-volume-up-line"></i> อ่านออกเสียง';
const _TTS_STOP_HTML = '<i class="ri-stop-circle-line"></i> หยุดอ่านออกเสียง';
function _resetTtsBtn() {
  if (currentTtsBtn) {
    currentTtsBtn.innerHTML = _TTS_PLAY_HTML;
    currentTtsBtn.classList.remove('btn-primary');
    currentTtsBtn = null;
  }
}
function _finishTtsPlayback() {
  _resetTtsBtn();
  const cb = _currentTtsOnEnd;
  _currentTtsOnEnd = null;
  if (typeof cb === 'function') {
    try { cb(); } catch (_) {}
  }
}
function unlockPrismaTtsAudio() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return null;
    if (typeof prismaLiveEngine !== 'undefined') {
      if (!prismaLiveEngine.playCtx || prismaLiveEngine.playCtx.state === 'closed') {
        try { prismaLiveEngine.playCtx = new AudioCtx({ sampleRate: 24000, latencyHint: 'playback' }); } catch (_) { prismaLiveEngine.playCtx = new AudioCtx(); }
      }
      if (prismaLiveEngine.playCtx && prismaLiveEngine.playCtx.state === 'suspended') {
        prismaLiveEngine.playCtx.resume().catch(() => {});
      }
      return prismaLiveEngine.playCtx;
    }
  } catch (_) {}
  return null;
}
function _splitTtsIntoChunks(text, maxLen = 700) {
  const s = String(text || '').trim();
  if (!s) return [];
  if (s.length <= maxLen) return [s];
  const parts = s.split(/([\.\!\?\n]+|\s+)/);
  const chunks = [];
  let cur = '';
  for (const raw of parts) {
    if (!raw) continue;
    if (raw.length > maxLen) {
      if (cur.trim()) { chunks.push(cur.trim()); cur = ''; }
      for (let i = 0; i < raw.length; i += maxLen) {
        chunks.push(raw.slice(i, i + maxLen).trim());
      }
      continue;
    }
    if ((cur.length + raw.length) > maxLen && cur.trim()) {
      chunks.push(cur.trim());
      cur = raw;
    } else {
      cur += raw;
    }
  }
  if (cur.trim()) chunks.push(cur.trim());
  return chunks.filter(Boolean);
}

async function _fetchTtsChunkAudio(chunkText, lang) {
  const res = await fetch('/api/tts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: chunkText, lang }),
  });
  if (!res.ok) return null;
  const arrBuf = await res.arrayBuffer();
  return (arrBuf && arrBuf.byteLength > 128) ? arrBuf : null;
}

function _playTtsBuffer(arrBuf, seq, isFirst, opts) {
  return new Promise(async (resolve) => {
    if (seq !== _ttsSpeakSeq) return resolve(false);
    const ctx = unlockPrismaTtsAudio();
    if (ctx && typeof ctx.decodeAudioData === 'function') {
      try {
        if (ctx.state === 'suspended') await ctx.resume();
        const audioBuf = await ctx.decodeAudioData(arrBuf.slice(0));
        if (seq !== _ttsSpeakSeq) return resolve(false);
        const src = ctx.createBufferSource();
        src.buffer = audioBuf;
        src.connect(ctx.destination);
        currentTtsSource = src;
        if (isFirst && opts && typeof opts.onStart === 'function') { try { opts.onStart(); } catch (_) {} }
        src.onended = () => {
          if (currentTtsSource === src) currentTtsSource = null;
          resolve(seq === _ttsSpeakSeq);
        };
        src.start(0);
        return;
      } catch (_) {}
    }
    try {
      const blob = new Blob([arrBuf], { type: 'audio/mpeg' });
      const url = URL.createObjectURL(blob);
      currentTtsAudio = new Audio(url);
      currentTtsAudio.onended = () => { URL.revokeObjectURL(url); currentTtsAudio = null; resolve(seq === _ttsSpeakSeq); };
      currentTtsAudio.onerror = () => { URL.revokeObjectURL(url); currentTtsAudio = null; resolve(false); };
      if (isFirst && opts && typeof opts.onStart === 'function') { try { opts.onStart(); } catch (_) {} }
      await currentTtsAudio.play();
    } catch (_) {
      resolve(false);
    }
  });
}

function _speakWebSpeechQueue(chunks, lang, seq, opts) {
  return new Promise((resolve) => {
    if (!('speechSynthesis' in window) || !chunks.length) return resolve(false);
    let idx = 0;
    const voice = pickBestVoice(lang);
    const next = () => {
      if (seq !== _ttsSpeakSeq || idx >= chunks.length) return resolve(true);
      const utter = new SpeechSynthesisUtterance(chunks[idx]);
      utter.lang = lang;
      if (voice) utter.voice = voice;
      if (idx === 0 && opts && typeof opts.onStart === 'function') { try { opts.onStart(); } catch (_) {} }
      idx++;
      utter.onend = () => next();
      utter.onerror = () => next();
      window.speechSynthesis.speak(utter);
    };
    next();
  });
}

async function speakText(text, btnEl, opts) {
  if (btnEl && currentTtsBtn === btnEl) {
    stopSpeaking();
    return;
  }
  const cleaned = cleanTextForTTS(text);
  if (!cleaned) {
    if (opts && typeof opts.onEnd === 'function') { try { opts.onEnd(); } catch (_) {} }
    return;
  }
  stopSpeaking();
  const seq = ++_ttsSpeakSeq;
  _currentTtsOnEnd = (opts && typeof opts.onEnd === 'function') ? opts.onEnd : null;
  if (btnEl) {
    currentTtsBtn = btnEl;
    btnEl.innerHTML = _TTS_STOP_HTML;
    btnEl.classList.add('btn-primary');
  }
  const lang = (opts && opts.lang)
    || ((typeof prismaVoice !== 'undefined' && prismaVoice.open && typeof activeVoiceCfg !== 'undefined' && activeVoiceCfg.lang) ? activeVoiceCfg.lang : '')
    || ((document.getElementById('ttsLang') || {}).value)
    || 'en-US';

  const chunks = _splitTtsIntoChunks(cleaned, 700);
  let playedViaServer = false;
  try {
    let nextPromise = _fetchTtsChunkAudio(chunks[0], lang);
    for (let i = 0; i < chunks.length; i++) {
      if (seq !== _ttsSpeakSeq) return;
      const buf = await nextPromise;
      if (seq !== _ttsSpeakSeq) return;
      if (i + 1 < chunks.length) {
        nextPromise = _fetchTtsChunkAudio(chunks[i + 1], lang).catch(() => null);
      }
      if (!buf) {
        if (!playedViaServer) break;
        continue;
      }
      playedViaServer = true;
      const ok = await _playTtsBuffer(buf, seq, i === 0, opts);
      if (!ok || seq !== _ttsSpeakSeq) return;
    }
    if (playedViaServer) {
      if (seq === _ttsSpeakSeq) _finishTtsPlayback();
      return;
    }
  } catch (_) {}

  if (seq !== _ttsSpeakSeq) return;
  if (!('speechSynthesis' in window)) { _finishTtsPlayback(); toast('Cannot play audio (offline)', 'err'); return; }
  const wsChunks = _splitTtsIntoChunks(cleaned, 190);
  await _speakWebSpeechQueue(wsChunks, lang, seq, opts);
  if (seq === _ttsSpeakSeq) _finishTtsPlayback();
}
function stopSpeaking() {
  _ttsSpeakSeq++;
  if (currentTtsSource) {
    try { currentTtsSource.onended = null; currentTtsSource.stop(); } catch (_) {}
    currentTtsSource = null;
  }
  if (currentTtsAudio) {
    try { currentTtsAudio.onended = null; currentTtsAudio.onerror = null; currentTtsAudio.pause(); } catch (_) {}
    currentTtsAudio = null;
  }
  if ('speechSynthesis' in window) { try { window.speechSynthesis.cancel(); } catch (_) {} }
  _finishTtsPlayback();
}

let lbGallery = [];
let lbIndex = 0;
let lbIsPending = false;
let lbScale = 1.0;
let lbPanX = 0, lbPanY = 0;
let lbDragging = false, lbDragStartX = 0, lbDragStartY = 0;
window.addEventListener('mousemove', e => {
  if (!lbDragging) return;
  lbPanX = e.clientX - lbDragStartX; lbPanY = e.clientY - lbDragStartY;
  lbApplyTransform();
});
window.addEventListener('mouseup', () => {
  if (!lbDragging) return;
  lbDragging = false;
  const el = document.getElementById('lbMainImg');
  if (el) el.classList.remove('dragging');
});

