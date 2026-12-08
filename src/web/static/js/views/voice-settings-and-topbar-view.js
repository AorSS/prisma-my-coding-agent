/* Modular part 2 extracted from views/rooms-avatars-view.js */
function onVoiceModeSelectChange() {
  const mode = (document.getElementById('voiceCfgMode') || {}).value || 'hybrid';
  document.querySelectorAll('.voice-native-field').forEach(el => {
    el.style.opacity = mode === 'native_realtime' ? '1' : '0.55';
  });
}

async function loadProfileVoiceSettings(pid) {
  const target = pid || ((document.getElementById('cfgScopeProfile') || {}).value === '__core__'
    ? ((lastStateCache && lastStateCache.active_profile) || 'prisma')
    : ((document.getElementById('cfgScopeProfile') || {}).value || (lastStateCache && lastStateCache.active_profile) || 'prisma'));
  try {
    const r = await api('/api/profiles/' + encodeURIComponent(target) + '/voice');
    if (r && r.voice) {
      activeVoiceCfg = r.voice; if (typeof window.invalidatePrismaNotiVoiceCache === 'function') window.invalidatePrismaNotiVoiceCache();
      const setV = (id, val) => { const el = document.getElementById(id); if (el) { el.value = val || ''; if (el.tagName === 'SELECT' && typeof syncPrismaSelect === 'function') syncPrismaSelect(el); } };
      setV('voiceCfgMode', r.voice.mode || 'hybrid');
      setV('voiceCfgLang', r.voice.lang || 'en-US');
      setV('voiceCfgProvider', r.voice.provider || 'gemini_live');
      setV('voiceCfgModel', r.voice.model || '');
      setV('voiceCfgApiKey', '');
      setV('voiceCfgName', r.voice.voice_name || 'Aoede');
      const as = document.getElementById('voiceCfgAutoSpeak'); if (as) as.checked = !!r.voice.auto_speak;
      const bi = document.getElementById('voiceCfgBargeIn'); if (bi) bi.checked = !!r.voice.barge_in;
      setV('voiceCfgAsrMode', r.voice.asr_mode || 'always');
      setV('voiceCfgAsrModel', r.voice.asr_model || 'gemini-3.5-flash-lite');
      setV('voiceCfgAsrEndpoint', r.voice.asr_endpoint || 'https://generativelanguage.googleapis.com/v1beta');
      setV('voiceCfgAsrApiKey', '');
      const akEl = document.getElementById('voiceCfgAsrApiKey');
      if (akEl) akEl.placeholder = r.voice.has_asr_api_key ? 'บันทึกคีย์เฉพาะถอดเสียงแล้ว (เว้นว่างถ้าไม่เปลี่ยน)' : 'เว้นว่างเพื่อใช้ Gemini Key / คีย์เสียงอัตโนมัติ';
      onVoiceModeSelectChange();
      try {
        localStorage.setItem('prisma_voice_shadow_asr', r.voice.asr_mode || 'always');
        const mVal = r.voice.asr_model || 'gemini-3.5-flash-lite';
        if (['gemini-3.5-flash-lite', 'gemini-3.5-flash', 'follow_main', 'follow_voice'].includes(mVal)) {
          localStorage.setItem('prisma_voice_shadow_model', mVal);
        } else {
          localStorage.setItem('prisma_voice_shadow_model', 'custom');
          localStorage.setItem('prisma_voice_shadow_model_custom', mVal);
        }
        const epVal = r.voice.asr_endpoint || 'https://generativelanguage.googleapis.com/v1beta';
        if (!epVal || epVal === 'google_direct' || epVal === 'https://generativelanguage.googleapis.com/v1beta') {
          localStorage.setItem('prisma_voice_shadow_endpoint', 'google_direct');
        } else if (epVal === 'follow_main') {
          localStorage.setItem('prisma_voice_shadow_endpoint', 'follow_main');
        } else {
          localStorage.setItem('prisma_voice_shadow_endpoint', 'custom');
          localStorage.setItem('prisma_voice_shadow_endpoint_custom', epVal);
        }
      } catch (_) {}
    }
  } catch (_) {}
}

async function saveProfileVoiceSettings() {
  const scope = (document.getElementById('cfgScopeProfile') || {}).value;
  const target = (scope && scope !== '__core__') ? scope : ((lastStateCache && lastStateCache.active_profile) || 'prisma');
  const payload = {
    mode: (document.getElementById('voiceCfgMode') || {}).value || 'hybrid',
    lang: (document.getElementById('voiceCfgLang') || {}).value || 'en-US',
    provider: (document.getElementById('voiceCfgProvider') || {}).value || 'gemini_live',
    model: (document.getElementById('voiceCfgModel') || {}).value.trim(),
    api_key: (document.getElementById('voiceCfgApiKey') || {}).value.trim(),
    voice_name: (document.getElementById('voiceCfgName') || {}).value.trim(),
    auto_speak: !!(document.getElementById('voiceCfgAutoSpeak') || {}).checked,
    barge_in: !!(document.getElementById('voiceCfgBargeIn') || {}).checked,
    asr_mode: (document.getElementById('voiceCfgAsrMode') || {}).value || 'always',
    asr_model: (document.getElementById('voiceCfgAsrModel') || {}).value.trim() || 'gemini-3.5-flash-lite',
    asr_endpoint: (document.getElementById('voiceCfgAsrEndpoint') || {}).value.trim() || 'https://generativelanguage.googleapis.com/v1beta',
    asr_api_key: (document.getElementById('voiceCfgAsrApiKey') || {}).value.trim(),
  };
  try {
    const r = await api('/api/profiles/' + encodeURIComponent(target) + '/voice', { method: 'PUT', body: JSON.stringify(payload) });
    if (r && r.voice) {
      activeVoiceCfg = r.voice; if (typeof window.invalidatePrismaNotiVoiceCache === 'function') window.invalidatePrismaNotiVoiceCache();
      const modeEl = document.getElementById('voiceCfgMode');
      if (modeEl) {
        modeEl.value = r.voice.mode || payload.mode;
        if (typeof syncPrismaSelect === 'function') syncPrismaSelect(modeEl);
      }
      onVoiceModeSelectChange();
    }
    if (window.PrismaUX && typeof window.PrismaUX.markSettingsDirty === 'function') window.PrismaUX.markSettingsDirty(false);
    const sticky = document.getElementById('smMobileStickySave');
    if (sticky) sticky.classList.remove('visible');
    toast(`Saved voice settings (${payload.mode === 'native_realtime' ? 'Native Realtime' : 'Universal Hybrid'}) for @${target}`, 'ok');
  } catch (e) { toast(e.message || 'Failed to save voice settings', 'err'); }
}

// Wire Real-Time Hands-Free Web Speech Recognition + Auto-Restart + Mobile-Safe TTS inside Prisma Voice Mode (v242)
let prismaSpeechRec = null;
window._hybridTtsSpeaking = false;
window._hybridWaitingReply = false;
window._hybridRecRestartTimer = null;
window._lastHybridSpokenKey = '';

function _getLatestAssistantMsgKey() {
  const msgs = (lastStateCache && lastStateCache.messages) || [];
  for (let i = msgs.length - 1; i >= 0; i--) {
    const m = msgs[i];
    if (m && m.role === 'assistant' && m.content) {
      return ((lastStateCache && lastStateCache.session_id) || '') + '|' + i + '|' + String(m.content).slice(0, 80);
    }
  }
  return '';
}

function startHandsFreeListening() {
  if (window._hybridRecRestartTimer) { clearTimeout(window._hybridRecRestartTimer); window._hybridRecRestartTimer = null; }
  if (!prismaVoice.open || !prismaVoice.micOn || prismaLiveEngine.connected || window._hybridTtsSpeaking || window._hybridWaitingReply) return;
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const lbl = document.getElementById('voiceStatusLbl');
  if (!SR) {
    if (lbl) lbl.textContent = `โหมด ${activeVoiceCfg.mode === 'native_realtime' ? 'Native Realtime' : 'Hybrid'} · เบราว์เซอร์นี้ไม่รองรับไมค์อัตโนมัติ (พิมพ์คุยในกล่องด้านล่างได้ทันที)`;
    return;
  }
  stopHandsFreeListening();
  const rec = new SR();
  rec.lang = activeVoiceCfg.lang || 'en-US';
  rec.continuous = true;
  rec.interimResults = true;
  rec.onresult = (ev) => {
    let finalTxt = '', interimTxt = '';
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const tr = ev.results[i][0].transcript;
      if (ev.results[i].isFinal) finalTxt += tr; else interimTxt += tr;
    }
    if (interimTxt && activeVoiceCfg.barge_in) {
      if (typeof stopSpeaking === 'function') stopSpeaking();
      else if (window.speechSynthesis) window.speechSynthesis.cancel();
    }
    if (interimTxt && lbl) lbl.textContent = 'กำลังฟัง: "' + interimTxt.trim() + '"';
    if (finalTxt.trim()) {
      window._hybridWaitingReply = true;
      stopHandsFreeListening();
      const inp = document.getElementById('voiceChatInput');
      if (inp) inp.value = finalTxt.trim();
      sendVoiceOverlayChat();
    }
  };
  rec.onerror = (ev) => {
    const err = (ev && ev.error) || '';
    if (err === 'not-allowed' || err === 'service-not-allowed') {
      if (lbl) lbl.textContent = 'ไม่ได้รับสิทธิ์ใช้ไมโครโฟน — กรุณาอนุญาตไมค์ในเบราว์เซอร์แล้วแตะปุ่มไมค์อีกครั้ง';
      prismaVoice.micOn = false;
      prismaVoice.mode = 'idle';
      return;
    }
    if (err === 'network' || err === 'audio-capture') {
      if (lbl) lbl.textContent = err === 'network'
        ? 'เบราว์เซอร์ไม่สามารถเชื่อมต่อบริการถอดเสียง (network) — แนะนำตั้งโมเดลเสียงสด (Gemini Live) หรือพิมพ์คุยด้านล่าง'
        : 'ไม่พบไมโครโฟนหรือไมค์ถูกใช้งานอยู่ — กรุณาตรวจสอบอุปกรณ์แล้วลองใหม่';
      prismaVoice.micOn = false;
      prismaVoice.mode = 'idle';
      return;
    }
    // Transient errors (no-speech, aborted) are handled by onend auto-restart
  };
  rec.onend = () => {
    if (prismaSpeechRec === rec) prismaSpeechRec = null;
    if (prismaVoice.open && prismaVoice.micOn && !prismaLiveEngine.connected && !window._hybridTtsSpeaking && !window._hybridWaitingReply) {
      window._hybridRecRestartTimer = setTimeout(() => {
        window._hybridRecRestartTimer = null;
        startHandsFreeListening();
      }, 260);
    }
  };
  try {
    rec.start();
    prismaSpeechRec = rec;
    prismaVoice.mode = 'listening';
  } catch (_) {}
}
function stopHandsFreeListening() {
  if (window._hybridRecRestartTimer) { clearTimeout(window._hybridRecRestartTimer); window._hybridRecRestartTimer = null; }
  if (prismaSpeechRec) {
    const r = prismaSpeechRec;
    prismaSpeechRec = null;
    try { r.onend = null; r.stop(); } catch (_) {}
  }
}

function speakHybridVoiceReply(text, msgKey) {
  if (!text || !prismaVoice.open || prismaLiveEngine.connected) return;
  if (msgKey && window._lastHybridSpokenKey === msgKey) return;
  if (msgKey) window._lastHybridSpokenKey = msgKey;
  window._hybridWaitingReply = false;
  window._hybridTtsSpeaking = true;
  // Pause SpeechRecognition during AI TTS so Android releases voice-rec audio focus (full speaker volume + zero echo!)
  stopHandsFreeListening();
  prismaVoice.mode = 'speaking';
  const lbl = document.getElementById('voiceStatusLbl');
  _setVoiceStatusText(lbl, 'Prisma กำลังพูดตอบ... (แตะปุ่มไมค์เพื่อพูดแทรกได้ทันที)', 'Prisma speaking... (tap mic to interrupt)');
  if (typeof renderVoiceOverlayMessages === 'function') renderVoiceOverlayMessages(true);
  const doneSpeaking = () => {
    window._hybridTtsSpeaking = false;
    if (prismaVoice.open && !prismaLiveEngine.connected) {
      prismaVoice.mode = prismaVoice.micOn ? 'listening' : 'idle';
      _setVoiceStatusText(lbl, prismaVoice.micOn ? 'กำลังฟังเสียงคุณ...' : 'พร้อมคุย', prismaVoice.micOn ? 'Listening...' : 'Voice ready');
      if (prismaVoice.micOn) {
        window._hybridRecRestartTimer = setTimeout(() => {
          window._hybridRecRestartTimer = null;
          startHandsFreeListening();
        }, 220);
      }
    }
  };
  if (typeof speakText === 'function') {
    speakText(text, null, { lang: activeVoiceCfg.lang || 'en-US', onEnd: doneSpeaking });
  } else {
    doneSpeaking();
  }
}

const _origOpenVoice = typeof openPrismaVoiceMode === 'function' ? openPrismaVoiceMode : null;
openPrismaVoiceMode = async function() {
  window._hybridTtsSpeaking = false;
  window._hybridWaitingReply = false;
  window._lastHybridSpokenKey = _getLatestAssistantMsgKey();
  if (typeof unlockWebRtcAec3AudioEl === 'function') unlockWebRtcAec3AudioEl();
  if (typeof unlockPrismaTtsAudio === 'function') {
    unlockPrismaTtsAudio();
  } else {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx && !prismaLiveEngine.playCtx) {
        try { prismaLiveEngine.playCtx = new AudioCtx({ sampleRate: 24000, latencyHint: 'playback' }); } catch (_) { prismaLiveEngine.playCtx = new AudioCtx({ sampleRate: 24000 }); }
      }
      if (prismaLiveEngine.playCtx && prismaLiveEngine.playCtx.state === 'suspended') {
        prismaLiveEngine.playCtx.resume().catch(() => {});
      }
    } catch (_) {}
  }
  const pid = (lastStateCache && lastStateCache.active_profile) || 'prisma';
  await loadProfileVoiceSettings(pid);
  if (_origOpenVoice) _origOpenVoice();
  const lbl = document.getElementById('voiceStatusLbl');
  const pill = document.getElementById('voiceEnginePill');
  if (lbl) {
    const _readyTxt = (window.PrismaI18n && typeof window.PrismaI18n.t === 'function')
      ? window.PrismaI18n.t('voice.ready')
      : 'พร้อมคุยด้วยเสียง — กดปุ่มไมค์ด้านล่าง หรือพิมพ์แทรกในกล่องแชท';
    lbl.dataset.statusRaw = _readyTxt;
    lbl.textContent = _readyTxt;
  }
  window._lastNativeVoiceFailReason = '';
  if (activeVoiceCfg.has_voice_live_model) activeVoiceCfg.mode = 'native_realtime';
  if (activeVoiceCfg.mode === 'native_realtime') {
    const okLive = await startNativeGeminiLive(pid);
    if (okLive) return;
  }
  if (!window._lastNativeVoiceFailReason) {
    if (pill) pill.textContent = `Universal Real-Time Hybrid (${activeVoiceCfg.lang || 'en-US'}) · Works with any model`;
    _setVoiceStatusText(lbl, `Universal Real-Time Hybrid (${activeVoiceCfg.lang || 'en-US'}) · Speak freely without pressing Send`, `Universal Real-Time Hybrid (${activeVoiceCfg.lang || 'en-US'}) · Speak naturally`);
  }
  if (prismaVoice.micOn) startHandsFreeListening();
};
const _origCloseVoice = typeof closePrismaVoiceMode === 'function' ? closePrismaVoiceMode : null;
closePrismaVoiceMode = function() {
  window._hybridTtsSpeaking = false;
  window._hybridWaitingReply = false;
  stopNativeGeminiLive();
  stopHandsFreeListening();
  if (typeof stopSpeaking === 'function') stopSpeaking();
  else if (window.speechSynthesis) window.speechSynthesis.cancel();
  if (_origCloseVoice) _origCloseVoice();
};
const _origToggleMic = typeof toggleVoiceMicDemo === 'function' ? toggleVoiceMicDemo : null;
toggleVoiceMicDemo = function() {
  // In Mode 1 (Hybrid), tapping mic while AI is speaking acts as instant Barge-in (stop AI + listen immediately)
  if (!prismaLiveEngine.connected && window._hybridTtsSpeaking) {
    window._hybridTtsSpeaking = false;
    window._hybridWaitingReply = false;
    if (typeof stopSpeaking === 'function') stopSpeaking();
    prismaVoice.micOn = true;
    prismaVoice.mode = 'listening';
    const lbl = document.getElementById('voiceStatusLbl');
    _setVoiceStatusText(lbl, 'กำลังฟังเสียงคุณ...', 'Listening...');
    startHandsFreeListening();
    return;
  }
  if (_origToggleMic) _origToggleMic();
  if (prismaLiveEngine.connected) {
    if (!prismaVoice.micOn && prismaLiveEngine.ws && prismaLiveEngine.ws.readyState === 1) {
      try { prismaLiveEngine.ws.send(JSON.stringify({ realtimeInput: { audioStreamEnd: true } })); } catch (_) {}
    }
    return;
  }
  if (prismaVoice.micOn) {
    window._hybridWaitingReply = false;
    startHandsFreeListening();
  } else {
    stopHandsFreeListening();
  }
};
// sendVoiceOverlayChat is unified in voice-quick-controls.js (supports text + images for Live & Hybrid)

// Load voice settings when Settings scope changes or on init
const _origOnCfgScope = typeof onCfgScopeChange === 'function' ? onCfgScopeChange : null;
if (_origOnCfgScope) {
  onCfgScopeChange = function() { _origOnCfgScope(); loadProfileVoiceSettings(); };
}
setTimeout(() => { loadProfileVoiceSettings(); }, 400);


// === PRISMA v57: INSTANT PROFILE PILL + REAL SESSION LIST + 3D MODEL VIEWER + PROFILE FILTER + AUTO-FOLLOW + AI STAGE SYNC ===
function getSettingsTargetProfile() {
  const sc = (document.getElementById('cfgScopeProfile') || {}).value;
  if (sc && sc !== '__core__') return sc;
  return (lastStateCache && lastStateCache.active_profile) || 'prisma';
}

// Instant optimistic profile switch (zero lag!) + clear active pill
const _origActivateProfileV57 = typeof activateProfile === 'function' ? activateProfile : null;
activateProfile = async function(name) {
  if (!name) return;
  if (lastStateCache) lastStateCache.active_profile = name;
  const picker = document.getElementById('activeProfilePicker');
  if (picker) picker.value = name;
  renderTopProfileAndSessionBar();
  if (_origActivateProfileV57) return _origActivateProfileV57(name);
};

// Override renderTopProfileAndSessionBar:
//  - Clear expanded pill for active profile ([Avatar] @name), subtle muted circles for others
//  - Remove 🖼️ from topbar (moved to Settings)
//  - Use real `allSessionsCache` so #topSessionPicker lists ALL sessions!
renderTopProfileAndSessionBar = function() {
  const profs = (typeof profilesCache !== 'undefined' && profilesCache && profilesCache.length)
    ? profilesCache
    : [{ name: (lastStateCache && lastStateCache.active_profile) || 'prisma' }];
  const activeProf = (lastStateCache && lastStateCache.active_profile) || 'prisma';

  const makeCircles = () => profs.slice(0, 7).map(p => {
    const pid = p.name || p.id || 'prisma';
    const act = pid === activeProf;
    const bg = (!act && getProfileAvatarBg(pid)) ? `style="background:${escapeHtml(getProfileAvatarBg(pid))};color:#fff"` : '';
    return `<button type="button" class="top-prof-av ${act ? 'active' : ''}" ${bg} onclick="activateProfile('${escapeHtml(pid)}')" title="สลับเป็น @${escapeHtml(pid)}"><span class="prof-circle-inner">${renderProfileAvatarInner(pid)}</span>${act ? `<span class="prof-name-lbl">@${escapeHtml(pid)}</span>` : ''}</button>`;
  }).join('');

  const topC = document.getElementById('topProfileCircles');
  const _profSig = activeProf + '|' + profs.map(p => (p.name || p.id || '') + ':' + (p.avatar_color || '') + ':' + (p.avatar_emoji || '') + ':' + (p.avatar_image ? '1' : '0')).join(',');
  if (typeof applyProfileChatWallpaper === 'function') applyProfileChatWallpaper(activeProf);
  if (topC && topC.dataset.profSig !== _profSig) {
    const isPopOpen = !!document.getElementById('topProfilePop')?.classList.contains('open');
    topC.dataset.profSig = _profSig;
    const itemsHtml = profs.map(p => {
      const pid = p.name || p.id || 'prisma';
      const act = pid === activeProf;
      const bg = getProfileAvatarBg(pid) ? `style="background:${escapeHtml(getProfileAvatarBg(pid))}"` : '';
      return `<button type="button" class="top-prof-dd-item ${act ? 'active' : ''}" onclick="toggleTopProfilePop(null,false);activateProfile('${escapeHtml(pid)}')">
        <span style="display:inline-flex;align-items:center;gap:8px;min-width:0"><span class="top-prof-dd-av" ${bg}>${renderProfileAvatarInner(pid)}</span><span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">@${escapeHtml(pid)}</span></span>
        ${act ? '<i class="ri-check-line" style="color:var(--accent)"></i>' : ''}
      </button>`;
    }).join('');
    topC.innerHTML = `
      <div class="top-prof-dd-wrap">
        <button type="button" class="top-prof-dd-btn" onclick="toggleTopProfilePop(event)" title="สลับโปรไฟล์ AI">
          <span class="prof-circle-wrap"><span class="prof-circle-inner">${renderProfileAvatarInner(activeProf)}</span><span id="profOnlineDot" class="prof-online-dot" title="ออนไลน์"></span></span>
          <span class="prof-name-lbl">@${escapeHtml(activeProf)}</span>
          <i class="ri-arrow-down-s-line" style="font-size:14px;opacity:0.9;flex-shrink:0"></i>
        </button>
        <div id="topProfilePop" class="top-prof-dd-pop ${isPopOpen ? 'open' : ''}">
          <div style="font-size:11px;color:var(--text-3);padding:4px 8px;font-weight:600">สลับโปรไฟล์ AI</div>
          ${itemsHtml}
          <div style="border-top:1px solid var(--border);margin:3px 0"></div>
          <button type="button" class="top-prof-dd-item" onclick="toggleTopProfilePop(null,false);openChatWallpaperModal()">
            <span style="display:inline-flex;align-items:center;gap:7px"><i class="ri-image-2-line"></i> พื้นหลังแชทโปรไฟล์นี้</span>
          </button>
          <button type="button" class="top-prof-dd-item" onclick="toggleTopProfilePop(null,false);openSettingsModal('profiles')">
            <span style="display:inline-flex;align-items:center;gap:7px"><i class="ri-user-settings-line"></i> จัดการ / สร้างโปรไฟล์</span>
          </button>
        </div>
      </div>`;
  }
  const voiceC = document.getElementById('voiceProfileCircles');
  if (voiceC) voiceC.innerHTML = makeCircles();

  // Populate #topSessionPicker & #voiceSessionPicker from REAL allSessionsCache!
  const sessList = (typeof allSessionsCache !== 'undefined' && Array.isArray(allSessionsCache)) ? allSessionsCache : [];
  const activeSess = (lastStateCache && lastStateCache.session_id) || '';
  const opts = sessList.length
    ? sessList.map(s => `<option value="${escapeHtml(s.id)}" ${s.id === activeSess ? 'selected' : ''}>${escapeHtml((s.title || s.id).slice(0, 26))}</option>`).join('')
    : `<option value="${escapeHtml(activeSess)}">${escapeHtml(activeSess || 'แชทเริ่มต้น')}</option>`;
  ['topSessionPicker', 'voiceSessionPicker'].forEach(id => {
    const sel = document.getElementById(id);
    if (sel && document.activeElement !== sel) sel.innerHTML = opts;
  });

  // Sync Left Stage Profile Filter options
  const spf = document.getElementById('stageProfileFilter');
  if (spf && document.activeElement !== spf) {
    const curVal = spf.value || '';
    spf.innerHTML = '<option value="">ทุกโปรไฟล์</option>' + profs.map(p => {
      const pid = p.name || p.id;
      return `<option value="${escapeHtml(pid)}">@${escapeHtml(pid)}</option>`;
    }).join('');
    spf.value = curVal;
  }
};

// === 4-MODE STAGE BOARD + AUTO-FOLLOW + PROFILE FILTER + AI STAGE SYNC ===
let prismaStageAutoFollow = true;
let prismaStageFilterProfile = '';
let lastSyncedStageVersion = 0;



// === PRISMA v254: PER-PROFILE CHAT WALLPAPER (UPLOAD / PRESETS / AI PROMPT) ===
const _PRISMA_WP_PRESETS = {
  none: { label: 'ค่าเริ่มต้น', bg: '' },
  aurora: { label: 'Prism Aurora', bg: 'radial-gradient(circle at 18% 20%, rgba(99,102,241,0.38), transparent 52%), radial-gradient(circle at 82% 78%, rgba(6,182,212,0.34), transparent 54%), linear-gradient(135deg, #0f172a 0%, #1e1b4b 55%, #0c4a6e 100%)' },
  nebula: { label: 'Midnight Nebula', bg: 'radial-gradient(circle at 75% 22%, rgba(168,85,247,0.42), transparent 50%), radial-gradient(circle at 22% 80%, rgba(236,72,153,0.32), transparent 55%), linear-gradient(155deg, #090d16 0%, #1f1135 60%, #111827 100%)' },
  sakura: { label: 'Sakura Mist', bg: 'radial-gradient(circle at 20% 25%, rgba(244,114,182,0.28), transparent 55%), radial-gradient(circle at 80% 75%, rgba(129,140,248,0.26), transparent 55%), linear-gradient(145deg, #fdf2f8 0%, #eef2ff 55%, #f0f9ff 100%)' },
  ocean: { label: 'Ocean Glass', bg: 'radial-gradient(circle at 30% 20%, rgba(56,189,248,0.34), transparent 52%), radial-gradient(circle at 75% 85%, rgba(20,184,166,0.32), transparent 54%), linear-gradient(145deg, #082f49 0%, #0f172a 55%, #134e4a 100%)' },
  warm: { label: 'Warm Sand', bg: 'radial-gradient(circle at 80% 15%, rgba(251,191,36,0.28), transparent 50%), radial-gradient(circle at 18% 85%, rgba(249,115,22,0.22), transparent 55%), linear-gradient(145deg, #fffbeb 0%, #fef3c7 48%, #f5f3ff 100%)' },
};

function _getActiveWallpaperProfileId() {
  return (typeof lastStateCache !== 'undefined' && lastStateCache && lastStateCache.active_profile) || 'prisma';
}

function getProfileChatWallpaper(profileId) {
  const pid = profileId || _getActiveWallpaperProfileId();
  try {
    const raw = localStorage.getItem('prisma_chat_bg_' + pid);
    return raw ? JSON.parse(raw) : { type: 'none', value: '', opacity: 0.9, blur: 0 };
  } catch (_) {
    return { type: 'none', value: '', opacity: 0.9, blur: 0 };
  }
}

function saveProfileChatWallpaper(cfg, profileId) {
  const pid = profileId || _getActiveWallpaperProfileId();
  try {
    localStorage.setItem('prisma_chat_bg_' + pid, JSON.stringify(cfg));
  } catch (_) {
    toast('Image file is too large — please choose a smaller image', 'err');
  }
  applyProfileChatWallpaper(pid);
}

function applyProfileChatWallpaper(profileId) {
  const pid = profileId || _getActiveWallpaperProfileId();
  const cfg = getProfileChatWallpaper(pid);
  const tab = document.getElementById('tab-chat');
  const pane = document.getElementById('chatDropArea') || (tab ? (tab.querySelector('.prisma-chat-pane') || tab.querySelector('.chat-pane')) : null);
  if (!tab || !pane) return;
  let layer = document.getElementById('prismaChatWallpaperLayer');
  if (!cfg || cfg.type === 'none' || !cfg.value) {
    tab.classList.remove('has-custom-wallpaper');
    if (layer) layer.remove();
    return;
  }
  if (!layer) {
    layer = document.createElement('div');
    layer.id = 'prismaChatWallpaperLayer';
    layer.className = 'chat-wallpaper-layer';
    pane.insertBefore(layer, pane.firstChild);
  } else if (layer.parentElement !== pane) {
    pane.insertBefore(layer, pane.firstChild);
  }
  tab.classList.add('has-custom-wallpaper');
  if (cfg.type === 'image') {
    layer.style.backgroundImage = `url("${cfg.value}")`;
  } else {
    layer.style.backgroundImage = cfg.value;
  }
  layer.style.opacity = String(cfg.opacity != null ? cfg.opacity : 0.9);
  const blurPx = Number(cfg.blur || 0);
  layer.style.filter = blurPx > 0 ? `blur(${blurPx}px)` : 'none';
}

function confirmSaveChatWallpaper() {
  updateChatWallpaperStyle();
  closeChatWallpaperModal();
  toast('Saved profile chat wallpaper', 'ok');
}

function openChatWallpaperModal() {
  const modal = document.getElementById('chatWallpaperModal');
  if (!modal) return;
  const pid = _getActiveWallpaperProfileId();
  const lbl = document.getElementById('wpProfileNameLbl');
  if (lbl) lbl.textContent = '@' + pid;
  const cfg = getProfileChatWallpaper(pid);
  const op = document.getElementById('wpOpacityRange');
  const bl = document.getElementById('wpBlurRange');
  if (op) op.value = String(Math.round((cfg.opacity != null ? cfg.opacity : 0.9) * 100));
  if (bl) bl.value = String(Number(cfg.blur || 0));
  modal.classList.add('open');
}

function closeChatWallpaperModal() {
  const modal = document.getElementById('chatWallpaperModal');
  if (modal) modal.classList.remove('open');
}

function selectChatWallpaperPreset(key) {
  const p = _PRISMA_WP_PRESETS[key] || _PRISMA_WP_PRESETS.none;
  const cur = getProfileChatWallpaper();
  saveProfileChatWallpaper({
    type: key === 'none' ? 'none' : 'gradient',
    value: p.bg,
    opacity: cur.opacity != null ? cur.opacity : 0.92,
    blur: Number(cur.blur || 0),
  });
  toast(key === 'none' ? 'Restored default wallpaper' : `Wallpaper changed to ${p.label}`, 'ok');
}

function updateChatWallpaperStyle() {
  const cur = getProfileChatWallpaper();
  const op = document.getElementById('wpOpacityRange');
  const bl = document.getElementById('wpBlurRange');
  cur.opacity = op ? Math.max(0.15, Math.min(1, Number(op.value) / 100)) : 0.9;
  cur.blur = bl ? Math.max(0, Math.min(20, Number(bl.value))) : 0;
  saveProfileChatWallpaper(cur);
}

function handleChatWallpaperUpload(files) {
  if (!files || !files.length) return;
  const file = files[0];
  const reader = new FileReader();
  reader.onload = () => {
    const img = new Image();
    img.onload = () => {
      const maxDim = 1280;
      let w = img.width, h = img.height;
      if (w > maxDim || h > maxDim) {
        const s = maxDim / Math.max(w, h);
        w = Math.round(w * s); h = Math.round(h * s);
      }
      const cv = document.createElement('canvas');
      cv.width = w; cv.height = h;
      cv.getContext('2d').drawImage(img, 0, 0, w, h);
      const dataUrl = cv.toDataURL('image/jpeg', 0.82);
      const cur = getProfileChatWallpaper();
      saveProfileChatWallpaper({ type: 'image', value: dataUrl, opacity: cur.opacity != null ? cur.opacity : 0.9, blur: Number(cur.blur || 0) });
      toast('Updated profile wallpaper', 'ok');
    };
    img.src = String(reader.result || '');
  };
  reader.readAsDataURL(file);
}

function generateAiChatWallpaper() {
  const inp = document.getElementById('wpAiPromptInput');
  const prompt = (inp && inp.value.trim()) || 'abstract prism aurora';
  // Deterministic procedural mesh SVG art seeded by prompt so it works offline & instantaneously
  let hash = 0;
  for (let i = 0; i < prompt.length; i++) hash = ((hash << 5) - hash + prompt.charCodeAt(i)) | 0;
  const h1 = Math.abs(hash) % 360;
  const h2 = (h1 + 52) % 360;
  const h3 = (h1 + 148) % 360;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 1200"><defs><radialGradient id="g1" cx="20%" cy="22%" r="65%"><stop offset="0%" stop-color="hsl(${h1},82%,64%)" stop-opacity="0.72"/><stop offset="100%" stop-color="hsl(${h1},70%,20%)" stop-opacity="0"/></radialGradient><radialGradient id="g2" cx="82%" cy="76%" r="68%"><stop offset="0%" stop-color="hsl(${h2},85%,60%)" stop-opacity="0.68"/><stop offset="100%" stop-color="hsl(${h2},70%,18%)" stop-opacity="0"/></radialGradient><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="hsl(${h3},42%,14%)"/><stop offset="100%" stop-color="hsl(${h1},38%,10%)"/></linearGradient></defs><rect width="800" height="1200" fill="url(#bg)"/><rect width="800" height="1200" fill="url(#g1)"/><rect width="800" height="1200" fill="url(#g2)"/></svg>`;
  const dataUrl = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
  const cur = getProfileChatWallpaper();
  saveProfileChatWallpaper({ type: 'image', value: dataUrl, opacity: cur.opacity != null ? cur.opacity : 0.92, blur: Number(cur.blur || 0) });
  toast('Generated profile wallpaper', 'ok');
}
