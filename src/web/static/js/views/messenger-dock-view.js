/* Modular part 2 extracted from views/stage-3d-map-view.js */
function selectEasyProvider(preset, btn) {
  const wasSelected = !!(btn && btn.classList.contains('selected'));
  if (wasSelected) {
    btn.classList.remove('selected');
    if (typeof window.cancelActivePreset === 'function') window.cancelActivePreset();
    const dh = document.getElementById('quickCfgDirtyHint'); if (dh) dh.style.display = 'none';
    return;
  }
  if (typeof applyPreset === 'function') applyPreset(preset);
  document.querySelectorAll('#easyProviderCards .provider-card').forEach(el => el.classList.remove('selected'));
  if (btn) btn.classList.add('selected');
  const dh = document.getElementById('quickCfgDirtyHint'); if (dh) dh.style.display = 'inline';
}
setTimeout(() => {
  const savedCfgMode = localStorage.getItem('prisma_cfg_mode') || 'easy';
  setSettingsMode(savedCfgMode);
}, 60);

// === MULTI-PROFILE MESSENGER FLOATING CHAT DOCK ===
const prismaDockState = {
  openIds: [],          // ordered list of open profile IDs (max 3)
  minimized: {},        // profileId -> bool
  unread: {},           // profileId -> int
  busy: {},             // profileId -> bool
  messages: {},         // profileId -> [{role, content, ts}]
  sessionIds: {},       // profileId -> sessionId
  railCollapsed: false,
};

function getProfileInitials(name) {
  const clean = (name || 'P').replace(/^@/, '').trim();
  return clean.slice(0, 2).toUpperCase();
}

function togglePrismaDockRail() {
  prismaDockState.railCollapsed = !prismaDockState.railCollapsed;
  const rail = document.getElementById('prismaDockRail');
  if (rail) rail.classList.toggle('collapsed', prismaDockState.railCollapsed);
}

function renderPrismaDockRail() {
  const rail = document.getElementById('prismaDockRail');
  if (!rail) return;
  const profs = (typeof profilesCache !== 'undefined' && profilesCache && profilesCache.length)
    ? profilesCache
    : [{ name: (lastStateCache && lastStateCache.active_profile) || 'orchestrator', model: '' }];

  const toggleBtn = `<button class="dock-head-btn dock-toggle-btn" onclick="togglePrismaDockRail()" title="${prismaDockState.railCollapsed ? 'เปิดแถบแชทด่วนหลายโปรไฟล์' : 'ซ่อนแถบแชทด่วน'}">${prismaDockState.railCollapsed ? '💬' : '✕'}</button>`;
  const heads = profs.slice(0, 7).map(p => {
    const pid = p.name || p.id || 'orchestrator';
    const isOpen = prismaDockState.openIds.includes(pid) && !prismaDockState.minimized[pid];
    const isBusy = !!prismaDockState.busy[pid] || (lastStateCache && lastStateCache.execution && lastStateCache.execution.active && lastStateCache.active_profile === pid);
    const unread = prismaDockState.unread[pid] || 0;
    const badge = unread > 0 ? `<span class="dock-unread">${unread > 9 ? '9+' : unread}</span>` : '';
    return `<button class="dock-head-btn ${isOpen ? 'open' : ''} ${isBusy ? 'busy' : ''}" onclick="openDockChat('${escapeHtml(pid)}')" title="แชทด่วนกับ @${escapeHtml(pid)}${p.model ? ' · ' + escapeHtml(p.model) : ''}">${escapeHtml(getProfileInitials(pid))}${badge}</button>`;
  }).join('');

  rail.innerHTML = heads + toggleBtn;
  rail.classList.toggle('collapsed', prismaDockState.railCollapsed);
}

function openDockChat(pid) {
  if (!pid) return;
  const maxWins = window.innerWidth < 720 ? 1 : (window.innerWidth < 1180 ? 2 : 3);
  if (!prismaDockState.openIds.includes(pid)) {
    prismaDockState.openIds.push(pid);
    while (prismaDockState.openIds.length > maxWins) prismaDockState.openIds.shift();
  }
  prismaDockState.minimized[pid] = false;
  prismaDockState.unread[pid] = 0;
  if (!prismaDockState.messages[pid]) {
    prismaDockState.messages[pid] = [{ role: 'assistant', content: `สวัสดีครับ! นี่คือหน้าต่างแชทด่วนของ @${pid} พิมพ์สั่งงานได้เลย หรือกด ⤢ เพื่อเปิดเต็มจอ` }];
  }
  renderPrismaDockRail();
  renderPrismaDockWindows();
  setTimeout(() => {
    const inp = document.getElementById('dockInp-' + pid);
    if (inp) inp.focus();
  }, 40);
}

function minimizeDockChat(pid, ev) {
  if (ev) ev.stopPropagation();
  prismaDockState.minimized[pid] = !prismaDockState.minimized[pid];
  if (!prismaDockState.minimized[pid]) prismaDockState.unread[pid] = 0;
  renderPrismaDockRail();
  renderPrismaDockWindows();
}

function closeDockChat(pid, ev) {
  if (ev) ev.stopPropagation();
  prismaDockState.openIds = prismaDockState.openIds.filter(x => x !== pid);
  delete prismaDockState.minimized[pid];
  renderPrismaDockRail();
  renderPrismaDockWindows();
}

async function expandDockChatToFull(pid, ev) {
  if (ev) ev.stopPropagation();
  try {
    await api('/api/profiles/' + encodeURIComponent(pid) + '/activate', { method: 'POST' });
    if (typeof refreshState === 'function') await refreshState();
  } catch (_) {}
  if (typeof switchTab === 'function') switchTab('chat');
  closeDockChat(pid);
  toast('Opened chat room for @' + pid, 'ok');
}

async function sendDockMessage(pid) {
  const inp = document.getElementById('dockInp-' + pid);
  if (!inp) return;
  const text = inp.value.trim();
  if (!text || prismaDockState.busy[pid]) return;
  inp.value = '';
  if (!prismaDockState.messages[pid]) prismaDockState.messages[pid] = [];
  prismaDockState.messages[pid].push({ role: 'user', content: text });
  prismaDockState.busy[pid] = true;
  renderPrismaDockRail();
  renderPrismaDockWindows();

  try {
    const payload = { message: text, role: pid, async: false };
    if (prismaDockState.sessionIds[pid]) payload.session_id = prismaDockState.sessionIds[pid];
    const res = await api('/api/chat', { method: 'POST', body: JSON.stringify(payload) });
    if (res && res.session_id) prismaDockState.sessionIds[pid] = res.session_id;
    const reply = (res && (res.reply || res.response || res.message)) || 'ดำเนินการเสร็จเรียบร้อยครับ';
    prismaDockState.messages[pid].push({ role: 'assistant', content: reply });
    if (prismaDockState.minimized[pid] || !prismaDockState.openIds.includes(pid)) {
      prismaDockState.unread[pid] = (prismaDockState.unread[pid] || 0) + 1;
    }
  } catch (e) {
    prismaDockState.messages[pid].push({ role: 'assistant', content: '<i class="ri-alert-line" style="color:var(--amber)"></i> ' + (e.message || 'ส่งข้อความไม่สำเร็จ') });
  } finally {
    prismaDockState.busy[pid] = false;
    renderPrismaDockRail();
    renderPrismaDockWindows();
  }
}

function renderPrismaDockWindows() {
  const wrap = document.getElementById('prismaDockWindows');
  if (!wrap) return;
  if (!prismaDockState.openIds.length) { wrap.innerHTML = ''; return; }

  wrap.innerHTML = prismaDockState.openIds.map(pid => {
    const isMin = !!prismaDockState.minimized[pid];
    const isBusy = !!prismaDockState.busy[pid];
    const msgs = prismaDockState.messages[pid] || [];
    const msgsHtml = msgs.map(m =>
      `<div class="dock-msg ${m.role === 'user' ? 'user' : 'assistant'}">${escapeHtml(m.content || '')}</div>`
    ).join('') + (isBusy ? `<div class="dock-msg assistant" style="display:flex;align-items:center;gap:8px"><span class="prisma-eq"><span></span><span></span><span></span><span></span></span><span class="prisma-shimmer" style="font-size:12px">กำลังคิดและประมวลผล...</span></div>` : '');

    return `<div class="dock-win ${isMin ? 'minimized' : ''}">
      <div class="dock-win-head" onclick="minimizeDockChat('${escapeHtml(pid)}')">
        <div class="dock-win-title">
          <div class="dock-win-av">${escapeHtml(getProfileInitials(pid))}</div>
          <div style="min-width:0">
            <div class="dock-win-name">@${escapeHtml(pid)}</div>
            <div class="dock-win-sub">${isBusy ? 'กำลังประมวลผล...' : 'พร้อมคุยทันที'}</div>
          </div>
        </div>
        <div class="dock-win-actions">
          <button class="dock-win-act" title="ขยายเป็นหน้าแชทเต็มจอ" onclick="expandDockChatToFull('${escapeHtml(pid)}', event)">⤢</button>
          <button class="dock-win-act" title="${isMin ? 'เปิดขึ้น' : 'ย่อลง'}" onclick="minimizeDockChat('${escapeHtml(pid)}', event)">—</button>
          <button class="dock-win-act" title="ปิดหน้าต่าง" onclick="closeDockChat('${escapeHtml(pid)}', event)">×</button>
        </div>
      </div>
      <div class="dock-win-body" id="dockBody-${escapeHtml(pid)}">${msgsHtml}</div>
      <div class="dock-win-input">
        <input id="dockInp-${escapeHtml(pid)}" type="text" placeholder="พิมพ์ข้อความถึง @${escapeHtml(pid)}..." onkeydown="if(event.key==='Enter'){event.preventDefault();sendDockMessage('${escapeHtml(pid)}');}" />
        <button class="dock-win-send" onclick="sendDockMessage('${escapeHtml(pid)}')" title="ส่ง"><i class="ri-send-plane-2-fill"></i></button>
      </div>
    </div>`;
  }).join('');

  prismaDockState.openIds.forEach(pid => {
    const b = document.getElementById('dockBody-' + pid);
    if (b) b.scrollTop = b.scrollHeight;
  });
}

// Keep dock rail synced whenever profiles/state refresh
setInterval(() => {
  if (document.hidden || window.innerWidth <= 860) return;
  try { renderPrismaDockRail(); } catch (_) {}
}, 12000);

// === CTRL+K / CMD+K COMMAND PALETTE ===
function openCmdPalette() {
  const el = document.getElementById('prismaCmdPalette');
  if (!el) return;
  el.classList.add('open');
  const inp = document.getElementById('prismaCmdInput');
  if (inp) { inp.value = ''; inp.focus(); }
  renderCmdPaletteList();
}
function closeCmdPalette() {
  const el = document.getElementById('prismaCmdPalette');
  if (el) el.classList.remove('open');
}
function renderCmdPaletteList() {
  const list = document.getElementById('prismaCmdList');
  if (!list) return;
  const q = ((document.getElementById('prismaCmdInput') || {}).value || '').trim().toLowerCase();
  const items = [
    { icon: 'ri-chat-3-line', label: 'ไปหน้าแชทเต็มจอ (Chat)', hint: 'Tab', run: () => switchTab('chat') },
    { icon: 'ri-sparkling-2-line', label: 'ตั้งค่าโมเดล AI & API', hint: 'Settings', run: () => openSettingsModal('models') },
    { icon: 'ri-global-line', label: 'ตั้งค่า Tunnel & Reverse Proxy', hint: 'Settings', run: () => openSettingsModal('tunnel') },
    { icon: 'ri-puzzle-line', label: 'เปิด Skills Studio (จัดการสกิล)', hint: 'Tab', run: () => switchTab('skills') },
    { icon: 'ri-robot-2-line', label: 'บอท & ช่องทางแชท (Telegram / LINE)', hint: 'Settings', run: () => openSettingsModal('bots') },
    { icon: 'ri-user-settings-line', label: 'จัดการโปรไฟล์บอท (Profiles)', hint: 'Settings', run: () => openSettingsModal('profiles') },
    { icon: 'ri-contrast-2-line', label: 'สลับธีม (Dark / Light / Auto)', hint: 'Theme', run: () => toggleTheme() },
  ];
  const profs = (typeof profilesCache !== 'undefined' && profilesCache) ? profilesCache : [];
  profs.forEach(p => {
    const pid = p.name || p.id;
    if (pid) items.push({ icon: 'ri-message-3-line', label: `เปิดแชทป๊อปอัป @${pid} (Messenger Dock)`, hint: 'Pop-up', run: () => openDockChat(pid) });
  });
  const matched = items.filter(it => !q || it.label.toLowerCase().includes(q) || it.hint.toLowerCase().includes(q));
  list.innerHTML = matched.map((it, idx) =>
    `<button type="button" class="cmd-palette-item" data-cmd-idx="${idx}"><span><i class="${it.icon}"></i>${escapeHtml(it.label)}</span><span class="cmd-palette-hint">${escapeHtml(it.hint)}</span></button>`
  ).join('') || '<div style="padding:14px;text-align:center;color:var(--text-3);font-size:12.5px">ไม่พบคำสั่งที่ค้นหา</div>';
  list.querySelectorAll('.cmd-palette-item').forEach(btn => {
    btn.onclick = () => {
      const idx = Number(btn.getAttribute('data-cmd-idx'));
      closeCmdPalette();
      if (matched[idx]) matched[idx].run();
    };
  });
}
document.addEventListener('keydown', (e) => {
  if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
    e.preventDefault();
    const el = document.getElementById('prismaCmdPalette');
    if (el && el.classList.contains('open')) closeCmdPalette(); else openCmdPalette();
  } else if (e.key === 'Escape') {
    closeCmdPalette();
  }
});


// === PRISMA v55: TOP PROFILE CIRCLES + CENTER SESSION PILL + TRUE 3D FILE MAP + VOICE STAGE ===
function renderTopProfileAndSessionBar() {
  const profs = (typeof profilesCache !== 'undefined' && profilesCache && profilesCache.length)
    ? profilesCache
    : [{ name: (lastStateCache && lastStateCache.active_profile) || 'orchestrator' }];
  const activeProf = (lastStateCache && lastStateCache.active_profile) || 'orchestrator';

  const makeCircles = () => profs.slice(0, 6).map(p => {
    const pid = p.name || p.id || 'orchestrator';
    const act = pid === activeProf ? 'active' : '';
    return `<button type="button" class="top-prof-av ${act}" onclick="activateProfile('${escapeHtml(pid)}')" title="สลับเป็น @${escapeHtml(pid)}">${escapeHtml(getProfileInitials(pid))}</button>`;
  }).join('');

  const topC = document.getElementById('topProfileCircles');
  if (topC) topC.innerHTML = makeCircles();
  const voiceC = document.getElementById('voiceProfileCircles');
  if (voiceC) voiceC.innerHTML = makeCircles();

  // Sync Centered Session Picker & Voice Session Picker
  const sessList = (typeof sessionsCache !== 'undefined' && sessionsCache) ? sessionsCache : [];
  const activeSess = (lastStateCache && lastStateCache.session_id) || '';
  const opts = sessList.length
    ? sessList.map(s => `<option value="${escapeHtml(s.id)}" ${s.id === activeSess ? 'selected' : ''}>${escapeHtml((s.title || s.id).slice(0, 28))}</option>`).join('')
    : `<option value="${escapeHtml(activeSess)}">${escapeHtml(activeSess || 'Default Session')}</option>`;

  ['topSessionPicker', 'voiceSessionPicker'].forEach(id => {
    const sel = document.getElementById(id);
    if (sel) sel.innerHTML = opts;
  });
}

