/* Modular part 3 extracted from views/chat-execution-view.js */
async function loadCloudAutoUpdateStatus() {
  try {
    const st = await api('/api/system/auto-update');
    _renderCloudAutoUpdateUI(st);
  } catch (_) {}
}

async function saveCloudAutoUpdateConfig() {
  try {
    const gk = (document.getElementById('cuGdriveKey') || {}).value || '';
    const gt = (document.getElementById('cuGithubToken') || {}).value || '';
    const payload = {
      source: (document.getElementById('cuSource') || {}).value || 'gdrive',
      check_interval_min: parseInt((document.getElementById('cuInterval') || {}).value || '30', 10) || 30,
      gdrive_folder: (document.getElementById('cuGdriveFolder') || {}).value || '',
      gdrive_api_key: gk.trim() ? gk.trim() : '__KEEP__',
      github_repo: (document.getElementById('cuGithubRepo') || {}).value || '',
      github_token: gt.trim() ? gt.trim() : '__KEEP__',
      auto_check: !!(document.getElementById('cuAutoCheck') || {}).checked,
      auto_apply: !!(document.getElementById('cuAutoApply') || {}).checked,
    };
    const st = await api('/api/system/auto-update/config', { method: 'POST', body: JSON.stringify(payload) });
    _renderCloudAutoUpdateUI(st);
    toast('Saved Cloud Auto-Update settings', 'ok');
  } catch (e) { toast(e.message || 'Save failed', 'err'); }
}

async function checkCloudAutoUpdate(showToast = true) {
  const btn = document.getElementById('btnCheckCloudUpd');
  if (btn) { btn.disabled = true; btn.innerHTML = '<i class="ri-loader-4-line"></i> กำลังเช็ก...'; }
  try {
    const st = await api('/api/system/auto-update/check', { method: 'POST', body: '{}' });
    _renderCloudAutoUpdateUI(st);
    if (showToast) {
      if (st.last_error) toast('Update check failed: ' + st.last_error, 'err');
      else if (st.has_update && st.latest) toast(`New version ${st.latest.version} available!`, 'ok');
      else toast(`Already on the latest version (${st.current_version})`, 'info');
    }
  } catch (e) {
    if (showToast) toast(e.message || 'Update check failed', 'err');
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '<i class="ri-refresh-line"></i> เช็กอัปเดตตอนนี้'; }
  }
}

function _setUpdateProgressUI(prefix, pct, label, show = true) {
  const wrap = document.getElementById(prefix + 'ProgressWrap');
  const fill = document.getElementById(prefix + 'ProgressFill');
  const pctEl = document.getElementById(prefix + 'ProgressPct');
  const lblEl = document.getElementById(prefix + 'ProgressLbl');
  if (wrap) wrap.classList.toggle('show', !!show);
  const clamped = Math.max(0, Math.min(100, Math.round(pct)));
  if (fill) fill.style.width = clamped + '%';
  if (pctEl) pctEl.textContent = clamped + '%';
  if (lblEl && label) lblEl.textContent = (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? window.PrismaI18n.translateText(label) : label;
}

async function applyCloudAutoUpdate() {
  if (!(await prismaDialogConfirm('ดาวน์โหลดเวอร์ชันใหม่จาก Cloud มาอัปเดตทับโค้ด (เก็บ config/ความจำเดิม 100%) และรีสตาร์ทเซิร์ฟเวอร์เลยใช่ไหม?', { okText: 'อัปเดตและรีสตาร์ท' }))) return;
  const btn = document.getElementById('btnApplyCloudUpd');
  if (btn) { btn.disabled = true; btn.innerHTML = '<i class="ri-loader-4-line"></i> กำลังดาวน์โหลด &amp; อัปเดต...'; }
  let pct = 12;
  _setUpdateProgressUI('cloudUpdate', pct, 'กำลังเชื่อมต่อและดาวน์โหลดไฟล์จาก Cloud...', true);
  const progTimer = setInterval(() => {
    if (pct < 88) {
      pct = Math.min(88, pct + (pct < 45 ? 11 : 5));
      const msg = pct < 45 ? 'กำลังดาวน์โหลดแพ็กเกจเวอร์ชันใหม่...' : (pct < 75 ? 'กำลังสำรองข้อมูลและแตกไฟล์...' : 'กำลังติดตั้งไฟล์โค้ดใหม่...');
      _setUpdateProgressUI('cloudUpdate', pct, msg, true);
    }
  }, 450);
  try {
    const r = await api('/api/system/auto-update/apply', { method: 'POST', body: JSON.stringify({ auto_restart: true }) });
    clearInterval(progTimer);
    _setUpdateProgressUI('cloudUpdate', 100, `อัปเดตเป็น ${r.cloud_release ? r.cloud_release.version : 'เวอร์ชันใหม่'} สำเร็จ — กำลังรีสตาร์ท...`, true);
    toast(`Updated to ${r.cloud_release ? r.cloud_release.version : 'new version'} (${r.updated_count || 0} files) — restarting...`, 'ok');
    setTimeout(() => location.reload(), 3400);
  } catch (e) {
    clearInterval(progTimer);
    _setUpdateProgressUI('cloudUpdate', 0, 'อัปเดตไม่สำเร็จ', false);
    toast('Update failed: ' + (e.message || ''), 'err');
    if (btn) { btn.disabled = false; btn.innerHTML = '<i class="ri-download-cloud-2-line"></i> ดาวน์โหลด &amp; อัปเดตทันที'; }
  }
}

/* === PRISMA v191: DYNAMIC CHROME TAB TITLE + SMOOTH MARQUEE TICKER === */
let _tabTitleTickerTimer = null;
let _tabTitleBaseText = '';
let _tabTitleOffset = 0;

function updatePrismaTabTitle() {
  try {
    const unread = (typeof prismaNotify !== 'undefined' && prismaNotify && prismaNotify.unread) ? prismaNotify.unread : 0;
    const isRunning = !!(lastStateCache && lastStateCache.execution && lastStateCache.execution.is_running);
    const activeSid = lastStateCache && lastStateCache.session_id;
    let roomTitle = '';
    if (activeSid && Array.isArray(allSessionsCache)) {
      const sObj = allSessionsCache.find(s => s.id === activeSid);
      if (sObj && sObj.title) roomTitle = String(sObj.title).trim();
    }
    if (!roomTitle && lastStateCache && lastStateCache.session_title) {
      roomTitle = String(lastStateCache.session_title).trim();
    }
    const prefix = unread > 0 ? `(${unread}) Prisma` : 'Prisma';
    let detail = '';
    if (typeof setPrismaTabNotiFavicon === 'function') setPrismaTabNotiFavicon(unread > 0);
    if (unread > 0 && typeof prismaNotify !== 'undefined' && prismaNotify.items && prismaNotify.items[0]) {
      detail = prismaNotify.items[0].title || 'New Notification';
    } else if (isRunning) {
      detail = `Running${roomTitle ? ' · ' + roomTitle : ''}`;
    } else if (roomTitle) {
      detail = roomTitle;
    } else {
      detail = 'AI Core';
    }
    const fullKey = `${prefix}|||${detail}`;
    if (fullKey !== _tabTitleBaseText) {
      _tabTitleBaseText = fullKey;
      _tabTitleOffset = 0;
      document.title = `${prefix} · ${detail}`;
    }
    if (!_tabTitleTickerTimer) {
      _tabTitleTickerTimer = setInterval(() => {
        if (document.hidden || !_tabTitleBaseText) return;
        const [pf, dt] = _tabTitleBaseText.split('|||');
        if (!dt || dt.length <= 18) {
          const staticTitle = `${pf} · ${dt || 'AI Core'}`;
          if (document.title !== staticTitle) document.title = staticTitle;
          return;
        }
        const padded = dt + '   •   ';
        _tabTitleOffset = (_tabTitleOffset + 1) % padded.length;
        const win = (padded + padded).slice(_tabTitleOffset, _tabTitleOffset + 20);
        document.title = `${pf} · ${win}`;
      }, 900);
    }
  } catch (_) {}
}

let _chatNearBottom = true;
function updateChatScrollDownBtn() {
  const sw = document.getElementById('messagesScroll');
  const btn = document.getElementById('btnChatScrollDown');
  if (!sw || !btn) return;
  const dist = sw.scrollHeight - sw.scrollTop - sw.clientHeight;
  _chatNearBottom = dist <= 110;
  btn.classList.toggle('show', dist > 90);
}
function scrollChatToBottom(force = false) {
  const sw = document.getElementById('messagesScroll');
  if (!sw) return;
  if (!force && !_chatNearBottom) return;
  requestAnimationFrame(() => {
    sw.scrollTop = sw.scrollHeight + 240;
    setTimeout(() => {
      if (force || _chatNearBottom) sw.scrollTop = sw.scrollHeight + 240;
      updateChatScrollDownBtn();
    }, 60);
  });
}
(function _bindChatScrollTracker() {
  const sw = document.getElementById('messagesScroll');
  if (sw && !sw._prismaScrollBound) {
    sw._prismaScrollBound = true;
    sw.addEventListener('scroll', updateChatScrollDownBtn, { passive: true });
  }
})();

function autoResizeChatInput() {
  const inp = document.getElementById('chatInput');
  if (!inp) return;
  const minH = window.innerWidth <= 900 ? 36 : 38;
  const maxH = window.innerWidth <= 900 ? 128 : 160;
  inp.style.height = minH + 'px';
  const targetH = Math.max(minH, Math.min(inp.scrollHeight, maxH));
  inp.style.height = targetH + 'px';
  inp.style.overflowY = inp.scrollHeight > maxH ? 'auto' : 'hidden';
}
function saveActiveRoomDraft() {
  const inp = document.getElementById('chatInput');
  if (!inp) return;
  const sid = (lastStateCache && lastStateCache.session_id) || '';
  if (sid) localStorage.setItem('prisma_draft_' + sid, inp.value || '');
}
document.getElementById('chatInput').addEventListener('input', function() {
  autoResizeChatInput();
  saveActiveRoomDraft();
});
document.getElementById('chatInput').addEventListener('paste', handlePasteEvent);
document.getElementById('chatInput').addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    if (e.ctrlKey || e.metaKey) sendChat(true);
    else handlePrimarySend();
  }
});

async function handleFiles(fileList) {
  for (const f of fileList) {
    const b64 = await new Promise(resolve => { const r = new FileReader(); r.onload = () => resolve(r.result); r.readAsDataURL(f); });
    pendingAttachments.push({ name: f.name, mime_type: f.type || 'application/octet-stream', content_base64: b64 });
  }
  renderAttachments();
}
function renderAttachments() {
  const bar = document.getElementById('attBar'); bar.innerHTML = '';
  pendingAttachments.forEach((a, idx) => {
    const chip = document.createElement('div'); chip.className = 'att-pill';
    if (a.mime_type.startsWith('image/')) {
      const img = document.createElement('img'); img.src = a.content_base64; img.title = 'คลิกเพื่อขยาย ซูม ลากเลื่อน หรือลบรูปนี้';
      img.onclick = () => {
        const imgs = pendingAttachments.filter(x => x.mime_type.startsWith('image/')).map(x => ({ name: x.name, url: x.content_base64, mime: x.mime_type, ref: x }));
        const pos = imgs.findIndex(x => x.ref === a);
        openImageGallery(imgs, Math.max(0, pos), true);
      };
      chip.appendChild(img);
    }
    const sp = document.createElement('span'); sp.textContent = a.name; sp.style.cursor = 'pointer';
    sp.onclick = () => openPreview(a.name, a.content_base64, a.mime_type);
    chip.appendChild(sp);
    const del = document.createElement('button'); del.className = 'btn btn-ghost btn-xs'; del.innerHTML = '<i class="ri-close-line"></i>';
    del.onclick = () => { pendingAttachments.splice(idx, 1); renderAttachments(); };
    chip.appendChild(del);
    bar.appendChild(chip);
  });
}

let wasBackendRunning = false;
let sendStartedAt = 0;
async function sendChat(enqueue) {
  if (isSending && !enqueue) return;
  const input = document.getElementById('chatInput');
  const text = input.value.trim();
  if (!text && !pendingAttachments.length) return;
  const role = (lastStateCache && lastStateCache.active_profile) || (document.getElementById('activeProfilePicker') && document.getElementById('activeProfilePicker').value) || 'prisma';
  const mode = activeFlowMode || 'chat';
  const depth = (document.getElementById('chatDepthSelect') || {}).value || 'normal';
  const atts = [...pendingAttachments];
  input.value = ''; autoResizeChatInput(); localStorage.removeItem('prisma_draft_' + ((lastStateCache && lastStateCache.session_id) || 'default')); pendingAttachments = []; renderAttachments();

  if (enqueue) {
    try {
      await api('/api/chat', { method: 'POST', body: JSON.stringify({ message: text, role, attachments: atts, enqueue: true, mode, depth, stage_viewport: (typeof getPrismaStageViewport === 'function' ? getPrismaStageViewport() : null) }) });
      toast('Added to queue', 'ok');
      refreshState();
    } catch (err) { toast(err.message, 'err'); }
    return;
  }

  isSending = true;
  wasBackendRunning = false;
  sendStartedAt = Date.now();
  renderExecutionStatus({ _synthetic: true, is_running: true, is_paused: false, state: 'thinking', step: 1, max_steps: 0, detail: 'กำลังเริ่มต้นรอบการทำงาน...', timeline: [], steering_queue: [] });
  connectLiveStream();
  const box = document.getElementById('messages');
  const hero = box.querySelector('.hero'); if (hero) hero.remove();
  const nowTs = formatMsgTime(new Date().toISOString());
  const curSid = lastStateCache ? lastStateCache.session_id : undefined;
  const oldTh = document.getElementById('thinkingRow'); if (oldTh) oldTh.remove();
  let optThumbsHtml = '';
  const optImgs = [];
  if (atts.length) {
    const itemsHtml = atts.map(a => {
      const isImg = /^image\//i.test(a.mime_type || '') || /\.(png|jpe?g|webp|gif|bmp)$/i.test(a.name || '');
      if (isImg && (a.content_base64 || a.preview_url)) {
        const src = a.preview_url || (String(a.content_base64).startsWith('data:') ? a.content_base64 : `data:${a.mime_type || 'image/png'};base64,${a.content_base64}`);
        const imgIdx = optImgs.length;
        optImgs.push({ name: a.name || 'image.png', url: src, mime: a.mime_type || 'image/png' });
        return `<img class="msg-thumb" data-opt-img-idx="${imgIdx}" style="cursor:zoom-in" src="${src}" alt="${escapeHtml(a.name || 'image')}" />`;
      }
      return `<span class="file-chip">${escapeHtml(a.name || 'file')}</span>`;
    }).join('');
    if (itemsHtml) optThumbsHtml = `<div class="msg-thumbs">${itemsHtml}</div>`;
  }
  box.insertAdjacentHTML('beforeend', `
    <div class="msg-row user" data-optimistic-user="1"><div class="msg-av">U</div><div class="msg-card"><div class="msg-head msg-head-user"><span class="msg-time">${escapeHtml(nowTs)}</span><span class="msg-sender-wrap"><span class="msg-sender">คุณ</span><span class="msg-head-av msg-head-av-user"><i class="ri-user-3-fill"></i></span></span></div>${optThumbsHtml}<div class="msg-body">${escapeHtml(text || '(แนบไฟล์)')}</div></div></div>
    <div class="msg-row assistant" id="thinkingRow"><div class="msg-av">◈</div><div class="msg-card prisma-think-card"><div class="msg-head"><span class="msg-sender">@${escapeHtml(role)} · Prisma</span><span class="msg-time">กำลังทำงาน</span></div><div class="prisma-think-head"><span class="prisma-eq" aria-hidden="true"><span></span><span></span><span></span><span></span></span><span class="prisma-shimmer">Prisma กำลังคิดวิเคราะห์และวางลำดับคำตอบ...</span></div></div></div>`);
  if (optImgs.length) {
    const optRows = box.querySelectorAll('[data-optimistic-user="1"]');
    const lastOptRow = optRows.length ? optRows[optRows.length - 1] : null;
    if (lastOptRow) {
      lastOptRow.querySelectorAll('img[data-opt-img-idx]').forEach((imgEl) => {
        const idx = parseInt(imgEl.getAttribute('data-opt-img-idx') || '0', 10);
        imgEl.onclick = () => { if (typeof openImageGallery === 'function') openImageGallery(optImgs, Math.max(0, idx), false); };
      });
    }
  }
  document.getElementById('messagesScroll').scrollTop = document.getElementById('messagesScroll').scrollHeight;

  try {
    await api('/api/chat', { method: 'POST', body: JSON.stringify({ message: text, role, attachments: atts, enqueue: false, async: true, mode, depth, session_id: curSid, stage_viewport: (typeof getPrismaStageViewport === 'function' ? getPrismaStageViewport() : null) }) });
  } catch (err) {
    isSending = false;
    wasBackendRunning = false;
    toast(err.message, 'err');
    const th = document.getElementById('thinkingRow');
    if (th) { const tgt = th.querySelector('.msg-body') || th.querySelector('.prisma-think-head') || th.querySelector('.msg-card'); if (tgt) tgt.innerHTML = `<span style="color:var(--red)">${escapeHtml(err.message)}</span>`; }
    renderExecutionStatus({ is_running: false, is_paused: false, state: 'idle' });
  }
}

/* --- CHAT HISTORY TOOLS --- */
