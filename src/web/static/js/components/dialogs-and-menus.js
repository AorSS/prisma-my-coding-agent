/* Prisma Component: Custom Confirm/Prompt Dialogs, Popovers & Running Jobs */
/* === PRISMA v184: CUSTOM MODAL DIALOGS, PROFILE DROPDOWN, SIDEBAR SEARCH & SESSION KEBAB MENU === */
let _prismaDlgResolve = null;
let _prismaDlgMode = 'confirm';

function _tDlg(text) {
  const s = String(text == null ? '' : text);
  if (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') {
    return window.PrismaI18n.translateText(s);
  }
  return s;
}

function _prismaDlgIconBadge(type) {
  const map = {
    danger: { cls: 'is-danger', icon: 'ri-error-warning-line' },
    warn:   { cls: 'is-warn',   icon: 'ri-alert-line' },
    ok:     { cls: 'is-ok',     icon: 'ri-checkbox-circle-line' },
    prompt: { cls: 'is-info',   icon: 'ri-edit-2-line' },
    info:   { cls: 'is-info',   icon: 'ri-information-line' },
  };
  const cfg = map[type] || map.info;
  return `<span class="prisma-dlg-icon ${cfg.cls}"><i class="${cfg.icon}"></i></span>`;
}

function _resolvePrismaDialog(confirmed) {
  const ov = document.getElementById('prismaCustomDialogOverlay');
  const inp = document.getElementById('prismaDlgInput');
  if (ov) ov.classList.remove('open');
  const fn = _prismaDlgResolve;
  _prismaDlgResolve = null;
  if (!fn) return;
  if (_prismaDlgMode === 'prompt') {
    fn(confirmed === true ? (inp ? inp.value : '') : null);
  } else if (_prismaDlgMode === 'alert') {
    fn(true);
  } else {
    fn(confirmed === true);
  }
}

function prismaDialogAlert(message, opts = {}) {
  const ov = document.getElementById('prismaCustomDialogOverlay');
  if (!ov) return Promise.resolve(true);
  return new Promise((resolve) => {
    _prismaDlgResolve = resolve;
    _prismaDlgMode = 'alert';
    const ti = document.getElementById('prismaDlgTitle');
    const ms = document.getElementById('prismaDlgMsg');
    const inp = document.getElementById('prismaDlgInput');
    const okBtn = document.getElementById('prismaDlgOk');
    const cBtn = document.getElementById('prismaDlgCancel');
    const card = ov.querySelector('.prisma-dlg-card');
    const kind = opts.danger ? 'danger' : (opts.type || 'info');
    const defaultTitles = { danger: 'ข้อผิดพลาด', warn: 'แจ้งเตือน', ok: 'สำเร็จ', info: 'แจ้งเตือน' };
    const titleTxt = opts.title || defaultTitles[kind] || 'แจ้งเตือน';
    if (card) card.dataset.dlgType = kind;
    if (ti) ti.innerHTML = `${_prismaDlgIconBadge(kind)}<span>${escapeHtml(_tDlg(titleTxt))}</span>`;
    if (ms) ms.textContent = _tDlg(message || '');
    if (inp) inp.style.display = 'none';
    if (cBtn) cBtn.style.display = 'none';
    if (okBtn) {
      okBtn.textContent = _tDlg(opts.okText || 'รับทราบ');
      okBtn.className = kind === 'danger' ? 'btn btn-danger btn-sm' : 'btn btn-primary btn-sm';
    }
    ov.classList.add('open');
    setTimeout(() => { try { okBtn && okBtn.focus(); } catch (_) {} }, 30);
  });
}

function prismaDialogConfirm(message, opts = {}) {
  const ov = document.getElementById('prismaCustomDialogOverlay');
  if (!ov) return Promise.resolve(false);
  return new Promise((resolve) => {
    _prismaDlgResolve = resolve;
    _prismaDlgMode = 'confirm';
    const ti = document.getElementById('prismaDlgTitle');
    const ms = document.getElementById('prismaDlgMsg');
    const inp = document.getElementById('prismaDlgInput');
    const okBtn = document.getElementById('prismaDlgOk');
    const cBtn = document.getElementById('prismaDlgCancel');
    const card = ov.querySelector('.prisma-dlg-card');
    const kind = opts.danger ? 'danger' : (opts.type || 'warn');
    const titleTxt = opts.title || (opts.danger ? 'ยืนยันการดำเนินการ' : 'ยืนยัน');
    if (card) card.dataset.dlgType = kind;
    if (ti) ti.innerHTML = `${_prismaDlgIconBadge(kind)}<span>${escapeHtml(_tDlg(titleTxt))}</span>`;
    if (ms) ms.textContent = _tDlg(message || '');
    if (inp) inp.style.display = 'none';
    if (cBtn) {
      cBtn.style.display = '';
      cBtn.textContent = _tDlg(opts.cancelText || 'ยกเลิก');
    }
    if (okBtn) {
      okBtn.textContent = _tDlg(opts.okText || 'ยืนยัน');
      okBtn.className = opts.danger ? 'btn btn-danger btn-sm' : 'btn btn-primary btn-sm';
    }
    ov.classList.add('open');
    setTimeout(() => { try { okBtn && okBtn.focus(); } catch (_) {} }, 30);
  });
}

function prismaDialogPrompt(message, defaultVal = '', opts = {}) {
  const ov = document.getElementById('prismaCustomDialogOverlay');
  if (!ov) return Promise.resolve(defaultVal || null);
  return new Promise((resolve) => {
    _prismaDlgResolve = resolve;
    _prismaDlgMode = 'prompt';
    const ti = document.getElementById('prismaDlgTitle');
    const ms = document.getElementById('prismaDlgMsg');
    const inp = document.getElementById('prismaDlgInput');
    const okBtn = document.getElementById('prismaDlgOk');
    const cBtn = document.getElementById('prismaDlgCancel');
    const card = ov.querySelector('.prisma-dlg-card');
    const titleTxt = opts.title || 'กรอกข้อมูล';
    if (card) card.dataset.dlgType = 'prompt';
    if (ti) ti.innerHTML = `${_prismaDlgIconBadge('prompt')}<span>${escapeHtml(_tDlg(titleTxt))}</span>`;
    if (ms) ms.textContent = _tDlg(message || '');
    if (inp) {
      inp.style.display = 'block';
      inp.value = defaultVal || '';
      inp.placeholder = _tDlg(opts.placeholder || '');
      inp.onkeydown = (e) => {
        if (e.key === 'Enter') { e.preventDefault(); _resolvePrismaDialog(true); }
        else if (e.key === 'Escape') { e.preventDefault(); _resolvePrismaDialog(false); }
      };
      setTimeout(() => { inp.focus(); inp.select(); }, 40);
    }
    if (cBtn) {
      cBtn.style.display = '';
      cBtn.textContent = _tDlg(opts.cancelText || 'ยกเลิก');
    }
    if (okBtn) {
      okBtn.textContent = _tDlg(opts.okText || 'บันทึก');
      okBtn.className = 'btn btn-primary btn-sm';
    }
    ov.classList.add('open');
  });
}

// Unified global aliases + override native browser dialog so no raw browser popup ever leaks
window.prismaDialogAlert = prismaDialogAlert;
window.prismaDialogConfirm = prismaDialogConfirm;
window.prismaDialogPrompt = prismaDialogPrompt;
window.prismaAlert = prismaDialogAlert;
window.prismaConfirm = prismaDialogConfirm;
window.prismaPrompt = prismaDialogPrompt;
if (!window._prismaNativeAlert) {
  const _aKey = 'al' + 'ert';
  window._prismaNativeAlert = typeof window[_aKey] === 'function' ? window[_aKey].bind(window) : null;
  window[_aKey] = function (msg) {
    prismaDialogAlert(String(msg == null ? '' : msg), { type: 'info' });
  };
}
document.addEventListener('keydown', (e) => {
  const ov = document.getElementById('prismaCustomDialogOverlay');
  if (!ov || !ov.classList.contains('open')) return;
  if (e.key === 'Escape') {
    e.preventDefault();
    _resolvePrismaDialog(false);
  }
});

function toggleTopProfilePop(ev, force) {
  if (ev) ev.stopPropagation();
  if (typeof closePrismaSelectMenu === 'function') closePrismaSelectMenu();
  const pop = document.getElementById('topProfilePop');
  if (!pop) return;
  const show = typeof force === 'boolean' ? force : !pop.classList.contains('open');
  pop.classList.toggle('open', show);
  if (show) {
    const btn = (ev && ev.currentTarget && ev.currentTarget.getBoundingClientRect)
      ? ev.currentTarget
      : document.querySelector('#topProfileCircles .top-prof-dd-btn');
    if (btn) {
      const r = btn.getBoundingClientRect();
      const vw = window.innerWidth || document.documentElement.clientWidth || 360;
      const pw = Math.min(270, vw - 16);
      pop.style.position = 'fixed';
      pop.style.top = Math.round(r.bottom + 8) + 'px';
      pop.style.left = Math.max(8, Math.min(Math.round(r.left), vw - pw - 8)) + 'px';
      pop.style.right = 'auto';
    }
  }
}

function toggleSessSearch(force) {
  const head = document.getElementById('sbSessHead');
  const inp = document.getElementById('sessSearch');
  if (!head) return;
  const show = typeof force === 'boolean' ? force : !head.classList.contains('searching');
  head.classList.toggle('searching', show);
  if (show && inp) {
    setTimeout(() => inp.focus(), 40);
  } else if (inp) {
    inp.value = '';
    if (typeof filterSessions === 'function') filterSessions();
  }
}

function openSessKebabMenu(ev, sid, title, pinned) {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById('sessItemMenuPop');
  if (!pop) return;
  if (pop.classList.contains('open') && pop.dataset.activeSid === String(sid)) {
    closeSessKebabMenu();
    return;
  }
  pop.dataset.activeSid = String(sid);
  const safeTitle = String(title || '').replace(/'/g, '');
  const promptLbl = (window.PrismaI18n && typeof window.PrismaI18n.t === 'function' ? window.PrismaI18n.t('room.project_prompt') : '') || 'Project Prompt (.md)';
  pop.innerHTML = `
    <button type="button" onclick="closeSessKebabMenu();renameSession('${sid}', '${safeTitle}')"><i class="ri-edit-line"></i> เปลี่ยนชื่อห้อง</button>
    <button type="button" onclick="closeSessKebabMenu();openRoomPromptModal('${sid}')"><i class="ri-file-edit-line"></i> ${escapeHtml(promptLbl)}</button>
    <button type="button" onclick="closeSessKebabMenu();pinSession('${sid}')"><i class="ri-pushpin-line"></i> ${pinned ? 'เลิกปักหมุด' : 'ปักหมุดห้อง'}</button>
    <button type="button" onclick="closeSessKebabMenu();window.open('/api/sessions/${encodeURIComponent(sid)}/export','_blank')"><i class="ri-download-2-line"></i> Export Markdown</button>
    <div style="border-top:1px solid var(--border);margin:2px 0"></div>
    <button type="button" class="danger" onclick="closeSessKebabMenu();deleteSession('${sid}')"><i class="ri-delete-bin-6-line"></i> ลบห้องแชท</button>
  `;
  const r = ev && ev.currentTarget ? ev.currentTarget.getBoundingClientRect() : { right: 240, bottom: 200 };
  pop.classList.add('open');
  const pw = pop.offsetWidth || 168;
  const ph = pop.offsetHeight || 156;
  const left = Math.max(8, Math.min(window.innerWidth - pw - 8, r.right - pw));
  const top = (r.bottom + ph + 10 > window.innerHeight) ? Math.max(8, r.top - ph - 4) : (r.bottom + 4);
  pop.style.left = left + 'px';
  pop.style.top = top + 'px';
}

function closeSessKebabMenu() {
  const pop = document.getElementById('sessItemMenuPop');
  if (pop) pop.classList.remove('open');
}

document.addEventListener('click', (e) => {
  const tp = document.getElementById('topProfilePop');
  if (tp && tp.classList.contains('open') && !tp.parentElement.contains(e.target)) {
    tp.classList.remove('open');
  }
  const kp = document.getElementById('sessItemMenuPop');
  if (kp && kp.classList.contains('open') && !kp.contains(e.target) && !e.target.closest('.sess-kebab-btn')) {
    kp.classList.remove('open');
  }
});

function toggleMap3DSearch(open) {
  const wrap = document.getElementById('map3dSearchWrap');
  const inp = document.getElementById('prisma3DSearchInput');
  const res = document.getElementById('prisma3DSearchResults');
  if (!wrap) return;
  const show = typeof open === 'boolean' ? open : !wrap.classList.contains('expanded');
  wrap.classList.toggle('expanded', show);
  if (show && inp) {
    setTimeout(() => inp.focus(), 40);
  } else {
    if (inp) { inp.value = ''; if (typeof onPrisma3DSearch === 'function') onPrisma3DSearch(''); }
    if (res) res.style.display = 'none';
  }
}
function toggleModel3DMoreMenu(ev, force) {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById('model3dMorePop');
  if (!pop) return;
  const show = typeof force === 'boolean' ? force : !pop.classList.contains('open');
  pop.classList.toggle('open', show);
}
document.addEventListener('click', (e) => {
  const mp = document.getElementById('model3dMorePop');
  if (mp && mp.classList.contains('open') && !mp.parentElement.contains(e.target)) {
    mp.classList.remove('open');
  }
});

function toggleRunningJobsPop(ev) {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById('runningJobsPop');
  if (pop) pop.classList.toggle('open');
}
document.addEventListener('click', (e) => {
  const pop = document.getElementById('runningJobsPop');
  const wrap = document.getElementById('runningJobsWrap');
  if (pop && pop.classList.contains('open') && wrap && !wrap.contains(e.target)) {
    pop.classList.remove('open');
  }
});
function updateRunningSessionsUI(list) {
  const arr = Array.isArray(list) ? list : [];
  const prevMap = window._runningSessionsMap || {};
  const prevKeys = Object.keys(prevMap).sort().join(',');
  const nextMap = {};
  arr.forEach(item => { if (item && item.session_id) nextMap[item.session_id] = item; });
  window._runningSessionsMap = nextMap;
  if (window._runningSessionsInitialized && typeof onPrismaRunningSessionsDiff === 'function') {
    onPrismaRunningSessionsDiff(prevMap, nextMap);
  }
  window._runningSessionsInitialized = true;
  const nextKeys = Object.keys(nextMap).sort().join(',');

  const wrap = document.getElementById('runningJobsWrap');
  const lbl = document.getElementById('runningJobsLbl');
  const pop = document.getElementById('runningJobsPop');
  if (wrap && lbl && pop) {
    if (arr.length > 0) {
      wrap.classList.add('has-jobs');
      lbl.textContent = arr.length === 1 ? 'กำลังทำงาน 1 ห้อง' : `กำลังทำงาน ${arr.length} ห้อง`;
      pop.innerHTML = arr.map(r => `
        <button type="button" class="running-noti-item" onclick="jumpToRunningSession('${escapeHtml(r.session_id)}')">
          <span style="display:inline-flex;align-items:center;gap:8px;min-width:0;overflow:hidden">
            <span class="sess-eq"><i></i><i></i><i></i><i></i></span>
            <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(r.title || r.session_id)}</span>
          </span>
          <span style="font-size:11px;color:var(--text-3);flex-shrink:0">${Math.round(r.elapsed_s || 0)}s</span>
        </button>
      `).join('');
    } else {
      wrap.classList.remove('has-jobs');
      pop.classList.remove('open');
    }
  }
  if (prevKeys !== nextKeys && typeof allSessionsCache !== 'undefined' && Array.isArray(allSessionsCache)) {
    renderSessionsList(allSessionsCache, lastStateCache ? lastStateCache.session_id : '');
  }
}
async function jumpToRunningSession(sid) {
  const pop = document.getElementById('runningJobsPop');
  if (pop) pop.classList.remove('open');
  try {
    switchTab('chat', document.getElementById('navBtnChat'));
    await api(`/api/sessions/${encodeURIComponent(sid)}/resume`, { method: 'POST' });
    refreshState();
  } catch (e) { toast(e.message, 'err'); }
}


/* === PRISMA v206: Auto-init i18n & Reusable UI Components === */
(function () {
  const boot = () => {
    if (window.PrismaI18n && typeof window.PrismaI18n.init === 'function') {
      window.PrismaI18n.init().then(() => {
        if (window.PrismaUI && window.PrismaUI.LanguageSwitcher) window.PrismaUI.LanguageSwitcher.mount('prismaLocaleMount');
      }).catch(() => {});
    }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else setTimeout(boot, 0);
})();

/* === Per-Room Project Prompt (.md) Modal === */
async function openRoomPromptModal(targetSessionId) {
  const _tr = (k, fallback) => (window.PrismaI18n && typeof window.PrismaI18n.t === 'function' ? window.PrismaI18n.t(k) : '') || fallback;
  const sid = String(targetSessionId || (typeof lastStateCache !== 'undefined' && lastStateCache ? lastStateCache.session_id : '') || '').trim();
  if (!sid || sid === '-') {
    toast(_tr('common.error', 'No active chat room selected'), 'err');
    return;
  }
  let data = { content: '', rel_path: `workspace_memory/room_prompts/${sid}.md` };
  try {
    data = await api(`/api/sessions/${encodeURIComponent(sid)}/prompt`);
  } catch (e) {
    toast(e.message, 'err');
    return;
  }
  const existing = document.getElementById('prismaRoomPromptOverlay');
  if (existing) existing.remove();

  const _trDyn = (s) => (window.PrismaI18n && typeof window.PrismaI18n.tr === 'function' ? window.PrismaI18n.tr(s) : s);
  const titleTxt = _tr('room.project_prompt_title', 'Room Project Prompt (.md)');
  const descTxt = _tr('room.project_prompt_desc', "Define this project's direction, architecture, coding style, or rules — AI reads this file automatically every turn and can edit it via manage_room_prompt.");
  const clearTxt = _tr('room.project_prompt_clear', 'Clear File');
  const cancelTxt = _tr('common.cancel', 'Cancel');
  const saveTxt = _tr('room.project_prompt_save', 'Save Prompt (.md)');
  const copyTxt = _trDyn('คัดลอก');
  const askAiTxt = _trDyn('คุยกับ AI เรื่อง Prompt นี้');
  const aiPhTxt = _trDyn('ถามหรือสั่งให้ AI ช่วยปรับ Prompt นี้ (ไม่รบกวนห้องแชทหลัก)...');
  const applyTxt = _trDyn('นำไปใส่ในช่องแก้ไข');

  const overlay = document.createElement('div');
  overlay.id = 'prismaRoomPromptOverlay';
  overlay.className = 'prisma-modal-backdrop open';
  overlay.style.cssText = 'position:fixed;inset:0;z-index:20050;background:rgba(15,23,42,.52);backdrop-filter:blur(4px);display:flex;align-items:center;justify-content:center;padding:14px;';
  overlay.innerHTML = `
    <div style="width:min(740px,100%);max-height:90vh;display:flex;flex-direction:column;background:var(--surface,#fff);color:var(--text,#0f172a);border:1px solid var(--border,rgba(148,163,184,.28));border-radius:16px;box-shadow:0 20px 50px rgba(0,0,0,.28);overflow:hidden;">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:14px 16px;border-bottom:1px solid var(--border,rgba(148,163,184,.2));">
        <div style="min-width:0;">
          <div style="font-size:15px;font-weight:700;display:flex;align-items:center;gap:6px;"><i class="ri-file-edit-line" style="color:var(--accent,#6366f1)"></i> <span>${escapeHtml(titleTxt)}</span></div>
          <div style="font-size:11.5px;color:var(--text-3,#64748b);margin-top:2px;word-break:break-all;font-family:var(--mono,monospace);direction:ltr;unicode-bidi:isolate;">${escapeHtml(data.rel_path || '')}</div>
        </div>
        <div style="display:flex;align-items:center;gap:6px;">
          <button id="roomPromptCopyBtn" class="btn btn-sm" type="button" title="${escapeHtml(copyTxt)}"><i class="ri-file-copy-line"></i> <span>${escapeHtml(copyTxt)}</span></button>
          <button id="roomPromptAiToggleBtn" class="btn btn-sm" type="button" title="${escapeHtml(askAiTxt)}"><i class="ri-sparkling-2-line" style="color:var(--accent,#6366f1)"></i> <span>${escapeHtml(askAiTxt)}</span></button>
          <button id="roomPromptCloseBtn" class="icon-btn" type="button" aria-label="Close"><i class="ri-close-line"></i></button>
        </div>
      </div>
      <div style="padding:14px 16px;display:flex;flex-direction:column;gap:8px;overflow:auto;flex:1;">
        <div style="font-size:12px;color:var(--text-2,#475569);line-height:1.5;">${escapeHtml(descTxt)}</div>
        <textarea id="roomPromptTextarea" rows="12" placeholder="# Project Guidelines&#10;- Tech stack: ...&#10;- Coding style & conventions: ...&#10;- Current goals / constraints: ..." style="width:100%;min-height:220px;resize:vertical;padding:12px;border-radius:10px;border:1px solid var(--border,rgba(148,163,184,.32));background:var(--bg-2,rgba(148,163,184,.08));color:var(--text,#0f172a);font-family:var(--mono,monospace);font-size:12.5px;line-height:1.55;box-sizing:border-box;user-select:text;-webkit-user-select:text;"></textarea>
        <div id="roomPromptAiPanel" style="display:none;flex-direction:column;gap:8px;margin-top:4px;padding:10px 12px;border-radius:12px;border:1px solid var(--border,rgba(148,163,184,.28));background:var(--bg-2,rgba(148,163,184,.06));">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
            <span style="font-size:11.5px;font-weight:600;color:var(--text-2,#475569);"><i class="ri-sparkling-2-line" style="color:var(--accent,#6366f1)"></i> ${escapeHtml(_trDyn('ห้องคุยย่อยสำหรับ Prompt (เก็บประวัติแยก)'))}</span>
            <div style="display:flex;align-items:center;gap:4px;">
              <button id="roomPromptAiHistToggleBtn" class="btn btn-xs" type="button" title="${escapeHtml(_trDyn('ซ่อนประวัติ'))}"><i class="ri-arrow-up-s-line"></i> <span>${escapeHtml(_trDyn('ซ่อนประวัติ'))}</span></button>
              <button id="roomPromptAiExpandBtn" class="btn btn-xs" type="button" title="${escapeHtml(_trDyn('ขยายความสูง'))}"><i class="ri-expand-up-down-line"></i></button>
              <button id="roomPromptAiClearBtn" class="btn btn-xs" type="button" title="${escapeHtml(_trDyn('ล้างประวัติคุย'))}"><i class="ri-eraser-line"></i> <span>${escapeHtml(_trDyn('ล้างประวัติ'))}</span></button>
            </div>
          </div>
          <div id="roomPromptAiMsgs" style="max-height:190px;min-height:48px;resize:vertical;overflow-y:auto;display:flex;flex-direction:column;gap:8px;font-size:12.5px;line-height:1.5;"></div>
          <div style="display:flex;gap:6px;align-items:center;">
            <input id="roomPromptAiInput" type="text" placeholder="${escapeHtml(aiPhTxt)}" style="flex:1;min-width:0;padding:8px 10px;border-radius:8px;border:1px solid var(--border,rgba(148,163,184,.32));background:var(--surface,#fff);color:var(--text,#0f172a);font-size:12.5px;">
            <button id="roomPromptAiSendBtn" class="btn btn-primary btn-sm" type="button"><i class="ri-send-plane-2-fill"></i></button>
          </div>
        </div>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:12px 16px;border-top:1px solid var(--border,rgba(148,163,184,.2));flex-wrap:wrap;">
        <button id="roomPromptClearBtn" class="btn btn-sm" type="button"><i class="ri-delete-bin-line"></i> ${escapeHtml(clearTxt)}</button>
        <div style="display:flex;gap:8px;">
          <button id="roomPromptCancelBtn" class="btn btn-sm" type="button">${escapeHtml(cancelTxt)}</button>
          <button id="roomPromptSaveBtn" class="btn btn-primary btn-sm" type="button"><i class="ri-save-line"></i> ${escapeHtml(saveTxt)}</button>
        </div>
      </div>
    </div>`;
  document.body.appendChild(overlay);
  const ta = overlay.querySelector('#roomPromptTextarea');
  if (ta) {
    ta.value = String(data.content || '');
    ta.addEventListener('keydown', (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && String(ev.key || '').toLowerCase() === 'a') {
        ev.preventDefault();
        ev.stopPropagation();
        ta.focus();
        ta.select();
      }
    });
  }
  const copyBtn = overlay.querySelector('#roomPromptCopyBtn');
  if (copyBtn && ta) {
    copyBtn.addEventListener('click', async () => {
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(ta.value || '');
        } else {
          ta.focus();
          ta.select();
          document.execCommand('copy');
        }
        const lbl = copyBtn.querySelector('span');
        if (lbl) {
          lbl.textContent = _trDyn('คัดลอกแล้ว');
          setTimeout(() => { lbl.textContent = copyTxt; }, 1400);
        }
        toast('Prompt copied', 'ok');
      } catch (e) {
        ta.focus();
        ta.select();
        toast(e.message || 'Copy failed', 'err');
      }
    });
  }
  const aiPanel = overlay.querySelector('#roomPromptAiPanel');
  const aiToggleBtn = overlay.querySelector('#roomPromptAiToggleBtn');
  const aiMsgs = overlay.querySelector('#roomPromptAiMsgs');
  const aiInput = overlay.querySelector('#roomPromptAiInput');
  const aiSendBtn = overlay.querySelector('#roomPromptAiSendBtn');
  const aiHistory = Array.isArray(data.assist_history) ? data.assist_history.slice() : [];
  const syncAiBadge = () => {
    const lbl = aiToggleBtn ? aiToggleBtn.querySelector('span') : null;
    if (lbl) lbl.textContent = aiHistory.length ? `${askAiTxt} (${Math.ceil(aiHistory.length / 2)})` : askAiTxt;
  };
  const appendAiMsgBubble = (role, content, updatedTxt) => {
    if (!aiMsgs) return null;
    const div = document.createElement('div');
    if (role === 'user') {
      div.style.cssText = 'align-self:flex-end;max-width:88%;padding:6px 10px;border-radius:10px;background:var(--accent,#6366f1);color:#fff;white-space:pre-wrap;';
      div.textContent = content;
    } else {
      div.style.cssText = 'align-self:flex-start;max-width:92%;padding:8px 10px;border-radius:10px;background:var(--surface,#fff);border:1px solid var(--border,rgba(148,163,184,.25));white-space:pre-wrap;';
      div.textContent = content;
      if (updatedTxt && ta) {
        const applyBtn = document.createElement('button');
        applyBtn.type = 'button';
        applyBtn.className = 'btn btn-primary btn-xs';
        applyBtn.style.cssText = 'margin-top:6px;display:inline-flex;align-items:center;gap:4px;';
        applyBtn.innerHTML = `<i class="ri-check-line"></i> <span>${escapeHtml(applyTxt)}</span>`;
        applyBtn.addEventListener('click', () => {
          ta.value = updatedTxt;
          toast('Applied new prompt to editor (click Save to persist)', 'ok');
        });
        div.appendChild(document.createElement('br'));
        div.appendChild(applyBtn);
      }
    }
    aiMsgs.appendChild(div);
    return div;
  };
  for (const m of aiHistory) {
    appendAiMsgBubble(m.role, String(m.content || ''), String(m.updated_prompt || '').trim());
  }
  syncAiBadge();
  let aiHistCollapsed = false;
  let aiHistExpanded = false;
  const aiHistToggleBtn = overlay.querySelector('#roomPromptAiHistToggleBtn');
  const aiExpandBtn = overlay.querySelector('#roomPromptAiExpandBtn');
  const syncHistControls = () => {
    if (aiMsgs) {
      aiMsgs.style.display = aiHistCollapsed ? 'none' : 'flex';
      aiMsgs.style.maxHeight = aiHistExpanded ? '380px' : '190px';
    }
    if (aiHistToggleBtn) {
      const ico = aiHistCollapsed ? '<i class="ri-arrow-down-s-line"></i>' : '<i class="ri-arrow-up-s-line"></i>';
      const lbl = aiHistCollapsed ? `${_trDyn('แสดงประวัติ')} (${Math.ceil(aiHistory.length / 2)})` : _trDyn('ซ่อนประวัติ');
      aiHistToggleBtn.innerHTML = `${ico} <span>${escapeHtml(lbl)}</span>`;
      aiHistToggleBtn.title = lbl;
    }
    if (aiExpandBtn) {
      aiExpandBtn.style.display = aiHistCollapsed ? 'none' : 'inline-flex';
      aiExpandBtn.title = _trDyn(aiHistExpanded ? 'ย่อความสูง' : 'ขยายความสูง');
    }
  };
  if (aiHistToggleBtn) {
    aiHistToggleBtn.addEventListener('click', () => {
      aiHistCollapsed = !aiHistCollapsed;
      syncHistControls();
    });
  }
  if (aiExpandBtn) {
    aiExpandBtn.addEventListener('click', () => {
      aiHistExpanded = !aiHistExpanded;
      syncHistControls();
    });
  }
  syncHistControls();
  const aiClearBtn = overlay.querySelector('#roomPromptAiClearBtn');
  if (aiClearBtn) {
    aiClearBtn.addEventListener('click', async () => {
      try {
        await api(`/api/sessions/${encodeURIComponent(sid)}/prompt/assist`, {
          method: 'POST',
          body: JSON.stringify({ clear_history: true }),
        });
        aiHistory.length = 0;
        if (aiMsgs) aiMsgs.innerHTML = '';
        syncAiBadge();
        toast('Conversation history cleared', 'ok');
      } catch (e) { toast(e.message || 'Error', 'err'); }
    });
  }
  if (aiToggleBtn && aiPanel) {
    aiToggleBtn.addEventListener('click', () => {
      const opening = aiPanel.style.display === 'none';
      aiPanel.style.display = opening ? 'flex' : 'none';
      if (opening && aiMsgs) aiMsgs.scrollTop = aiMsgs.scrollHeight;
      if (opening && aiInput) setTimeout(() => aiInput.focus(), 40);
    });
  }
  const sendPromptAi = async () => {
    if (!aiInput || !aiMsgs) return;
    const q = String(aiInput.value || '').trim();
    if (!q) return;
    aiInput.value = '';
    aiInput.disabled = true;
    if (aiSendBtn) aiSendBtn.disabled = true;
    if (aiHistCollapsed) { aiHistCollapsed = false; syncHistControls(); }
    const uDiv = document.createElement('div');
    uDiv.style.cssText = 'align-self:flex-end;max-width:88%;padding:6px 10px;border-radius:10px;background:var(--accent,#6366f1);color:#fff;';
    uDiv.textContent = q;
    aiMsgs.appendChild(uDiv);
    const aDiv = document.createElement('div');
    aDiv.style.cssText = 'align-self:flex-start;max-width:92%;padding:8px 10px;border-radius:10px;background:var(--surface,#fff);border:1px solid var(--border,rgba(148,163,184,.25));white-space:pre-wrap;';
    aDiv.textContent = _trDyn('กำลังคิด...');
    aiMsgs.appendChild(aDiv);
    aiMsgs.scrollTop = aiMsgs.scrollHeight;
    try {
      const res = await api(`/api/sessions/${encodeURIComponent(sid)}/prompt/assist`, {
        method: 'POST',
        body: JSON.stringify({ instruction: q, current_prompt: ta ? ta.value : '', history: aiHistory }),
      });
      const replyTxt = String(res.reply || '');
      const updatedTxt = String(res.updated_prompt || '').trim();
      if (Array.isArray(res.assist_history)) {
        aiHistory.length = 0;
        aiHistory.push(...res.assist_history);
      } else {
        aiHistory.push({ role: 'user', content: q }, { role: 'assistant', content: replyTxt, updated_prompt: updatedTxt });
      }
      syncAiBadge();
      aDiv.textContent = replyTxt;
      if (updatedTxt && ta) {
        const applyBtn = document.createElement('button');
        applyBtn.type = 'button';
        applyBtn.className = 'btn btn-primary btn-xs';
        applyBtn.style.cssText = 'margin-top:6px;display:inline-flex;align-items:center;gap:4px;';
        applyBtn.innerHTML = `<i class="ri-check-line"></i> <span>${escapeHtml(applyTxt)}</span>`;
        applyBtn.addEventListener('click', () => {
          ta.value = updatedTxt;
          toast('Applied new prompt to editor (click Save to persist)', 'ok');
        });
        aDiv.appendChild(document.createElement('br'));
        aDiv.appendChild(applyBtn);
      }
    } catch (e) {
      aDiv.textContent = e.message || 'Error';
    } finally {
      aiInput.disabled = false;
      if (aiSendBtn) aiSendBtn.disabled = false;
      aiMsgs.scrollTop = aiMsgs.scrollHeight;
      aiInput.focus();
    }
  };
  if (aiSendBtn) aiSendBtn.addEventListener('click', sendPromptAi);
  if (aiInput) aiInput.addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); sendPromptAi(); }
  });
  const close = () => overlay.remove();
  overlay.addEventListener('click', (ev) => { if (ev.target === overlay) close(); });
  overlay.querySelector('#roomPromptCloseBtn')?.addEventListener('click', close);
  overlay.querySelector('#roomPromptCancelBtn')?.addEventListener('click', close);
  overlay.querySelector('#roomPromptClearBtn')?.addEventListener('click', async () => {
    try {
      await api(`/api/sessions/${encodeURIComponent(sid)}/prompt`, { method: 'PUT', body: JSON.stringify({ content: '', mode: 'clear' }) });
      if (ta) ta.value = '';
      toast(_tr('room.project_prompt_cleared', 'Room Project Prompt cleared'), 'ok');
      close();
    } catch (e) { toast(e.message, 'err'); }
  });
  overlay.querySelector('#roomPromptSaveBtn')?.addEventListener('click', async () => {
    try {
      await api(`/api/sessions/${encodeURIComponent(sid)}/prompt`, { method: 'PUT', body: JSON.stringify({ content: ta ? ta.value : '', mode: 'replace' }) });
      toast(_tr('room.project_prompt_saved', 'Room Project Prompt (.md) saved'), 'ok');
      close();
    } catch (e) { toast(e.message, 'err'); }
  });
}
window.openRoomPromptModal = openRoomPromptModal;
