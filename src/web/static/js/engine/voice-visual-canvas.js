/* Modular part 2 extracted from engine/voice-live-engine.js */
function _build3DPresentHtml(content, isLight) {
  const raw = _stripCodeFence(content || '');
  if (/<canvas/i.test(raw) || /\bTHREE\b/.test(raw)) {
    return raw;
  }
  let spec = {
    title: 'Prisma 3D CAD Studio',
    duration: 4,
    objects: [{ id: 'part_1', label: 'ชิ้นงานหลัก', type: 'rounded_box', color: '#4f46e5', material: 'metal', pos: [0, 0.7, 0], size: [1.5, 1.2, 1.5], motion: { spinY: 0.8 } }]
  };
  try {
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === 'object') spec = parsed;
  } catch (_) {}
  const specJson = JSON.stringify(spec).replace(/</g, '\\u003c');
  const _studioKeys = [
    'Fabric (ผ้า/กำมะหยี่)','Glass (โปร่งใส)','Leather (หนัง)','Matte (ด้าน)','Metal (โลหะเงา)',
    'Neon (เรืองแสง)','Wood (ลายไม้)','Three.js กำลังออฟไลน์ — แสดงข้อมูลชิ้นส่วน','ชิ้นงานหลัก',
    'ชิ้นส่วน','ตำแหน่ง (X / Y / Z)','ผิวหยาบ','พื้นผิว','มุม: Front','มุม: Iso','มุม: Right','มุม: Top',
    'ลาก: หมุน · ลูกกลิ้ง/2นิ้ว: ซูม · แตะชิ้นงาน: เลือกปรับแต่ง','สี','หมุนองศา (RX / RY / RZ)',
    'หยุด','เปิด/ปิดแผงปรับแต่งชิ้นส่วน','เลือกชิ้นส่วนเพื่อปรับแต่ง','เลือกมุมกล้อง','เล่น',
    'แสดง/ซ่อนเส้นตาราง','โลหะ','โหมดการแสดงผล','✓ บันทึกแล้ว'
  ];
  const _studioLabels = {};
  const _trFn = (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? (k) => window.PrismaI18n.translateText(k) : (k) => k;
  _studioKeys.forEach(k => { _studioLabels[k] = _trFn(k); });
  const labelsJson = JSON.stringify(_studioLabels).replace(/</g, '\\u003c');
  const studioUrl = (window.location && window.location.origin ? window.location.origin : '') + '/static/js/prisma-3d-studio.js?v=286';
  return `<div id="prisma3dStudioRoot" style="width:100%;height:calc(100vh - 22px);min-height:420px"></div>
  <script src="${studioUrl}"><\/script>
  <script>
  (function(){
    var spec = ${specJson};
    var labels = ${labelsJson};
    var _n = 0;
    (function waitStudio(){
      if (typeof window.initPrisma3DStudio === 'function') {
        window.initPrisma3DStudio('prisma3dStudioRoot', spec, { isLight: ${isLight ? 'true' : 'false'}, labels: labels });
      } else if (++_n < 50) {
        setTimeout(waitStudio, 80);
      }
    })();
  })();
  <\/script>`;
}
function _buildVoiceVisualHtmlDoc(content, isLight) {
  const bgCol = isLight ? '#f8fafc' : '#0b1120';
  const fgCol = isLight ? '#0f172a' : '#eef1f7';
  const surfCol = isLight ? '#ffffff' : '#131b2e';
  const thCol = isLight ? '#2563eb' : '#38bdf8';
  const brdCol = isLight ? 'rgba(15,23,42,0.12)' : 'rgba(148,163,184,0.2)';
  const rawStr = String(content || '');
  const needsMermaid = /class=["'][^"']*mermaid|<pre[^>]*mermaid/i.test(rawStr);
  const needsChart = /\bChart\b|prismaVoiceChart/.test(rawStr);
  const needsThree = /\bTHREE\b|p3dCanvas|prisma3dStudioRoot/.test(rawStr);
  const cdnTags = [
    needsMermaid ? '<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"><\/script>' : '',
    needsChart ? '<script src="https://cdn.jsdelivr.net/npm/chart.js@4/dist/chart.umd.min.js"><\/script>' : '',
    needsThree ? '<script src="https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.min.js"><\/script>' : ''
  ].filter(Boolean).join('\n');
  const mermaidBoot = needsMermaid ? `<script>
window.addEventListener('DOMContentLoaded', function() {
  if (window.mermaid) {
    try {
      window.mermaid.initialize({ startOnLoad: true, theme: ${isLight ? "'default'" : "'dark'"}, securityLevel: 'loose' });
      if (typeof window.mermaid.run === 'function') window.mermaid.run();
    } catch (_) {}
  }
});
<\/script>` : '';
  const bridgeScript = `<script>
window.prismaAsk = function(txt) {
  try { window.parent.postMessage({ type: 'prisma-voice-ask', text: String(txt || '') }, '*'); } catch (_) {}
};
document.addEventListener('click', function(e) {
  var el = e.target && e.target.closest ? e.target.closest('[data-prisma-ask]') : null;
  if (el) {
    e.preventDefault();
    window.prismaAsk(el.getAttribute('data-prisma-ask'));
  }
});
(function(){
  var sx = 0, sy = 0, blocked = false;
  var _NO_SWIPE_SEL = 'canvas,svg,input,textarea,select,button,a,pre,code,table,[contenteditable],#prisma3dStudioRoot,#p3dCanvas,.p3d-wrap,.mermaid,[data-no-swipe]';
  document.addEventListener('touchstart', function(e) {
    blocked = false;
    if (!e.touches || e.touches.length !== 1) { blocked = true; return; }
    var tgt = e.target;
    if (tgt && tgt.closest && tgt.closest(_NO_SWIPE_SEL)) { blocked = true; return; }
    if (document.getElementById('p3dCanvas') || document.getElementById('prisma3dStudioRoot')) { blocked = true; return; }
    sx = e.touches[0].clientX; sy = e.touches[0].clientY;
  }, { passive: true });
  document.addEventListener('touchend', function(e) {
    if (blocked || !e.changedTouches || !e.changedTouches.length) return;
    var dx = e.changedTouches[0].clientX - sx, dy = e.changedTouches[0].clientY - sy;
    if (Math.abs(dx) > 72 && Math.abs(dx) > Math.abs(dy) * 1.8) {
      try { window.parent.postMessage({ type: 'prisma-voice-swipe', dir: dx < 0 ? 1 : -1 }, '*'); } catch (_) {}
    }
  }, { passive: true });
})();
<\/script>`;
  const baseCss = `<style>:root{--bg:${bgCol};--fg:${fgCol};--surface:${surfCol};--border:${brdCol};--accent:#6366f1}*{box-sizing:border-box}html,body{margin:0;padding:10px 12px;max-width:100%;overflow-x:hidden;word-break:break-word;overflow-wrap:anywhere;font-family:Inter,system-ui,sans-serif;font-size:13.5px;background:${bgCol};color:${fgCol};line-height:1.55}img,svg,canvas,video,div,section,article,main,header{max-width:100%!important}pre,code{max-width:100%;white-space:pre-wrap;word-break:break-word}h1,h2,h3,h4{margin-top:0;color:${fgCol}}button,[data-prisma-ask]{cursor:pointer}table{width:100%;max-width:100%;border-collapse:collapse;table-layout:fixed}th,td{padding:7px 8px;border-bottom:1px solid ${brdCol};text-align:left;font-size:12.5px;word-break:break-word}th{color:${thCol}}@keyframes prismaDashFlow{to{stroke-dashoffset:-24}}@keyframes prismaPop{from{opacity:0;transform:scale(.92)}to{opacity:1;transform:scale(1)}}.mermaid svg .edgePath path,.mermaid svg .flowchart-link{stroke-dasharray:6 4;animation:prismaDashFlow 1.2s linear infinite}</style>`;
  if (/^\s*<(?:!doctype|html)\b/i.test(rawStr)) {
    let doc = rawStr;
    if (/<\/head>/i.test(doc)) doc = doc.replace(/<\/head>/i, `${baseCss}${cdnTags}</head>`);
    else doc = `${baseCss}${cdnTags}${doc}`;
    if (/<\/body>/i.test(doc)) doc = doc.replace(/<\/body>/i, `${mermaidBoot}${bridgeScript}</body>`);
    else doc += `${mermaidBoot}${bridgeScript}`;
    return doc;
  }
  return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">${baseCss}${cdnTags}</head><body>${rawStr}${mermaidBoot}${bridgeScript}</body></html>`;
}

window._voicePresentSizeOverride = '';
function applyVoicePresentSize(sz) {
  const panel = document.getElementById('voiceVisualPanel');
  const btn = document.getElementById('voicePresentSizeBtn');
  const eff = ['compact', 'normal', 'wide'].includes(sz) ? sz : 'normal';
  if (panel) {
    panel.classList.remove('size-compact', 'size-normal', 'size-wide');
    panel.classList.add('size-' + eff);
  }
  if (btn) {
    const lblMap = { compact: 'กะทัดรัด', normal: 'ปกติ', wide: 'กว้างเต็มจอ' };
    btn.innerHTML = `<i class="ri-expand-left-right-line"></i> ${lblMap[eff] || 'ปกติ'}`;
  }
}
function cycleVoicePresentSize() {
  const order = ['compact', 'normal', 'wide'];
  const panel = document.getElementById('voiceVisualPanel');
  let cur = 'normal';
  if (panel && panel.classList.contains('size-compact')) cur = 'compact';
  else if (panel && panel.classList.contains('size-wide')) cur = 'wide';
  const next = order[(order.indexOf(cur) + 1) % order.length];
  window._voicePresentSizeOverride = next;
  applyVoicePresentSize(next);
}

function _paintVoiceVisualGalleryCard(autoSwitch = true) {
  const panel = document.getElementById('voiceVisualPanel');
  const badgeEl = document.getElementById('vPresentBadge');
  const pillsEl = document.getElementById('voicePresentPills');
  const bodyEl = document.getElementById('voiceVisualBody');
  const dotsEl = document.getElementById('voiceGalleryDots');
  if (!panel || !bodyEl) return;
  const cards = prismaLiveEngine.visualCards || [];
  if (badgeEl) badgeEl.textContent = `(${cards.length})`;
  if (!cards.length) {
    if (pillsEl) pillsEl.innerHTML = '';
    if (dotsEl) dotsEl.innerHTML = '';
    bodyEl.innerHTML = `
      <div class="vp-empty-stage">
        <div class="vp-empty-orb"><i class="ri-slideshow-3-line"></i></div>
        <div class="vp-empty-title">พร้อมพรีเซนต์งานแบบเรียลไทม์</div>
        <div class="vp-empty-sub">พูดหรือแตะหัวข้อด้านล่างเพื่อให้ Prisma สร้างภาพประกอบ โค้ด กราฟ หรือโมเดล 3D ทันที</div>
        <div class="vp-empty-chips">
          <button type="button" class="vp-quick-chip" onclick="if(typeof voicePresentQuickAsk==='function') voicePresentQuickAsk('ช่วยสร้าง Flowchart สรุประบบให้ดูหน่อย')"><i class="ri-flow-chart"></i> Flowchart</button>
          <button type="button" class="vp-quick-chip" onclick="if(typeof voicePresentQuickAsk==='function') voicePresentQuickAsk('ช่วยสร้างกราฟเปรียบเทียบข้อมูลให้ดูหน่อย')"><i class="ri-bar-chart-2-line"></i> กราฟข้อมูล</button>
          <button type="button" class="vp-quick-chip" onclick="if(typeof voicePresentQuickAsk==='function') voicePresentQuickAsk('ช่วยสร้างโมเดล 3D ตัวอย่างให้ดูหน่อย')"><i class="ri-box-3-line"></i> โมเดล 3D</button>
          <button type="button" class="vp-quick-chip" onclick="if(typeof voicePresentQuickAsk==='function') voicePresentQuickAsk('ช่วยสร้าง Mindmap วางแผนงานให้ดูหน่อย')"><i class="ri-mind-map"></i> Mindmap</button>
        </div>
      </div>`;
    if (autoSwitch) setVoiceStageView('voice');
    return;
  }
  if (prismaLiveEngine.visualIdx < 0) prismaLiveEngine.visualIdx = 0;
  if (prismaLiveEngine.visualIdx >= cards.length) prismaLiveEngine.visualIdx = cards.length - 1;
  const card = cards[prismaLiveEngine.visualIdx];
  applyVoicePresentSize(window._voicePresentSizeOverride || card.size || (['3d', 'chart', 'flowchart'].includes(String(card.mode || '').toLowerCase()) ? 'wide' : 'normal'));
  if (pillsEl) {
    pillsEl.innerHTML = cards.map((c, idx) =>
      `<button type="button" class="voice-present-pill ${idx === prismaLiveEngine.visualIdx ? 'active' : ''}" onclick="jumpVoiceVisualCard(${idx})">${escapeHtml(c.title || ('การ์ด ' + (idx + 1)))}</button>`
    ).join('');
  }
  if (dotsEl) {
    dotsEl.innerHTML = cards.map((c, idx) =>
      `<button type="button" class="voice-gallery-dot ${idx === prismaLiveEngine.visualIdx ? 'active' : ''}" onclick="jumpVoiceVisualCard(${idx})" title="${escapeHtml(c.title || '')}"></button>`
    ).join('');
  }
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  let mode = String(card.mode || 'html').toLowerCase().trim();
  const content = String(card.content || '').trim();
  if ((mode === 'url' || mode === 'link') && _isImageUrl(content)) mode = 'image';
  else if ((mode === 'url' || mode === 'link') && _isVideoUrl(content)) mode = 'video';

  if (mode === 'image') {
    const isExtHttp = /^https?:\/\//i.test(content);
    const imgSrc = isExtHttp ? ('/api/proxy/image?url=' + encodeURIComponent(content)) : content;
    bodyEl.innerHTML = `<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:12px;gap:10px;overflow:auto">
      <img src="${escapeHtml(imgSrc)}" data-raw-src="${escapeHtml(content)}" referrerpolicy="no-referrer" alt="${escapeHtml(card.title || '')}" style="max-width:100%;max-height:100%;border-radius:14px;object-fit:contain;box-shadow:var(--shadow-sm);cursor:zoom-in" onclick="window.open('${escapeHtml(content)}','_blank')" onerror="if(!this.dataset.triedDirect&&this.dataset.rawSrc&&this.src!==this.dataset.rawSrc){this.dataset.triedDirect='1';this.src=this.dataset.rawSrc;return;}this.style.display='none';const fb=this.nextElementSibling;if(fb)fb.style.display='flex';" />
      <div style="display:none;flex-direction:column;align-items:center;gap:8px;padding:18px 20px;border-radius:16px;background:var(--surface-2);border:1px solid var(--border);text-align:center;max-width:300px">
        <i class="ri-image-2-line" style="font-size:28px;color:var(--text-3)"></i>
        <div style="font-size:13px;font-weight:600;color:var(--text)">ไม่สามารถโหลดรูปภาพนี้ได้</div>
        <a href="${escapeHtml(content)}" target="_blank" rel="noopener noreferrer" class="btn btn-primary btn-xs" style="text-decoration:none">เปิดรูปในแท็บใหม่ ↗</a>
      </div>
    </div>`;
  } else if (mode === 'video') {
    const ytId = _extractYouTubeId(content);
    if (ytId) {
      bodyEl.innerHTML = `<iframe class="voice-visual-iframe" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen src="https://www.youtube.com/embed/${escapeHtml(ytId)}?autoplay=1&rel=0"></iframe>`;
    } else {
      bodyEl.innerHTML = `<div style="flex:1;display:flex;align-items:center;justify-content:center;padding:10px"><video controls autoplay playsinline src="${escapeHtml(content)}" style="max-width:100%;max-height:100%;border-radius:12px"></video></div>`;
    }
  } else if (mode === 'url' || mode === 'link') {
    bodyEl.innerHTML = `<div style="display:flex;flex-direction:column;height:100%">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 10px;border-bottom:1px solid var(--border);background:var(--surface);font-size:12px">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-2)">${escapeHtml(content)}</span>
        <a href="${escapeHtml(content)}" target="_blank" rel="noopener noreferrer" class="btn btn-primary btn-xs" style="text-decoration:none;flex-shrink:0">เปิดในแท็บใหม่ ↗</a>
      </div>
      <iframe class="voice-visual-iframe" sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-presentation" src="${escapeHtml(content)}"></iframe>
    </div>`;
  } else if (mode === 'markdown') {
    bodyEl.innerHTML = `<div style="padding:16px 18px;font-size:14px;line-height:1.65;color:var(--text);overflow:auto">${typeof renderMarkdown === 'function' ? renderMarkdown(content) : escapeHtml(content)}</div>`;
  } else {
    let htmlFragment = content;
    if (mode === 'flowchart' || mode === 'mermaid') htmlFragment = _buildFlowchartPresentHtml(content, isLight);
    else if (mode === 'mindmap') htmlFragment = _buildMindmapPresentHtml(content, isLight);
    else if (mode === 'chart') htmlFragment = _buildChartPresentHtml(content, isLight);
    else if (mode === '3d') htmlFragment = _build3DPresentHtml(content, isLight);
    const ifr = document.createElement('iframe');
    ifr.className = 'voice-visual-iframe';
    ifr.setAttribute('sandbox', 'allow-scripts allow-popups allow-popups-to-escape-sandbox allow-forms allow-modals');
    ifr.srcdoc = _buildVoiceVisualHtmlDoc(htmlFragment, isLight);
    bodyEl.innerHTML = '';
    bodyEl.appendChild(ifr);
  }
  const allowAuto = localStorage.getItem('prisma_voice_auto_present') !== '0';
  if (autoSwitch && allowAuto) setVoiceStageView('present');
}
function openCurrentVoiceVisualFullscreen() {
  const cards = prismaLiveEngine.visualCards || [];
  const card = cards[prismaLiveEngine.visualIdx];
  if (!card) return;
  const mode = String(card.mode || 'html').toLowerCase().trim();
  const content = String(card.content || '').trim();
  if ((mode === 'url' || mode === 'link' || mode === 'image' || mode === 'video') && content) { window.open(content, '_blank'); return; }
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  let bodyContent = content;
  if (mode === 'markdown') bodyContent = `<div style="max-width:760px;margin:0 auto">${typeof renderMarkdown === 'function' ? renderMarkdown(content) : escapeHtml(content)}</div>`;
  else if (mode === 'flowchart' || mode === 'mermaid') bodyContent = _buildFlowchartPresentHtml(content, isLight);
  else if (mode === 'mindmap') bodyContent = _buildMindmapPresentHtml(content, isLight);
  else if (mode === 'chart') bodyContent = _buildChartPresentHtml(content, isLight);
  else if (mode === '3d') bodyContent = _build3DPresentHtml(content, isLight);
  const rawHtml = _buildVoiceVisualHtmlDoc(bodyContent, isLight);
  const blob = new Blob([rawHtml], { type: 'text/html;charset=utf-8' });
  const u = URL.createObjectURL(blob);
  window.open(u, '_blank');
  setTimeout(() => URL.revokeObjectURL(u), 30000);
}
window.addEventListener('message', (ev) => {
  const d = ev && ev.data;
  if (!d || typeof d !== 'object') return;
  if (d.type === 'prisma-voice-swipe' && (d.dir === 1 || d.dir === -1)) {
    const _cards = prismaLiveEngine.visualCards || [];
    const _curCard = _cards[prismaLiveEngine.visualIdx];
    if (_cards.length > 1 && (!_curCard || String(_curCard.mode || '').toLowerCase() !== '3d')) {
      stepVoiceVisualCard(d.dir);
    }
  } else if (d.type === 'prisma-voice-ask' && d.text) {
    const txt = String(d.text).trim();
    if (!txt) return;
    toast('Sent to Prisma: ' + txt.slice(0, 48), 'info');
    if (prismaLiveEngine.connected && prismaLiveEngine.ws && prismaLiveEngine.ws.readyState === 1) {
      try { prismaLiveEngine.ws.send(JSON.stringify({ realtimeInput: { text: txt } })); } catch (_) {}
    } else {
      const inp = document.getElementById('voiceChatInput');
      if (inp) { inp.value = txt; sendVoiceOverlayChat(); }
    }
  }
});
function toggleVoiceNewMenu(force) {
  const pop = document.getElementById('voiceNewMenuPop');
  if (!pop) return;
  const q = document.getElementById('voiceQuickSettings');
  if (q) q.classList.remove('open');
  const show = typeof force === 'boolean' ? force : !pop.classList.contains('open');
  const incBtn = document.getElementById('vnmIncognitoBtn');
  if (incBtn) incBtn.classList.toggle('active', !!prismaLiveEngine.incognito);
  pop.classList.toggle('open', show);
}
async function startFreshVoiceSession(isIncognito) {
  toggleVoiceNewMenu(false);
  const btn = document.getElementById('voiceNewMenuBtn');
  const lbl = document.getElementById('voiceStatusLbl');
  prismaLiveEngine.incognito = !!isIncognito;
  if (isIncognito) {
    prismaLiveEngine.visualCards = [];
    prismaLiveEngine.visualIdx = 0;
    _paintVoiceVisualGalleryCard(false);
    const box = document.getElementById('voiceChatMsgs');
    if (box) box.innerHTML = '<div style="color:var(--text-3);text-align:center;padding:18px 8px">โหมดคุยแบบไม่จำ (Incognito) — ข้อความและการ์ดพรีเซนต์รอบนี้จะไม่ถูกบันทึก</div>';
    if (btn) { btn.innerHTML = '<i class="ri-spy-line"></i> ไม่จำ'; btn.classList.add('btn-primary'); }
    _setVoiceStatusText(lbl, 'โหมดไม่จำ (Incognito) · กำลังเชื่อมต่อสายใหม่...', 'Incognito mode · Reconnecting...');
    if (prismaVoice.open && typeof startNativeGeminiLive === 'function') startNativeGeminiLive((lastStateCache && lastStateCache.active_profile) || 'prisma');
    toast('Incognito voice mode enabled', 'info');
  } else {
    if (btn) { btn.innerHTML = '<i class="ri-add-line"></i>'; btn.classList.remove('btn-primary'); }
    try {
      if (prismaVoice.open && typeof _flushVoiceTurnToSession === 'function') await _flushVoiceTurnToSession();
      const prof = (lastStateCache && lastStateCache.active_profile) || 'prisma';
      const r = await api('/api/sessions', { method: 'POST', body: JSON.stringify({ profile_id: prof, title: 'ห้องคุยเสียงใหม่' }) });
      if (r && r.session) {
        prismaLiveEngine.activeSessionId = r.session.id;
        prismaLiveEngine.visualCards = [];
        prismaLiveEngine.visualIdx = 0;
        _paintVoiceVisualGalleryCard(false);
        if (typeof refreshState === 'function') await refreshState();
        renderVoiceOverlayMessages();
        if (prismaVoice.open && typeof startNativeGeminiLive === 'function') startNativeGeminiLive((lastStateCache && lastStateCache.active_profile) || 'prisma');
        toast('Created new voice room', 'ok');
      }
    } catch (e) { toast(e.message || 'Failed to create new room', 'err'); }
  }
}

function voicePresentQuickAsk(promptText) {
  const inp = document.getElementById('voiceChatInput');
  if (inp) {
    inp.value = promptText;
    if (typeof sendVoiceOverlayChat === 'function') sendVoiceOverlayChat();
  }
}
