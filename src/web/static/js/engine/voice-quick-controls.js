/* Modular part 3 extracted from engine/voice-live-engine.js */
function toggleVoiceQuickSettings(force) {
  const pop = document.getElementById('voiceQuickSettings');
  if (!pop) return;
  const show = typeof force === 'boolean' ? force : !pop.classList.contains('open');
  if (show) {
    const vn = document.getElementById('vqsVoiceName');
    const vm = document.getElementById('vqsVoiceMode');
    const vl = document.getElementById('vqsVoiceLang');
    const vs = document.getElementById('vqsSpeakerBoost');
    const va = document.getElementById('vqsAutoPresent');
    if (vn && activeVoiceCfg.voice_name) vn.value = activeVoiceCfg.voice_name;
    if (vm && activeVoiceCfg.mode) vm.value = activeVoiceCfg.mode;
    if (vl && activeVoiceCfg.lang) vl.value = activeVoiceCfg.lang;
    if (vs) vs.checked = prismaLiveEngine.speakerBoost !== false;
    if (va) va.checked = localStorage.getItem('prisma_voice_auto_present') !== '0';
    const vhb = document.getElementById('vqsHeadphoneBarge');
    if (vhb) vhb.checked = localStorage.getItem('prisma_voice_headphone_barge') === '1';
    const vsa = document.getElementById('vqsShadowAsr');
    if (vsa) vsa.value = localStorage.getItem('prisma_voice_shadow_asr') || 'always';
    const vsmp = document.getElementById('vqsShadowModelPreset');
    const vsmc = document.getElementById('vqsShadowModelCustom');
    const vsmRow = document.getElementById('vqsShadowModelCustomRow');
    const savedMp = localStorage.getItem('prisma_voice_shadow_model') || 'gemini-3.5-flash-lite';
    if (vsmp) vsmp.value = savedMp;
    if (vsmc) vsmc.value = localStorage.getItem('prisma_voice_shadow_model_custom') || '';
    if (vsmRow) vsmRow.style.display = 'none';
    const vsep = document.getElementById('vqsShadowEndpointMode');
    const vsec = document.getElementById('vqsShadowEndpointCustom');
    const vseRow = document.getElementById('vqsShadowEndpointCustomRow');
    const savedEp = localStorage.getItem('prisma_voice_shadow_endpoint') || 'google_direct';
    if (vsep) vsep.value = savedEp;
    if (vsec) vsec.value = localStorage.getItem('prisma_voice_shadow_endpoint_custom') || '';
    if (vseRow) vseRow.style.display = 'none';
    const vrm = document.getElementById('vqsRawMic');
    if (vrm) vrm.checked = localStorage.getItem('prisma_voice_raw_mic') === '1';
    const vcc = document.getElementById('vqsCtxCompress');
    if (vcc) vcc.checked = localStorage.getItem('prisma_voice_ctx_compress') !== '0';
    const vvs = document.getElementById('vqsVizStyle');
    if (vvs && typeof getPrismaVoiceVizStyle === 'function') vvs.value = getPrismaVoiceVizStyle();
    if (typeof syncPrismaAecUi === 'function') syncPrismaAecUi();
  }
  pop.classList.toggle('open', show);
}
function toggleWebRtcAec3Mode(enabled) {
  localStorage.setItem('prisma_voice_webrtc_aec3', enabled ? '1' : '0');
  toast(enabled
    ? 'เปิดโหมด Chrome C++ AEC3 แล้ว: กำลังเชื่อมเสียงใหม่เพื่อหักล้างเสียงสะท้อนระดับฮาร์ดแวร์...'
    : 'ปิดโหมด WebRTC AEC3 แล้ว (สลับกลับเป็นลำโพงหลักโหมดปกติ)', 'info');
  if (typeof prismaVoice !== 'undefined' && prismaVoice.open && typeof startNativeGeminiLive === 'function' && activeVoiceCfg && activeVoiceCfg.mode === 'native_realtime') {
    const pid = (lastStateCache && lastStateCache.active_profile) || 'prisma';
    startNativeGeminiLive(pid);
  }
}
function syncPrismaAecUi() {
  const rtcEl = document.getElementById('vqsWebRtcAec3');
  if (rtcEl) rtcEl.checked = localStorage.getItem('prisma_voice_webrtc_aec3') !== '0';
  if (typeof getPrismaAecConfig !== 'function') return;
  const c = getPrismaAecConfig();
  const en = document.getElementById('vqsAecEnabled');
  const at = document.getElementById('vqsAecAutoTrack');
  const ad = document.getElementById('vqsAecAiDelay');
  const adv = document.getElementById('vqsAecAiDelayVal');
  const md = document.getElementById('vqsAecMicDelay');
  const mdv = document.getElementById('vqsAecMicDelayVal');
  const st = document.getElementById('vqsAecStrength');
  const stv = document.getElementById('vqsAecStrengthVal');
  const lbl = document.getElementById('vqsAecStatus');
  if (en) en.checked = c.enabled !== false;
  if (at) at.checked = c.autoTrack !== false;
  if (ad) ad.value = String(c.aiDelayMs);
  if (adv) adv.textContent = c.aiDelayMs + ' ms';
  if (md) md.value = String(c.micDelayMs);
  if (mdv) mdv.textContent = c.micDelayMs + ' ms';
  const pct = Math.round((c.strength || 0) * 100);
  if (st) st.value = String(pct);
  if (stv) stv.textContent = pct + '%';
  if (lbl) {
    const liveHits = (typeof prismaAecState !== 'undefined' && prismaAecState.liveTrackHits) ? prismaAecState.liveTrackHits : 0;
    const sigMs = (typeof prismaAecState !== 'undefined' && prismaAecState.sigmaMs) ? prismaAecState.sigmaMs : 0;
    const suppDb = (typeof prismaAecState !== 'undefined' && prismaAecState.lastSuppressionDb) ? Math.round(prismaAecState.lastSuppressionDb) : 0;
    lbl.textContent = !c.enabled
      ? 'ปิดการพูดแทรกบนลำโพง (กันสะท้อน 100%)'
      : (c.autoTrack !== false && liveHits > 0
          ? `Auto สดจากเสียง AI · ลำโพง ${c.aiDelayMs}ms / ไมค์ ${c.micDelayMs}ms (±${sigMs}ms · ลดเสียง ${suppDb}dB)`
          : (c.calibratedAt
              ? `จูนแล้ว · ลำโพง ${c.aiDelayMs}ms / ไมค์ ${c.micDelayMs}ms (แม่นยำ ${c.confidence}%)`
              : `ลำโพง ${c.aiDelayMs}ms / ไมค์ ${c.micDelayMs}ms · ${c.autoTrack !== false ? 'รอจับจังหวะจากเสียง AI อัตโนมัติ' : 'กดปรับจูนอัตโนมัติได้'}`));
  }
}
function onPrismaAecSliderChange() {
  if (typeof savePrismaAecConfig !== 'function') return;
  const en = document.getElementById('vqsAecEnabled');
  const at = document.getElementById('vqsAecAutoTrack');
  const ad = document.getElementById('vqsAecAiDelay');
  const md = document.getElementById('vqsAecMicDelay');
  const st = document.getElementById('vqsAecStrength');
  savePrismaAecConfig({
    enabled: en ? !!en.checked : true,
    autoTrack: at ? !!at.checked : true,
    aiDelayMs: ad ? Number(ad.value) : 95,
    micDelayMs: md ? Number(md.value) : 0,
    strength: st ? (Number(st.value) / 100) : 0.85,
  });
  if (typeof resetPrismaAecState === 'function') resetPrismaAecState();
  syncPrismaAecUi();
}
async function applyQuickVoiceSettings() {
  const pid = (lastStateCache && lastStateCache.active_profile) || 'prisma';
  const payload = {
    voice_name: (document.getElementById('vqsVoiceName') || {}).value || 'Aoede',
    mode: (document.getElementById('vqsVoiceMode') || {}).value || 'native_realtime',
    lang: (document.getElementById('vqsVoiceLang') || {}).value || 'en-US',
    provider: activeVoiceCfg.provider || 'gemini_live',
    model: activeVoiceCfg.model || 'gemini-3.8-live',
    auto_speak: activeVoiceCfg.auto_speak !== false,
    barge_in: activeVoiceCfg.barge_in !== false,
  };
  try {
    const r = await api('/api/profiles/' + encodeURIComponent(pid) + '/voice', { method: 'PUT', body: JSON.stringify(payload) });
    if (r && r.voice) activeVoiceCfg = r.voice; if (typeof window.invalidatePrismaNotiVoiceCache === 'function') window.invalidatePrismaNotiVoiceCache();
    toast('Voice settings updated', 'ok');
    if (prismaVoice.open && typeof startNativeGeminiLive === 'function') {
      startNativeGeminiLive(pid);
    }
  } catch (e) { toast(e.message || 'Failed to save voice settings', 'err'); }
}
function stepVoiceVisualCard(delta) {
  const cards = prismaLiveEngine.visualCards || [];
  if (!cards.length) return;
  prismaLiveEngine.visualIdx = (prismaLiveEngine.visualIdx + delta + cards.length) % cards.length;
  _paintVoiceVisualGalleryCard();
}
function jumpVoiceVisualCard(idx) {
  prismaLiveEngine.visualIdx = idx;
  _paintVoiceVisualGalleryCard();
}
function removeCurrentVoiceVisualCard() {
  const cards = prismaLiveEngine.visualCards || [];
  if (!cards.length) return;
  cards.splice(prismaLiveEngine.visualIdx, 1);
  _paintVoiceVisualGalleryCard();
}
function renderVoiceVisualApp(args) {
  const mode = String((args && args.mode) || 'html').toLowerCase();
  if (mode === 'close') { closeVoiceVisualApp(); return; }
  if (!Array.isArray(prismaLiveEngine.visualCards)) prismaLiveEngine.visualCards = [];
  const title = String((args && args.title) || 'App View');
  const content = String((args && args.content) || '');
  const size = String((args && args.size) || (['3d', 'chart', 'flowchart'].includes(mode) ? 'wide' : 'normal')).toLowerCase();
  const last = prismaLiveEngine.visualCards[prismaLiveEngine.visualCards.length - 1];
  if (last && last.title === title && (Date.now() - (last.ts || 0)) < 4000) {
    last.mode = mode;
    last.size = size;
    last.content = content;
    last.ts = Date.now();
  } else {
    prismaLiveEngine.visualCards.push({ id: 'vc_' + Date.now(), title, mode, size, content, ts: Date.now() });
    if (prismaLiveEngine.visualCards.length > 15) prismaLiveEngine.visualCards.shift();
  }
  prismaLiveEngine.visualIdx = prismaLiveEngine.visualCards.length - 1;
  _paintVoiceVisualGalleryCard();
  const activeSid = prismaLiveEngine.activeSessionId || (lastStateCache && lastStateCache.session_id) || '';
  const activeProf = prismaLiveEngine.activeProfileId || (lastStateCache && lastStateCache.active_profile) || 'prisma';
  if (!prismaLiveEngine.incognito && activeSid && content) {
    api('/api/sessions/' + encodeURIComponent(activeSid) + '/artifacts', {
      method: 'POST',
      body: JSON.stringify({ title, content, kind: mode, sender: activeProf }),
    }).then(res => {
      if (res && Array.isArray(res.session_artifacts) && lastStateCache) {
        lastStateCache.session_artifacts = res.session_artifacts;
        if (typeof renderLeftPresentBoard === 'function') renderLeftPresentBoard();
      }
    }).catch(() => {});
  }
}
(function bindVoiceVisualGallerySwipe() {
  const panel = document.getElementById('voiceVisualPanel');
  if (!panel) return;
  let sx = 0, sy = 0;
  panel.addEventListener('touchstart', e => {
    if (!e.touches || e.touches.length !== 1) return;
    sx = e.touches[0].clientX; sy = e.touches[0].clientY;
  }, { passive: true });
  panel.addEventListener('touchend', e => {
    if (!e.changedTouches || !e.changedTouches.length) return;
    const dx = e.changedTouches[0].clientX - sx;
    const dy = e.changedTouches[0].clientY - sy;
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.3) {
      stepVoiceVisualCard(dx < 0 ? 1 : -1);
    }
  }, { passive: true });
})();
function closeVoiceVisualApp() {
  setVoiceStageView('voice');
}
function toggleVoiceMinimize() {
  const m = document.getElementById('prismaVoiceModal');
  const b = document.getElementById('voiceMinBtn');
  if (!m) return;
  const mini = m.classList.toggle('minimized-pill');
  if (b) {
    const _tMin = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? window.PrismaI18n.translateText(s) : s;
    b.innerHTML = mini
      ? '<i class="ri-expand-up-down-line"></i><span class="voice-min-lbl">' + _tMin('ขยาย') + '</span>'
      : '<i class="ri-subtract-line"></i><span class="voice-min-lbl">' + _tMin('ย่อ') + '</span>';
  }
}
function closePrismaVoiceMode() {
  const m = document.getElementById('prismaVoiceModal');
  if (m) m.classList.remove('open');
  prismaVoice.open = false;
}
function interruptVoiceBot() {
  if (typeof _stopLivePlaybackQueue === 'function') _stopLivePlaybackQueue();
  if (typeof stopSpeaking === 'function') stopSpeaking();
  if (typeof prismaLiveEngine !== 'undefined') {
    prismaLiveEngine.isSpeaking = false;
    prismaLiveEngine.echoGuardUntil = 0;
    prismaLiveEngine.dropAudioUntilNextTurn = true;
    prismaLiveEngine.liveAssistantBubble = null;
  }
  if (!prismaVoice.micOn && typeof toggleVoiceMicDemo === 'function') toggleVoiceMicDemo();
  if (typeof prismaLiveEngine !== 'undefined' && prismaLiveEngine.connected && prismaLiveEngine.ws && prismaLiveEngine.ws.readyState === 1) {
    try { prismaLiveEngine.ws.send(JSON.stringify({ realtimeInput: { audioStreamEnd: true } })); } catch (_) {}
  }
  prismaVoice.mode = 'listening';
  const lbl = document.getElementById('voiceStatusLbl');
  _setVoiceStatusText(lbl, 'หยุดบอทแล้ว · กำลังฟังคุณพูดแทรก...', 'Interrupted · Listening...');
}

document.addEventListener('keydown', (e) => {
  if (e.code === 'Space' && typeof prismaVoice !== 'undefined' && prismaVoice.open) {
    const tag = (e.target && e.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea' || tag === 'select' || (e.target && e.target.isContentEditable)) return;
    if (typeof prismaLiveEngine !== 'undefined' && (prismaLiveEngine.isSpeaking || prismaLiveEngine.activeSources.length > 0)) {
      e.preventDefault();
      interruptVoiceBot();
    }
  }
});

function toggleVoiceChatOverlay() {
  const ov = document.getElementById('voiceChatOverlay');
  if (ov) ov.classList.toggle('minimized');
}
function toggleVoiceMicDemo() {
  prismaVoice.micOn = !prismaVoice.micOn;
  const btn = document.getElementById('voiceMicBtn');
  const lbl = document.getElementById('voiceStatusLbl');
  if (btn) {
    btn.classList.toggle('mic-on', prismaVoice.micOn);
    btn.innerHTML = prismaVoice.micOn ? '<i class="ri-mic-line"></i>' : '<i class="ri-mic-off-line"></i>';
  }
  if (typeof prismaLiveEngine !== 'undefined' && prismaLiveEngine.stream) {
    try { prismaLiveEngine.stream.getAudioTracks().forEach(t => { t.enabled = !!prismaVoice.micOn; }); } catch (_) {}
  }
  prismaVoice.mode = prismaVoice.micOn ? 'listening' : 'idle';
  _setVoiceStatusText(
    lbl,
    prismaVoice.micOn ? 'กำลังฟังเสียงคุณ...' : 'ปิดไมค์ชั่วคราว (ยังฟังบอทพูดได้ตามปกติ)',
    prismaVoice.micOn ? 'Listening...' : 'Mic muted (bot audio still active)'
  );
}
function renderVoiceOverlayMessages(force) {
  const box = document.getElementById('voiceChatMsgs');
  if (!box) return;
  // Never wipe DOM while live voice transcript bubbles are actively streaming unless forced
  if (!force && typeof prismaLiveEngine !== 'undefined' && (prismaLiveEngine.liveUserBubble || prismaLiveEngine.liveAssistantBubble)) {
    return;
  }
  const sid = (lastStateCache && lastStateCache.session_id) || '';
  const hist = (lastStateCache && (lastStateCache.messages || lastStateCache.history)) || [];
  const valid = hist.filter(m => m && (m.role === 'user' || m.role === 'assistant') && typeof m.content === 'string' && m.content.trim());
  const recent = valid.slice(-16);
  const sig = sid + '|' + recent.length + '|' + recent.map(m => (m.role || '') + ':' + (m.channel || '') + ':' + m.content.trim().slice(0, 600)).join('\u001f');
  if (!force && box.dataset.renderSig === sig) return;
  box.dataset.renderSig = sig;

  const wasNearBottom = (box.scrollHeight - box.scrollTop - box.clientHeight) < 60;
  if (!recent.length) {
    box.innerHTML = '<div style="color:var(--text-3);text-align:center;padding:18px 8px">ยังไม่มีข้อความในห้องนี้ — พูดคุยหรือพิมพ์ด้านล่างได้เลยครับ (ประวัติจะถูกบันทึกรวมในห้องเดียวกัน)</div>';
    return;
  }
  box.innerHTML = recent.map(m => {
    const isU = m.role === 'user';
    const text = m.content.trim();
    const vBadge = m.channel === 'voice' ? '🎙️ ' : '';
    return `<div class="dock-msg ${isU ? 'user' : 'assistant'}">${vBadge}${escapeHtml(text.slice(0, 600))}</div>`;
  }).join('');
  if (typeof prismaLiveEngine !== 'undefined') {
    prismaLiveEngine.liveUserBubble = null;
    prismaLiveEngine.liveAssistantBubble = null;
  }
  if (force || wasNearBottom) box.scrollTop = box.scrollHeight;
}
window.voicePendingImages = window.voicePendingImages || [];

function _isVoiceUiEn() {
  try { return (localStorage.getItem('prisma_lang') || 'en').startsWith('en'); } catch (_) { return true; }
}

function _readVoiceImageFile(file) {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => {
      const rawUrl = String(reader.result || '');
      const img = new Image();
      img.onload = () => {
        try {
          const maxDim = 1280;
          let w = img.naturalWidth || img.width || 0;
          let h = img.naturalHeight || img.height || 0;
          if (!w || !h) {
            const b64 = rawUrl.includes(',') ? rawUrl.split(',')[1] : '';
            resolve({ name: file.name || 'image.jpg', mime_type: file.type || 'image/jpeg', content_base64: rawUrl, live_b64: b64 });
            return;
          }
          if (w > maxDim || h > maxDim) {
            const scale = maxDim / Math.max(w, h);
            w = Math.round(w * scale);
            h = Math.round(h * scale);
          }
          const cv = document.createElement('canvas');
          cv.width = w; cv.height = h;
          const ctx = cv.getContext('2d');
          ctx.drawImage(img, 0, 0, w, h);
          const jpegUrl = cv.toDataURL('image/jpeg', 0.86);
          const b64 = jpegUrl.includes(',') ? jpegUrl.split(',')[1] : '';
          resolve({ name: file.name || 'image.jpg', mime_type: 'image/jpeg', content_base64: jpegUrl, live_b64: b64 });
        } catch (_) {
          const b64 = rawUrl.includes(',') ? rawUrl.split(',')[1] : '';
          resolve({ name: file.name || 'image.jpg', mime_type: file.type || 'image/jpeg', content_base64: rawUrl, live_b64: b64 });
        }
      };
      img.onerror = () => {
        const b64 = rawUrl.includes(',') ? rawUrl.split(',')[1] : '';
        resolve({ name: file.name || 'image.jpg', mime_type: file.type || 'image/jpeg', content_base64: rawUrl, live_b64: b64 });
      };
      img.src = rawUrl;
    };
    reader.readAsDataURL(file);
  });
}

function _sendImageFrameToLiveWs(item) {
  if (!item || !item.live_b64) return false;
  if (typeof prismaLiveEngine === 'undefined' || !prismaLiveEngine.connected || !prismaLiveEngine.ws || prismaLiveEngine.ws.readyState !== 1) return false;
  try {
    const model = String(prismaLiveEngine.activeModel || '');
    const useLegacy = model.includes('2.5') || model.includes('2.0');
    const payload = useLegacy
      ? { realtimeInput: { mediaChunks: [{ mimeType: item.mime_type || 'image/jpeg', data: item.live_b64 }] } }
      : { realtimeInput: { video: { mimeType: item.mime_type || 'image/jpeg', data: item.live_b64 } } };
    prismaLiveEngine.ws.send(JSON.stringify(payload));
    item._sentToLive = true;
    return true;
  } catch (_) { return false; }
}

async function handleVoiceImageFiles(fileList) {
  if (!fileList || !fileList.length) return;
  const imgs = Array.from(fileList).filter(f => (f.type || '').startsWith('image/'));
  if (!imgs.length) return;
  for (const f of imgs) {
    const item = await _readVoiceImageFile(f);
    item._sentToLive = false;
    _sendImageFrameToLiveWs(item);
    window.voicePendingImages.push(item);
  }
  renderVoiceAttachments();
  const inp = document.getElementById('voiceChatInput');
  if (inp) inp.focus();
}

function renderVoiceAttachments() {
  const bar = document.getElementById('voiceAttBar');
  if (!bar) return;
  const list = window.voicePendingImages || [];
  if (!list.length) {
    bar.innerHTML = '';
    bar.style.display = 'none';
    return;
  }
  bar.style.display = 'flex';
  bar.innerHTML = '';
  const isEn = _isVoiceUiEn();
  list.forEach((a, idx) => {
    const pill = document.createElement('div');
    pill.className = 'voice-att-pill';
    const img = document.createElement('img');
    img.src = a.content_base64;
    img.alt = a.name || 'image';
    img.onclick = () => {
      if (typeof openImageGallery === 'function') {
        const imgs = list.map(x => ({ name: x.name, url: x.content_base64, mime: x.mime_type, ref: x }));
        openImageGallery(imgs, idx, false);
      }
    };
    const sp = document.createElement('span');
    sp.textContent = a.name || 'image.jpg';
    const del = document.createElement('button');
    del.type = 'button';
    del.innerHTML = '<i class="ri-close-line"></i>';
    del.title = isEn ? 'Remove image' : 'ลบภาพนี้';
    del.onclick = () => {
      window.voicePendingImages.splice(idx, 1);
      renderVoiceAttachments();
    };
    pill.appendChild(img);
    pill.appendChild(sp);
    pill.appendChild(del);
    bar.appendChild(pill);
  });
  const hint = document.createElement('span');
  hint.className = 'voice-att-hint';
  const liveOn = typeof prismaLiveEngine !== 'undefined' && prismaLiveEngine.connected;
  if (isEn) {
    hint.textContent = liveOn ? 'Image attached · Speak into mic or type & send' : 'Image attached · Speak or tap Send';
  } else {
    hint.textContent = liveOn ? 'แนบภาพแล้ว · พูดถามผ่านไมค์หรือพิมพ์ส่งได้เลย' : 'แนบภาพแล้ว · พูดถามหรือกดส่งได้เลย';
  }
  bar.appendChild(hint);
}

function _attachImagesToVoiceBubble(el, atts) {
  if (!el || !Array.isArray(atts) || !atts.length) return;
  const wrap = document.createElement('div');
  wrap.className = 'voice-msg-imgs';
  atts.forEach((a, idx) => {
    const im = document.createElement('img');
    im.src = a.content_base64;
    im.alt = a.name || 'image';
    im.onclick = () => {
      if (typeof openImageGallery === 'function') {
        const imgs = atts.map(x => ({ name: x.name, url: x.content_base64, mime: x.mime_type }));
        openImageGallery(imgs, idx, false);
      }
    };
    wrap.appendChild(im);
  });
  el.prepend(wrap);
}

document.addEventListener('paste', (e) => {
  const inp = document.getElementById('voiceChatInput');
  if (!inp || document.activeElement !== inp) return;
  const items = (e.clipboardData && e.clipboardData.items) || [];
  const files = [];
  for (const it of items) {
    if (it.kind === 'file' && (it.type || '').startsWith('image/')) {
      const f = it.getAsFile();
      if (f) files.push(f);
    }
  }
  if (files.length) {
    e.preventDefault();
    handleVoiceImageFiles(files);
  }
});

async function sendVoiceOverlayChat() {
  const inp = document.getElementById('voiceChatInput');
  if (!inp) return;
  const atts = [...(window.voicePendingImages || [])];
  let text = inp.value.trim();
  if (!text && !atts.length) return;
  if (!text && atts.length) {
    text = _isVoiceUiEn() ? 'Please look at this image and explain what is in it.' : 'ช่วยดูภาพนี้และอธิบายให้ฟังหน่อย';
  }
  inp.value = '';
  window.voicePendingImages = [];
  renderVoiceAttachments();
  const lbl = document.getElementById('voiceStatusLbl');
  prismaVoice.mode = 'thinking';
  _setVoiceStatusText(lbl, 'Prisma กำลังคิดและประมวลผลคำตอบ...', 'Prisma is thinking...');
  // v248: If Gemini Live (Mode 2) is connected, send ONLY to Live WS — never double-process via normal text-chat LLM!
  if (prismaLiveEngine.connected && prismaLiveEngine.ws && prismaLiveEngine.ws.readyState === 1) {
    try {
      for (const a of atts) {
        if (!a._sentToLive) _sendImageFrameToLiveWs(a);
      }
      if (typeof _appendLiveTranscript === 'function') {
        _appendLiveTranscript('user', text, true);
        if (atts.length && prismaLiveEngine.liveUserBubble) {
          _attachImagesToVoiceBubble(prismaLiveEngine.liveUserBubble, atts);
        }
      }
      prismaLiveEngine.ws.send(JSON.stringify({ realtimeInput: { text } }));
    } catch (_) {}
    return;
  }
  if (atts.length && typeof pendingAttachments !== 'undefined' && Array.isArray(pendingAttachments)) {
    atts.forEach(a => pendingAttachments.push({ name: a.name, mime_type: a.mime_type, content_base64: a.content_base64 }));
    if (typeof renderAttachments === 'function') renderAttachments();
  }
  const mainInp = document.getElementById('chatInput');
  if (mainInp) mainInp.value = text;
  if (typeof handlePrimarySend === 'function') await handlePrimarySend();
  if (!prismaLiveEngine.connected) {
    window._hybridWaitingReply = true;
    setTimeout(() => { renderVoiceOverlayMessages(true); }, 250);
  } else {
    setTimeout(() => {
      renderVoiceOverlayMessages();
      prismaVoice.mode = prismaVoice.micOn ? 'listening' : 'idle';
      if (lbl) lbl.textContent = prismaVoice.micOn ? 'กำลังฟังเสียงคุณ...' : 'พร้อมคุย';
    }, 500);
  }
}
const PRISMA_VOICE_VIZ_STYLES = [
  { id: 'liquid_orb', label: 'Liquid Prism Sphere 3D (ลูกแก้วรุ้ง 7 สี 3 มิติ)' },
  { id: 'prism_beam', label: 'Optical 3D Prism (ปริซึมแก้ว 3 มิติ + รุ้ง 7 เส้น)' },
  { id: 'crystal_core', label: '3D Iridescent Crystal (ผลึก 3 มิติแสงเงาจริง + 7 วงโคจร)' },
  { id: 'hybrid_prism_wave', label: '3D Rainbow Silk Wave (คลื่นไหมรุ้ง 7 เส้น 3 มิติ)' },
  { id: 'cosmic_halo', label: '3D Torus Prism Halo (วงแหวนรุ้ง 7 สี 3 มิติ 360°)' },
  { id: 'classic_wave', label: 'Classic 7-Color Wave (คลื่นรุ้ง 7 เส้นนุ่มละมุน)' },
];

// Soft Optical 7-Color Prism Rainbow Spectrum (refined for both Dark & Light modes)
const PRISMA_SPECTRUM_7_DARK = [
  { hex: '#fb7185', rgb: '251,113,133' }, // 1. Soft Red / Rose
  { hex: '#fb923c', rgb: '251,146,60'  }, // 2. Warm Orange
  { hex: '#fde047', rgb: '253,224,71'  }, // 3. Soft Gold / Yellow
  { hex: '#34d399', rgb: '52,211,153'  }, // 4. Mint Emerald / Green
  { hex: '#38bdf8', rgb: '56,189,248'  }, // 5. Sky Cyan / Blue
  { hex: '#818cf8', rgb: '129,140,248' }, // 6. Prism Indigo
  { hex: '#c084fc', rgb: '192,132,252' }, // 7. Soft Violet
];
const PRISMA_SPECTRUM_7_LIGHT = [
  { hex: '#e11d48', rgb: '225,29,72'   }, // 1. Rose Red
  { hex: '#ea580c', rgb: '234,88,12'   }, // 2. Amber Orange
  { hex: '#ca8a04', rgb: '202,138,4'   }, // 3. Honey Gold
  { hex: '#059669', rgb: '5,150,105'   }, // 4. Jade Green
  { hex: '#0284c7', rgb: '2,132,199'   }, // 5. Azure Blue
  { hex: '#4f46e5', rgb: '79,70,229'   }, // 6. Deep Indigo
  { hex: '#9333ea', rgb: '147,51,234'  }, // 7. Royal Violet
];

let _voiceVizPreviewMode = 'speaking';
let _voiceVizPreviewT = 0;

// [v200] Voice canvas visualizers moved to /static/js/components/voice-visualizer.js


function onShadowAsrModelChange(val) {
  localStorage.setItem('prisma_voice_shadow_model', val);
  const row = document.getElementById('vqsShadowModelCustomRow');
  if (row) row.style.display = 'none';
  if (typeof toast === 'function') toast('Updated ASR model: ' + val, 'ok');
}
function onShadowAsrEndpointChange(val) {
  localStorage.setItem('prisma_voice_shadow_endpoint', val);
  const row = document.getElementById('vqsShadowEndpointCustomRow');
  if (row) row.style.display = 'none';
  if (typeof toast === 'function') toast('Updated ASR endpoint: ' + val, 'ok');
}
