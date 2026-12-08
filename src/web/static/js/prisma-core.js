let pendingAttachments = [];
let profilesCache = [];
let allSessionsCache = [];
let lastStateCache = null;
let queuePaused = false;
let isSending = false;
let execPollTimer = null;
let execPaused = false;

const _toastRecentMap = new Map();
function _cleanApiErrorText(raw, status = 0, url = '') {
  const s = String(raw || '').trim();
  if (!s) return status ? `เชื่อมต่อเซิร์ฟเวอร์ไม่สำเร็จ (HTTP ${status})` : 'เกิดข้อผิดพลาดในการเชื่อมต่อ';
  const ngMatch = s.match(/ERR_NGROK_(\d+)/i);
  if (ngMatch) {
    const code = 'ERR_NGROK_' + ngMatch[1];
    if (ngMatch[1] === '725') {
      return `ngrok เกินโควตาแบนด์วิดท์รายเดือน (${code}) — แนะนำสลับใช้ Cloudflare Tunnel หรือตรวจสอบบัญชี ngrok`;
    }
    if (ngMatch[1] === '334') {
      return `โดเมน ngrok ชนกับโปรเซสอื่น (${code}) — เปิดตั้งค่า Tunnel แล้วกดรีสตาร์ทหรือหยุดตัวเก่า`;
    }
    return `เชื่อมต่อผ่าน ngrok ไม่สำเร็จ (${code}) — ตรวจสอบสถานะ Tunnel ในเมนูตั้งค่า`;
  }
  const looksHtml = /<!doctype|<html|<head|<body|<link\s+rel|<script\b/i.test(s);
  if (looksHtml) {
    const stripped = s
      .replace(/<script[\s\S]*?<\/script>/gi, ' ')
      .replace(/<style[\s\S]*?<\/style>/gi, ' ')
      .replace(/<[^>]+>/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
    const shortMsg = stripped.slice(0, 130);
    return status
      ? `เชื่อมต่อเซิร์ฟเวอร์ไม่สำเร็จ (HTTP ${status})${shortMsg ? ' — ' + shortMsg : ''}`
      : (shortMsg || 'ได้รับข้อความผิดพลาดรูปแบบ HTML จาก Proxy/เซิร์ฟเวอร์');
  }
  const friendly = (window.PrismaUX && typeof window.PrismaUX.humanizeError === 'function')
    ? window.PrismaUX.humanizeError(s, status)
    : s;
  return friendly.length > 220 ? friendly.slice(0, 217) + '...' : friendly;
}

function _isImportantPrismaToast(cleanMsg, kind, opts) {
  if (opts && opts.important === true) return true;
  if (kind === 'err' || kind === 'warn') return true;
  const txt = String(cleanMsg || '').trim();
  if (!txt) return false;
  // Suppress routine visual-change chatter (user already sees it happen on screen)
  const routineNoiseRe = /เปิดห้องแชท|สร้างห้อง|สลับไปใช้โปรไฟล์|สลับธีม|เปลี่ยนสไตล์ภาพเสียง|โหมดลำโพง|ปรับเสียงระดับปกติ|เปิดโหมดคุยเสียง|Hot-Reload|เชื่อมต่อ.*แล้ว|เปิดห้อง Session/i;
  if (routineNoiseRe.test(txt) && !/อินเทอร์เน็ตกลับมาแล้ว/i.test(txt)) return false;
  // Keep meaningful confirmations, background AI completion, and exit guard
  const importantRe = /บันทึก|อัปเดต|คัดลอก|ดาวน์โหลด|ส่งออก|นำเข้า|ลบ|ล้าง|พื้นหลัง|เบื้องหลัง|ทำงานเสร็จ|ประมวลผล|เชื่อมต่ออินเทอร์เน็ตกลับมาแล้ว|ปัดกลับอีกครั้งเพื่อออกจากแอป|saved|updated|copied|deleted|completed|finished|background/i;
  return importantRe.test(txt);
}

function toast(msg, kind = 'info', opts = null) {
  if (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') msg = window.PrismaI18n.translateText(msg);
  const wrap = document.getElementById('toastWrap');
  if (!wrap) return;
  kind = kind === 'success' ? 'ok' : (kind === 'error' ? 'err' : (kind === 'warning' ? 'warn' : (kind || 'info')));
  const cleanMsg = _cleanApiErrorText(msg);
  if (kind !== 'err' && localStorage.getItem('prisma_quiet_toasts') === '1') return;
  if (!_isImportantPrismaToast(cleanMsg, kind, opts)) return;
  const now = Date.now();
  const prevTs = _toastRecentMap.get(cleanMsg) || 0;
  if (now - prevTs < 4000) return;
  _toastRecentMap.set(cleanMsg, now);
  if (_toastRecentMap.size > 40) {
    for (const [k, ts] of _toastRecentMap.entries()) {
      if (now - ts > 10000) _toastRecentMap.delete(k);
    }
  }
  while (wrap.children.length >= 1) {
    wrap.firstElementChild.remove();
  }
  const iconMap = {
    ok: 'ri-checkbox-circle-fill',
    err: 'ri-error-warning-fill',
    warn: 'ri-alert-fill',
    info: 'ri-information-fill',
  };
  const iconCls = iconMap[kind] || iconMap.info;
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.setAttribute('role', kind === 'err' ? 'alert' : 'status');
  const ic = document.createElement('i');
  ic.className = 'toast-icon ' + iconCls;
  ic.setAttribute('aria-hidden', 'true');
  const sp = document.createElement('span');
  sp.className = 'toast-text';
  sp.textContent = cleanMsg;
  el.appendChild(ic);
  el.appendChild(sp);
  el.title = 'คลิกเพื่อปิด';
  el.onclick = () => el.remove();
  wrap.appendChild(el);
  const ttlMs = (kind === 'err') ? 3200 : 1800;
  setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 200); }, ttlMs);
}

const PRISMA_THEME_PRESETS = [
  { id: 'light',   polarity: 'light', name: 'Pure Light',    desc: 'ขาวสะอาด สบายตา',       bg: '#f4f6fa', card: '#ffffff', accent: '#6366f1', text: '#0f172a' },
  { id: 'paper',   polarity: 'light', name: 'Warm Paper',    desc: 'กระดาษครีมอุ่น อ่านนาน', bg: '#f6f2e9', card: '#fffdf8', accent: '#b45309', text: '#2c2418' },
  { id: 'sky',     polarity: 'light', name: 'Sky Breeze',    desc: 'ฟ้าใส โปร่งสบาย',        bg: '#eef6ff', card: '#ffffff', accent: '#0284c7', text: '#0f2440' },
  { id: 'dark',    polarity: 'dark',  name: 'Obsidian Dark', desc: 'มืดมาตรฐาน คมชัด',      bg: '#0b0e14', card: '#141923', accent: '#818cf8', text: '#f1f5f9' },
  { id: 'ocean',   polarity: 'dark',  name: 'Deep Ocean',    desc: 'น้ำเงินเข้ม ฟ้าคราม',     bg: '#071324', card: '#0f2442', accent: '#38bdf8', text: '#e6f2ff' },
  { id: 'emerald', polarity: 'dark',  name: 'Emerald Night', desc: 'เขียวมรกต สุขุม',         bg: '#061512', card: '#0e2922', accent: '#10b981', text: '#e6faf4' },
  { id: 'rose',    polarity: 'dark',  name: 'Rose Velvet',   desc: 'ม่วงกุหลาบ หรูหรา',      bg: '#160c15', card: '#2a1729', accent: '#f43f5e', text: '#fdf2f8' },
  { id: 'cyber',   polarity: 'dark',  name: 'Cyber Neon',    desc: 'นีออนม่วง-ฟ้า ไซเบอร์',  bg: '#08080f', card: '#141428', accent: '#a855f7', text: '#f3f0ff' }
];

function applyThemePreset(presetId, showToast) {
  const id = String(presetId || 'dark').trim();
  const preset = PRISMA_THEME_PRESETS.find(p => p.id === id) || (id === 'light' ? PRISMA_THEME_PRESETS[0] : PRISMA_THEME_PRESETS[3]);
  document.documentElement.setAttribute('data-theme', preset.polarity);
  if (preset.id === 'light' || preset.id === 'dark') {
    document.documentElement.removeAttribute('data-theme-preset');
  } else {
    document.documentElement.setAttribute('data-theme-preset', preset.id);
  }
  try {
    localStorage.setItem('zbb_theme', preset.polarity);
    localStorage.setItem('zbb_theme_preset', preset.id);
  } catch (_) {}
  if (typeof hydrateMermaidDiagrams === 'function') setTimeout(() => hydrateMermaidDiagrams(true), 60);
  renderThemePickerCards();
  if (showToast && typeof toast === 'function') {
    const _tr = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? window.PrismaI18n.translateText(s) : s;
    toast(_tr('Theme switched to: ') + preset.name, 'ok');
  }
}

function renderThemePickerCards() {
  const grid = document.getElementById('prismaThemeGrid');
  if (!grid) return;
  const activeId = (localStorage.getItem('zbb_theme_preset') || document.documentElement.getAttribute('data-theme-preset') || document.documentElement.getAttribute('data-theme') || 'dark');
  const _tr = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? window.PrismaI18n.translateText(s) : s;
  grid.innerHTML = PRISMA_THEME_PRESETS.map(p => {
    const isAct = p.id === activeId;
    return `<button type="button" class="prisma-theme-card ${isAct ? 'active' : ''}" onclick="applyThemePreset('${p.id}', true)">
      <div class="prisma-theme-swatch" style="background:${p.bg};color:${p.text}">
        <span style="display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:700">
          <span style="width:12px;height:12px;border-radius:50%;background:${p.accent};display:inline-block"></span>
          ${p.polarity === 'light' ? '☀' : '🌙'}
        </span>
        <span style="width:22px;height:14px;border-radius:4px;background:${p.card};border:1px solid rgba(128,128,128,0.28)"></span>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:6px">
        <strong style="font-size:12.5px">${p.name}</strong>
        ${isAct ? '<span style="font-size:11px;color:var(--accent);font-weight:700">✓</span>' : ''}
      </div>
      <span style="font-size:11px;color:var(--text-3);line-height:1.35">${escapeHtml(_tr(p.desc))}</span>
    </button>`;
  }).join('');
}

function openThemeModal() {
  let modal = document.getElementById('prismaThemeModal');
  const _tr = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? window.PrismaI18n.translateText(s) : s;
  if (!modal) {
    modal = document.createElement('div');
    modal.id = 'prismaThemeModal';
    modal.className = 'cmd-palette-overlay';
    modal.style.zIndex = '9999';
    modal.style.alignItems = 'center';
    modal.style.justifyContent = 'center';
    modal.style.padding = '16px';
    modal.onclick = (e) => { if (e.target === modal) closeThemeModal(); };
    modal.innerHTML = `
      <div class="cmd-palette-box" style="max-width:740px;width:94vw;max-height:88vh;overflow-y:auto;padding:18px 20px;border-radius:16px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:6px">
          <div style="font-size:15px;font-weight:700;color:var(--text)" id="prismaThemeModalTitle">🎨 ${_tr('เลือกธีมสี (Theme Presets)')}</div>
          <div style="display:flex;align-items:center;gap:6px">
            <button type="button" class="btn btn-secondary" style="padding:5px 10px;font-size:11.5px" onclick="toggleTheme()"><i class="ri-contrast-2-line"></i> <span id="prismaThemeToggleLbl">${escapeHtml(_tr('สลับสว่าง/มืด'))}</span></button>
            <button type="button" class="btn btn-ghost" style="padding:4px 9px;font-size:14px" onclick="closeThemeModal()" aria-label="Close">✕</button>
          </div>
        </div>
        <div style="font-size:12px;color:var(--text-3);margin-bottom:10px" id="prismaThemeModalDesc">${_tr('คลิกเลือกโทนสีที่ต้องการ ระบบจะเปลี่ยนทันทีและจำค่าไว้ให้อัตโนมัติ')}</div>
        <div id="prismaThemeGrid" class="prisma-theme-grid"></div>
        <div style="margin-top:18px;padding-top:14px;border-top:1px solid var(--border)">
          <div style="font-size:14.5px;font-weight:700;color:var(--text);margin-bottom:4px" id="prismaLoaderModalTitle">✨ ${_tr('ไอคอนโหลดปริซึม (10 สไตล์ลายเส้น)')}</div>
          <div style="font-size:12px;color:var(--text-3);margin-bottom:10px" id="prismaLoaderModalDesc">${_tr('เลือกแอนิเมชันปริซึมแบบวาดเส้น SVG ล้วน (หมุน, เด้ง, วงรุ้ง, แตกผลึก, เลเซอร์ ฯลฯ)')}</div>
          <div id="prismaLoaderGrid" class="prisma-loader-grid"></div>
        </div>
      </div>`;
    document.body.appendChild(modal);
  } else {
    const tEl = document.getElementById('prismaThemeModalTitle');
    const dEl = document.getElementById('prismaThemeModalDesc');
    if (tEl) tEl.textContent = '🎨 ' + _tr('เลือกธีมสี (Theme Presets)');
    if (dEl) dEl.textContent = _tr('คลิกเลือกโทนสีที่ต้องการ ระบบจะเปลี่ยนทันทีและจำค่าไว้ให้อัตโนมัติ');
    const bEl = document.getElementById('prismaThemeToggleLbl');
    if (bEl) bEl.textContent = _tr('สลับสว่าง/มืด');
    const ltEl = document.getElementById('prismaLoaderModalTitle');
    const ldEl = document.getElementById('prismaLoaderModalDesc');
    if (ltEl) ltEl.textContent = '✨ ' + _tr('ไอคอนโหลดปริซึม (10 สไตล์ลายเส้น)');
    if (ldEl) ldEl.textContent = _tr('เลือกแอนิเมชันปริซึมแบบวาดเส้น SVG ล้วน (หมุน, เด้ง, วงรุ้ง, แตกผลึก, เลเซอร์ ฯลฯ)');
  }
  renderThemePickerCards();
  if (typeof renderPrismLoaderPicker === 'function') renderPrismLoaderPicker();
  modal.classList.add('open');
  modal.style.display = 'flex';
}

function closeThemeModal() {
  const modal = document.getElementById('prismaThemeModal');
  if (modal) {
    modal.classList.remove('open');
    modal.style.display = 'none';
  }
}

function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') || 'dark';
  const next = cur === 'dark' ? 'light' : 'dark';
  applyThemePreset(next, true);
}
let auditLogsCache = [];
async function loadSystemLogs() {
  try {
    const data = await api('/api/logs/full');
    auditLogsCache = (data.audit || []).slice().reverse();
    renderAuditTable();
    const _trLog = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') ? window.PrismaI18n.translateText(s) : s;
    const _execVal = data.execution || '(ยังไม่มี Execution Log)';
    const _verVal = data.verification || '(ยังไม่มี Verification Log)';
    document.getElementById('sysExecLogPre').textContent = _trLog(_execVal);
    document.getElementById('sysVerifyLogPre').textContent = _trLog(_verVal);
  } catch (e) { toast(e.message, 'err'); }
}
function renderAuditTable() {
  const q = ((document.getElementById('logSearchInput') || {}).value || '').trim().toLowerCase();
  const rows = auditLogsCache.filter(r => !q || JSON.stringify(r).toLowerCase().includes(q));
  document.getElementById('sysAuditTable').innerHTML = rows.length
    ? '<table><tr><th>Time</th><th>Type</th><th>Actor</th><th>Summary</th></tr>' +
      rows.map(r => `<tr><td style="font-family:var(--font-mono);font-size:11px;color:var(--text-3)">${escapeHtml((r.ts||'').slice(11,19))}</td><td><span class="badge in_review">${escapeHtml(r.type)}</span></td><td><code>${escapeHtml(r.actor)}</code></td><td style="color:var(--text-2)">${escapeHtml(r.summary)}</td></tr>`).join('') + '</table>'
    : '<div style="color:var(--text-3);padding:14px;text-align:center">ไม่พบรายการ Log</div>';
}
function toggleToolCards(show) {
  const checked = !!show;
  localStorage.setItem('zbb_show_tools', checked ? '1' : '0');
  document.body.classList.toggle('hide-tool-cards', !checked);
  const el = document.getElementById('showToolCards');
  if (el && el.checked !== checked) el.checked = checked;
}
(function initToolCardPref() {
  const saved = localStorage.getItem('zbb_show_tools');
  const show = saved === null ? true : (saved === '1');
  toggleToolCards(show);
})();
(function initTheme() {
  const savedPreset = localStorage.getItem('zbb_theme_preset');
  const saved = savedPreset || localStorage.getItem('zbb_theme') || 'dark';
  applyThemePreset(saved, false);
})();

function toggleDrawer() {
  const sb = document.querySelector('.sidebar');
  if (sb && window.innerWidth <= 860) sb.classList.remove('open');
  document.getElementById('rightDrawer').classList.toggle('open');
  syncMobileBackdrop();
}

async function loadDrawerRawLogs() {
  const pre = document.getElementById('drawerRawLogPre');
  if (!pre) return;
  try {
    const data = await api('/api/logs/full');
    const execTxt = String(data.execution || '').trim();
    const auditRows = (data.audit || []).slice(-12).reverse().map(r => `[${(r.ts||'').slice(11,19)}] [${r.type}] ${r.actor}: ${r.summary}`).join('\n');
    const combined = (execTxt ? execTxt.split('\n').slice(-40).join('\n') : '(ยังไม่มี Execution Log)') + (auditRows ? '\n\n--- AUDIT ---\n' + auditRows : '');
    pre.textContent = combined;
  } catch (e) { pre.textContent = 'โหลด Log ไม่สำเร็จ: ' + e.message; }
}
function openFullSystemLogs() {
  if (typeof openSettingsModal === 'function') openSettingsModal('update');
  setTimeout(() => {
    const det = document.querySelector('#sm-pane-update details:last-of-type');
    if (det) { det.open = true; if (typeof loadSystemLogs === 'function') loadSystemLogs(); }
  }, 80);
}
function switchDrawer(tab) {
  if (tab === 'memory') setTimeout(loadMemoryPyramid, 20);
  if (tab === 'logs') setTimeout(loadDrawerRawLogs, 20);
  ['memory', 'queue', 'ckpt', 'logs'].forEach(k => {
    const pane = document.getElementById('drawer-' + k);
    const btn = document.getElementById('dtab-' + k);
    if (pane) pane.classList.toggle('active', k === tab);
    if (btn) btn.classList.toggle('active', k === tab);
  });
}

async function api(url, opts = {}) {
  const _uiLoc = (window.PrismaI18n && window.PrismaI18n.locale) ? String(window.PrismaI18n.locale) : 'th';
  const _hdrs = Object.assign({ 'Content-Type': 'application/json', 'X-Prisma-Locale': _uiLoc }, (opts && opts.headers) || {});
  const res = await fetch(url, { cache: 'no-store', ...opts, headers: _hdrs });
  let data = {};
  const raw = await res.text();
  try {
    data = raw ? JSON.parse(raw) : {};
  } catch {
    data = { error: _cleanApiErrorText(raw || res.statusText, res.status, url) };
  }
  if (!res.ok) {
    if (res.status === 404) {
      throw new Error(`ไม่พบ API (${url}) — หากเพิ่งอัปเดตเวอร์ชันใหม่ กรุณาปิดและเปิดเซิร์ฟเวอร์ใหม่ 1 ครั้ง`);
    }
    throw new Error(_cleanApiErrorText(data.error || `HTTP ${res.status} (${url})`, res.status, url));
  }
  return data;
}

// [v200] Markdown/Mermaid/Code renderer moved to /static/js/components/markdown-renderer.js
function toggleNavWorkCollapse(ev) {
  if (ev) { ev.preventDefault(); ev.stopPropagation(); }
  const nav = document.getElementById('navWork');
  if (!nav) return;
  const collapsed = nav.classList.toggle('nav-work-collapsed');
  try { localStorage.setItem('prisma_nav_work_collapsed', collapsed ? '1' : '0'); } catch (_) {}
}
(function _initNavWorkCollapse() {
  try {
    const saved = localStorage.getItem('prisma_nav_work_collapsed');
    const nav = document.getElementById('navWork');
    if (nav && saved === '1') nav.classList.add('nav-work-collapsed');
  } catch (_) {}
})();

function switchTab(name, btn) {
  const modalMap = { config: 'models', bots: 'bots', profiles: 'profiles', mcp: 'mcp', logs: 'update' };
  if (modalMap[name] && typeof openSettingsModal === 'function') {
    openSettingsModal(modalMap[name]);
    if (name === 'logs') {
      const logAcc = document.querySelector('#sm-pane-update details:last-of-type');
      if (logAcc) logAcc.open = true;
      if (typeof loadSystemLogs === 'function') loadSystemLogs();
    }
    return;
  }
  document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
  const tgt = document.getElementById('tab-' + name);
  if (tgt) tgt.classList.add('active');
  document.querySelectorAll('.nav button').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (window.innerWidth <= 860) closeAllOverlays();
  if (lastExecSnapshot) {
    const gBtn = document.getElementById('execGoChatBtn');
    if (gBtn) gBtn.style.display = ((lastExecSnapshot.is_running || lastExecSnapshot.is_paused) && name !== 'chat') ? 'inline-flex' : 'none';
    if (name === 'chat' && (lastExecSnapshot.is_running || lastExecSnapshot.is_paused)) renderPrismaThinkingBubble(lastExecSnapshot);
  }
  if (name === 'skills') { loadSkills(); setTimeout(loadCopySkillOptions, 150); }
}

function useStarter(promptText) {
  document.getElementById('chatInput').value = promptText;
  handlePrimarySend();
}

function getPrismaClientChannel(isVoice) {
  const isMob = (typeof window !== 'undefined' && window.innerWidth <= 860)
    || /Android|iPhone|iPad|iPod|Mobile/i.test((typeof navigator !== 'undefined' && navigator.userAgent) || '');
  if (isVoice) return isMob ? 'mobile_voice' : 'web_voice';
  return isMob ? 'mobile' : 'web';
}
window.getPrismaClientChannel = getPrismaClientChannel;

function isAiCreatedSession(s) {
  if (!s) return false;
  const ch = String(s.channel || '').toLowerCase();
  if (ch === 'voice_job' || ch === 'background' || ch === 'ai_background' || ch === 'cron') return true;
  if (/^\s*🎙️?/u.test(String(s.title || ''))) return true;
  return false;
}
window.isAiCreatedSession = isAiCreatedSession;

function formatSessionChannelLabel(s) {
  const ch = String((s && s.channel) || 'web').toLowerCase();
  if (ch === 'web_voice') return 'web voice';
  if (ch === 'mobile_voice') return 'mobile voice';
  if (ch === 'voice_job' || ch === 'ai_background') return 'background';
  return ch;
}
window.formatSessionChannelLabel = formatSessionChannelLabel;

function renderSessionsList(sessions, activeId, highlightQuery) {
  const sl = document.getElementById('sessionList');
  const prevScrollTop = sl ? sl.scrollTop : 0;
  sl.innerHTML = '';
  document.getElementById('sessCount').textContent = sessions.length;
  if (!sessions.length) {
    sl.innerHTML = '<div style="color:var(--text-3);font-size:11.8px;text-align:center;padding:16px 6px">ไม่พบห้องแชทที่ตรงเงื่อนไข</div>';
    return;
  }
  const pinIco = '<i class="ri-pushpin-2-fill room-pin-ico" aria-hidden="true"></i>';
  for (const s of sessions) {
    const div = document.createElement('div');
    const isRunning = !!(window._runningSessionsMap && window._runningSessionsMap[s.id]);
    div.className = 'session-item' + (s.id === activeId ? ' active' : '') + (isRunning ? ' is-running' : '');
    const timeStr = formatSessionTime(s.updated_at || s.created_at);
    const eqHtml = isRunning ? '<span class="sess-eq" title="บอทกำลังประมวลผลอยู่ในห้องนี้"><i></i><i></i><i></i><i></i></span>' : '';
    const titleHasPin = /^\s*📌/u.test(String(s.title || ''));
    const aiBadge = isAiCreatedSession(s) ? '<span class="mini-tag ai-tag"><i class="ri-robot-2-line" aria-hidden="true"></i> AI</span>' : '';
    const chanLabel = formatSessionChannelLabel(s);
    div.innerHTML = `
      <div class="session-top">
        <div class="session-title" style="display:flex;align-items:center;gap:6px;min-width:0;width:100%">${eqHtml}${(s.pinned && !titleHasPin) ? pinIco : ''}<span class="session-title-text">${typeof formatRoomTitleHtml === 'function' ? formatRoomTitleHtml(s.title, highlightQuery) : (highlightQuery && typeof prismaHighlightMatch === 'function' ? prismaHighlightMatch(s.title, highlightQuery) : escapeHtml(s.title))}</span></div>
      </div>
      <div class="session-meta">
        <span class="mini-tag prof">@${highlightQuery && typeof prismaHighlightMatch === 'function' ? prismaHighlightMatch(s.profile_id || 'orchestrator', highlightQuery) : escapeHtml(s.profile_id || 'orchestrator')}</span>
        ${aiBadge}
        <span class="mini-tag chan">${escapeHtml(chanLabel)}</span>
        <span>${s.message_count || 0}</span>
        <span class="sess-time">${escapeHtml(timeStr)}</span>
      </div>
      <button type="button" class="sess-kebab-btn" title="ตัวเลือกห้องแชท" ontouchstart="event.stopPropagation()" onclick="openSessKebabMenu(event, '${s.id}', '${escapeHtml(s.title).replace(/'/g, '')}', ${s.pinned ? 'true' : 'false'})"><i class="ri-more-2-fill"></i></button>`;
    div.onmouseenter = () => showSessHover(div, s);
    div.onmouseleave = () => hideSessHover();
    let _lpTimer = null, _lpFired = false, _lpX = 0, _lpY = 0;
    div.addEventListener('touchstart', (te) => {
      if (te.target && te.target.closest && te.target.closest('.sess-kebab-btn')) return;
      _lpFired = false;
      const t0 = te.touches && te.touches[0];
      if (!t0) return;
      _lpX = t0.clientX; _lpY = t0.clientY;
      _lpTimer = setTimeout(() => {
        _lpFired = true;
        try { if (navigator.vibrate) navigator.vibrate(18); } catch (_) {}
        openSessKebabMenu({ stopPropagation(){}, preventDefault(){}, currentTarget: div }, s.id, String(s.title || ''), !!s.pinned);
      }, 450);
    }, { passive: true });
    div.addEventListener('touchmove', (te) => {
      const t0 = te.touches && te.touches[0];
      if (_lpTimer && t0 && (Math.abs(t0.clientX - _lpX) > 10 || Math.abs(t0.clientY - _lpY) > 10)) {
        clearTimeout(_lpTimer); _lpTimer = null;
      }
    }, { passive: true });
    div.addEventListener('touchend', () => { if (_lpTimer) { clearTimeout(_lpTimer); _lpTimer = null; } }, { passive: true });
    div.addEventListener('contextmenu', (ce) => {
      ce.preventDefault();
      openSessKebabMenu(ce, s.id, String(s.title || ''), !!s.pinned);
    });
    div.onclick = async (ce) => {
      if (_lpFired) { _lpFired = false; return; }
      if (ce && ce.target && ce.target.closest && ce.target.closest('.sess-kebab-btn')) return;
      try {
        saveActiveRoomDraft();
        hideSessHover();
        switchTab('chat', document.getElementById('navBtnChat'));
        if (window.PrismaUX) window.PrismaUX.showChatSkeleton();
        await api(`/api/sessions/${encodeURIComponent(s.id)}/resume`, { method: 'POST' });
        toast('Opened chat room: ' + (s.title || ''), 'ok');
        refreshState();
      } catch (e) { toast(e.message, 'err'); }
    };
    sl.appendChild(div);
  }
  if (sl && prevScrollTop > 0) sl.scrollTop = prevScrollTop;
}

