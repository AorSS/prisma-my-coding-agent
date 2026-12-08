/* Modular part 2 extracted from views/chat-execution-view.js */
function syncApprovalModal(pending) {
  const modal = document.getElementById('approvalModal');
  if (!modal) return;
  if (pending && (pending.target || pending.command)) {
    activeApprovalId = pending.id || 'pending';
    document.getElementById('apprModalTitle').textContent = '' + (pending.detail || ('AI ขออนุมัติ' + (pending.kind_label || 'คำสั่ง Shell')));
    document.getElementById('apprModalKind').textContent = (pending.kind_label || pending.kind || 'shell').toUpperCase();
    document.getElementById('apprModalCmd').textContent = pending.target || pending.command;
    modal.style.display = 'flex';
  } else {
    activeApprovalId = null;
    modal.style.display = 'none';
  }
}

function connectLiveStream() {
  if (execEventSource) return;
  if (typeof EventSource !== 'undefined') {
    execEventSource = new EventSource('/api/execution/stream');
    const _handleSse = ev => {
      try { renderExecutionStatus(JSON.parse(ev.data)); } catch {}
    };
    execEventSource.onmessage = _handleSse;
    [
      'snapshot', 'voice_synced', 'chat_done', 'state_updated', 'sessions_updated',
      'config_reloaded', 'ui_reloaded', 'backend_restarting', 'approval_required',
      'profiles_reloaded', 'skills_reloaded', 'stage_updated', 'cloud_update_available'
    ].forEach(evName => execEventSource.addEventListener(evName, _handleSse));
    execEventSource.onerror = () => {
      if (execEventSource) { execEventSource.close(); execEventSource = null; }
      if (!sseReconnectTimer) {
        sseReconnectTimer = setTimeout(() => {
          sseReconnectTimer = null;
          connectLiveStream();
        }, 1800);
      }
      if (isSending && !execPollTimer) {
        execPollTimer = setInterval(async () => {
          try { renderExecutionStatus(await api('/api/execution/status')); } catch {}
        }, 600);
      }
    };
  } else if (!execPollTimer) {
    execPollTimer = setInterval(async () => {
      try { renderExecutionStatus(await api('/api/execution/status')); } catch {}
    }, 1000);
  }
}
function startExecPolling() {
  connectLiveStream();
}
function stopExecPolling() {
  if (execPollTimer) { clearInterval(execPollTimer); execPollTimer = null; }
}
async function resolveShellApproval(approved, allowAlways = false) {
  try {
    const ex = await api('/api/execution/approve', {
      method: 'POST',
      body: JSON.stringify({ approved: !!approved, allow_always: !!allowAlways }),
    });
    syncApprovalModal(null);
    renderExecutionStatus(ex);
    toast(
      approved ? (allowAlways ? 'อนุญาตตลอด Session นี้แล้ว' : 'อนุญาตครั้งเดียวแล้ว') : 'ปฏิเสธคำขอแล้ว',
      approved ? 'ok' : 'err'
    );
  } catch (e) { toast(e.message, 'err'); }
}
window.addEventListener('keydown', ev => {
  const modal = document.getElementById('approvalModal');
  if (!modal || modal.style.display !== 'flex') return;
  if (ev.key === 'Escape' || ev.key.toLowerCase() === 'n') { ev.preventDefault(); resolveShellApproval(false, false); }
  else if (ev.key.toLowerCase() === 'y' || ev.key === 'Enter') { ev.preventDefault(); resolveShellApproval(true, false); }
  else if (ev.key.toLowerCase() === 'a') { ev.preventDefault(); resolveShellApproval(true, true); }
});
async function toggleAutoApproveShell(enabled) {
  try {
    const ex = await api('/api/execution/auto-approve', { method: 'POST', body: JSON.stringify({ enabled }) });
    renderExecutionStatus(ex);
    toast(enabled ? 'Auto-Approve Shell enabled for this session' : 'Auto-Approve Shell disabled', 'info');
  } catch (e) { toast(e.message, 'err'); }
}

async function toggleExecPause() {
  try {
    const ex = await api(execPaused ? '/api/execution/resume' : '/api/execution/pause', { method: 'POST', body: '{}' });
    renderExecutionStatus(ex);
    toast(execPaused ? 'Execution resumed' : 'Execution paused', 'info');
  } catch (e) { toast(e.message, 'err'); }
}
async function stopExecution() {
  try {
    const ex = await api('/api/execution/stop', { method: 'POST', body: '{}' });
    renderExecutionStatus(ex);
    toast('Sent immediate stop signal (Break)', 'err');
  } catch (e) { toast(e.message, 'err'); }
}
let activeFlowMode = localStorage.getItem('mca_flow_mode') || 'chat';
function setFlowMode(m) {
  activeFlowMode = ['chat', 'coding', 'plan'].includes(m) ? m : 'chat';
  localStorage.setItem('mca_flow_mode', activeFlowMode);
  const fSel = document.getElementById('flowModeSelect');
  if (fSel && fSel.value !== activeFlowMode) {
    fSel.value = activeFlowMode;
    if (window.PrismaSelect && typeof window.PrismaSelect.sync === 'function') window.PrismaSelect.sync(fSel);
  }
  document.querySelectorAll('#flowSegBar .flow-seg-btn').forEach(b => {
    b.classList.toggle('active', b.getAttribute('data-flow') === activeFlowMode);
  });
}
setTimeout(() => setFlowMode(activeFlowMode), 0);

async function injectSteering(text) {
  try {
    const r = await api('/api/execution/steer', { method: 'POST', body: JSON.stringify({ text, only_if_running: true }) });
    if (r && r.idle) {
      // Backend already finished previous run -> send cleanly as a normal chat message!
      isSending = false;
      wasBackendRunning = false;
      document.getElementById('chatInput').value = text;
      sendChat(false);
      return;
    }
    // Natural friend-like UX: show the user's follow-up bubble right above the thinking row with ZERO alert/toast
    const box = document.getElementById('messages');
    const nowTs = formatMsgTime(new Date().toISOString());
    const bubbleHtml = `<div class="msg-row user"><div class="msg-av">U</div><div class="msg-card"><div class="msg-head msg-head-user"><span class="msg-time">${escapeHtml(nowTs)}</span><span class="msg-sender-wrap"><span class="msg-sender">คุณ</span><span class="msg-head-av msg-head-av-user"><i class="ri-user-3-fill"></i></span></span></div><div class="msg-body">${escapeHtml(text)}</div></div></div>`;
    const th = document.getElementById('thinkingRow');
    if (th) th.insertAdjacentHTML('beforebegin', bubbleHtml);
    else if (box) box.insertAdjacentHTML('beforeend', bubbleHtml);
    const sw = document.getElementById('messagesScroll');
    if (sw) sw.scrollTop = sw.scrollHeight;
    if (r && r.execution) renderExecutionStatus(r.execution);
  } catch (e) { toast(e.message, 'err'); }
}
async function deleteSteer(id) {
  try {
    const r = await api('/api/execution/steer/' + id, { method: 'DELETE' });
    renderExecutionStatus(r.execution);
  } catch (e) { toast(e.message, 'err'); }
}


function syncComposerActionBtn(force) {
  const btn = document.getElementById('sendBtn');
  const inp = document.getElementById('chatInput');
  if (!btn || !inp) return;
  const hasText = !!(inp.value && inp.value.trim().length > 0);
  const hasAtt = typeof pendingAttachments !== 'undefined' && Array.isArray(pendingAttachments) && pendingAttachments.length > 0;
  const wantSend = hasText || hasAtt;
  const targetMode = wantSend ? 'send' : 'voice';
  if (!force && btn.dataset.mode === targetMode) return;
  btn.dataset.mode = targetMode;
  const _t = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? window.PrismaI18n.translateText(s) : s;
  if (wantSend) {
    btn.innerHTML = '<i class="ri-send-plane-2-fill"></i>';
    btn.title = _t('ส่งคำสั่ง (Enter)');
  } else {
    btn.innerHTML = '<i class="ri-mic-line"></i>';
    btn.title = _t('เปิดโหมดคุยเสียง Prisma Voice');
  }
}

function handleComposerAction() {
  const inp = document.getElementById('chatInput');
  const hasText = !!(inp && inp.value && inp.value.trim().length > 0);
  const hasAtt = typeof pendingAttachments !== 'undefined' && Array.isArray(pendingAttachments) && pendingAttachments.length > 0;
  if (!hasText && !hasAtt && !isSending) {
    if (typeof openPrismaVoiceMode === 'function') openPrismaVoiceMode();
    return;
  }
  handlePrimarySend();
  setTimeout(syncComposerActionBtn, 30);
}

(function _initComposerMorphWatcher() {
  const bind = () => {
    const inp = document.getElementById('chatInput');
    if (inp && !inp.dataset.morphBound) {
      inp.dataset.morphBound = '1';
      inp.addEventListener('input', syncComposerActionBtn);
      inp.addEventListener('change', syncComposerActionBtn);
      syncComposerActionBtn();
    }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind);
  else setTimeout(bind, 80);
})();

function handlePrimarySend() {
  const input = document.getElementById('chatInput');
  const text = input.value.trim();
  if (isSending) {
    if (!text) return;
    input.value = '';
    injectSteering(text);
    return;
  }
  sendChat(false);
  setTimeout(syncComposerActionBtn, 40);
}

function renderQueue(q) {
  queuePaused = !!q.paused;
  document.getElementById('pauseBtn').textContent = queuePaused ? 'ทำต่อคิว' : 'พักคิว';
  const list = document.getElementById('queueList');
  list.innerHTML = '';
  const items = q.items || [];
  if (!items.length) {
    list.innerHTML = '<div style="color:var(--text-3);font-size:12px;text-align:center;padding:24px 8px">คิวยังว่าง — กด "+ ใส่คิวถัดไป" เพื่อวางแผนคำสั่งล่วงหน้า</div>';
    return;
  }
  for (const it of items) {
    const card = document.createElement('div'); card.className = 'q-item';
    card.innerHTML = `
      <div class="row" style="justify-content:space-between;font-size:11px;color:var(--text-2)"><span>@${it.role} · ${(it.attachments||[]).length} ไฟล์</span><span class="badge ${it.status}">${it.status}</span></div>
      <textarea rows="2" id="qtxt-${it.id}">${escapeHtml(it.text)}</textarea>
      <div class="row">
        <button class="btn btn-secondary btn-xs" onclick="saveQueueItem('${it.id}')">บันทึก</button>
        <button class="btn btn-secondary btn-xs" onclick="moveQueueItem('${it.id}','up')">↑</button>
        <button class="btn btn-secondary btn-xs" onclick="moveQueueItem('${it.id}','down')">↓</button>
        <button class="btn btn-danger btn-xs" onclick="deleteQueueItem('${it.id}')">ลบ</button>
      </div>`;
    list.appendChild(card);
  }
}

const dropArea = document.getElementById('chatDropArea');
const dropOverlay = document.getElementById('dropOverlay');
['dragenter','dragover'].forEach(ev => dropArea.addEventListener(ev, e => { e.preventDefault(); dropOverlay.classList.add('show'); }));
['dragleave','drop'].forEach(ev => dropArea.addEventListener(ev, e => { e.preventDefault(); dropOverlay.classList.remove('show'); }));
dropArea.addEventListener('drop', e => { if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files); });

let pasteCounter = 0;
function handlePasteEvent(e) {
  const items = (e.clipboardData || {}).items || [];
  const files = [];
  for (const it of items) {
    if (it.kind === 'file') {
      const f = it.getAsFile();
      if (f) {
        pasteCounter++;
        const ext = (f.type && f.type.includes('/')) ? f.type.split('/')[1].replace('jpeg', 'jpg') : 'png';
        const needsRename = !f.name || f.name === 'image.png' || f.name === 'blob';
        const namedFile = needsRename ? new File([f], `pasted_${pasteCounter}.${ext}`, { type: f.type || 'image/png' }) : f;
        files.push(namedFile);
      }
    }
  }
  if (files.length) {
    e.preventDefault();
    handleFiles(files);
    toast(`Attached ${files.length} file(s) (${pendingAttachments.length + files.length} total)`, 'ok');
  }
}


/* === PRISMA v196: CLOUD AUTO-UPDATER (GOOGLE DRIVE + GITHUB READY) === */
function onCloudUpdSourceChange() {
  const src = (document.getElementById('cuSource') || {}).value || 'gdrive';
  const gd = document.getElementById('cuGdriveFields');
  const gh = document.getElementById('cuGithubFields');
  if (gd) gd.style.display = src === 'gdrive' ? 'grid' : 'none';
  if (gh) gh.style.display = src === 'github' ? 'grid' : 'none';
}

function _renderCloudAutoUpdateUI(st) {
  if (!st || !st.config) return;
  const c = st.config;
  const srcEl = document.getElementById('cuSource');
  if (srcEl) {
    srcEl.value = c.source || 'gdrive';
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(srcEl);
  }
  const intEl = document.getElementById('cuInterval');
  if (intEl) intEl.value = c.check_interval_min || 30;
  const gfEl = document.getElementById('cuGdriveFolder');
  if (gfEl) gfEl.value = c.gdrive_folder || '';
  const gkEl = document.getElementById('cuGdriveKey');
  if (gkEl) {
    gkEl.value = '';
    gkEl.placeholder = c.has_gdrive_api_key ? `บันทึกไว้แล้ว (${c.gdrive_api_key_masked}) — ใส่ใหม่เพื่อเปลี่ยน` : 'เว้นว่างได้หากแชร์ลิงก์โฟลเดอร์...';
  }
  const grEl = document.getElementById('cuGithubRepo');
  if (grEl) grEl.value = c.github_repo || '';
  const gtEl = document.getElementById('cuGithubToken');
  if (gtEl) {
    gtEl.value = '';
    gtEl.placeholder = c.has_github_token ? `บันทึกไว้แล้ว (${c.github_token_masked}) — ใส่ใหม่เพื่อเปลี่ยน` : 'ghp_... (เว้นว่างได้ถ้าเป็น Public)';
  }
  const acEl = document.getElementById('cuAutoCheck');
  if (acEl) acEl.checked = !!c.auto_check;
  const aaEl = document.getElementById('cuAutoApply');
  if (aaEl) aaEl.checked = !!c.auto_apply;
  onCloudUpdSourceChange();

  const badge = document.getElementById('cloudUpdStatusBadge');
  const info = document.getElementById('cuLatestInfo');
  const applyBtn = document.getElementById('btnApplyCloudUpd');
  if (badge) {
    if (st.last_error) {
      badge.className = 'badge err';
      badge.textContent = 'เช็กไม่สำเร็จ';
    } else if (st.has_update && st.latest) {
      badge.className = 'badge warn';
      badge.textContent = `มีเวอร์ชันใหม่ ${st.latest.version}`;
    } else if (st.last_check_at) {
      badge.className = 'badge ok';
      badge.textContent = `เป็นเวอร์ชันล่าสุด (${st.current_version})`;
    } else {
      badge.className = 'badge';
      badge.textContent = `ปัจจุบัน ${st.current_version}`;
    }
  }
  if (info) {
    if (st.last_error) {
      info.style.display = 'block';
      info.innerHTML = `<span style="color:#ef4444"><i class="ri-error-warning-line"></i> ${escapeHtml(st.last_error)}</span>`;
    } else if (st.has_update && st.latest) {
      info.style.display = 'block';
      info.innerHTML = `<i class="ri-sparkling-line" style="color:var(--accent)"></i> พบเวอร์ชันใหม่ <b>${escapeHtml(st.latest.version)}</b> (<code>${escapeHtml(st.latest.name)}</code>) จาก <b>${st.latest.source === 'github' ? 'GitHub' : 'Google Drive'}</b>`;
    } else if (st.last_check_at) {
      info.style.display = 'block';
      info.innerHTML = `<i class="ri-checkbox-circle-line" style="color:#22c55e"></i> ใช้เวอร์ชันล่าสุดอยู่แล้ว (${escapeHtml(st.current_version)}) · เช็กล่าสุด ${escapeHtml(st.last_check_at.replace('T', ' '))}`;
    } else {
      info.style.display = 'none';
    }
  }
  if (applyBtn) {
    if (st.has_update && st.latest) {
      applyBtn.style.display = 'inline-flex';
      applyBtn.innerHTML = `<i class="ri-download-cloud-2-line"></i> ดาวน์โหลด &amp; อัปเดตเป็น ${escapeHtml(st.latest.version)} ทันที`;
    } else {
      applyBtn.style.display = 'none';
    }
  }
}

