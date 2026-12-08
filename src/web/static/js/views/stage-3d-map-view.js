/**
 * Prisma Interactive 3D Spatial File Map View & File Inspector
 */
async function saveConfigYaml() {
  try {
    const pid = getCfgScopeProfile();
    const r = pid
      ? await api('/api/profiles/' + encodeURIComponent(pid) + '/config', { method: 'PUT', body: JSON.stringify({ config_yaml: document.getElementById('configEditor').value }) })
      : await api('/api/config', { method: 'PUT', body: JSON.stringify({ config_yaml: document.getElementById('configEditor').value }) });
    toast(r.message, 'ok'); loadConfig(); refreshState();
  } catch (e) { toast(e.message, 'err'); }
}

refreshState();
let _jobsPollBusy = false;
setInterval(async () => {
  if (document.hidden || isSending || _jobsPollBusy) return;
  _jobsPollBusy = true;
  try {
    const j = await api('/api/jobs');
    if ((j.jobs || []).some(x => x.status === 'running')) refreshState();
  } catch {} finally { _jobsPollBusy = false; }
}, 15000);


// --- v29 Modern UI Helpers ---
function toggleMoreMenu(ev) {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById('moreMenuPop');
  if (pop) pop.classList.toggle('open');
}
function toggleSessFilters(ev) {
  if (ev) ev.stopPropagation();
  const box = document.getElementById('sessFiltersBox');
  if (box) box.classList.toggle('open');
}
function switchCfgSubtab(name, btn) {
  document.querySelectorAll('.cfg-panel').forEach(el => el.classList.remove('active'));
  const target = document.getElementById('cfg-sub-' + name);
  if (target) target.classList.add('active');
  document.querySelectorAll('.seg-tab').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
}
function syncMobileBackdrop() {
  const bd = document.getElementById('mobileBackdrop');
  const sb = document.querySelector('.sidebar');
  const dr = document.getElementById('rightDrawer');
  const anyOpen = (sb && sb.classList.contains('open')) || (dr && dr.classList.contains('open') && window.innerWidth <= 1100);
  if (bd) bd.classList.toggle('show', !!anyOpen);
}
function closeAllOverlays() {
  const sb = document.querySelector('.sidebar');
  const dr = document.getElementById('rightDrawer');
  const pop = document.getElementById('moreMenuPop');
  if (sb) sb.classList.remove('open');
  if (dr && window.innerWidth <= 1100) dr.classList.remove('open');
  if (pop) pop.classList.remove('open');
  syncMobileBackdrop();
}
function toggleSidebarMobile() {
  const sb = document.querySelector('.sidebar');
  const dr = document.getElementById('rightDrawer');
  if (dr && window.innerWidth <= 1100) dr.classList.remove('open');
  if (sb) sb.classList.toggle('open');
  syncMobileBackdrop();
}
async function saveSecuritySettings() {
  try {
    const allow_external_read = !!document.getElementById('secExtRead').checked;
    const allow_external_write = !!document.getElementById('secExtWrite').checked;
    const auto_approve_shell = !!document.getElementById('secAutoShell').checked;
    const r = await api('/api/config/security', {
      method: 'POST',
      body: JSON.stringify({ allow_external_read, allow_external_write, auto_approve_shell }),
    });
    toast(r.message || 'Security permissions saved', 'ok');
    refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
document.addEventListener('click', e => {
  const pop = document.getElementById('moreMenuPop');
  const btn = document.getElementById('moreMenuBtn');
  if (pop && pop.classList.contains('open') && !pop.contains(e.target) && (!btn || !btn.contains(e.target))) {
    pop.classList.remove('open');
  }
});

function toggleSidebarCollapse() {
  const sb = document.querySelector('.sidebar');
  if (!sb) return;
  const isCol = sb.classList.toggle('collapsed');
  localStorage.setItem('zbb_sb_collapsed', isCol ? '1' : '0');
}
function toggleNavGroup(navId, btn) {
  const nav = document.getElementById(navId);
  if (!nav) return;
  const col = nav.classList.toggle('group-collapsed');
  if (btn) btn.classList.toggle('collapsed', col);
}
if (localStorage.getItem('zbb_sb_collapsed') === '1') {
  const sb = document.querySelector('.sidebar');
  if (sb) sb.classList.add('collapsed');
}


async function saveFlowQuick() {
  try {
    const mode = (document.getElementById('chatModeSelect') || {}).value || activeFlowMode || 'chat';
    const depth = (document.getElementById('chatDepthSelect') || {}).value || 'normal';
    const r = await api('/api/config/flow', { method: 'POST', body: JSON.stringify({ mode, depth }) });
    toast(r.message, 'ok');
  } catch (e) { toast(e.message, 'err'); }
}
async function saveFlowSettings() {
  try {
    const mode = 'code';
    const depth = 'normal';
    const request_timeout_seconds = parseInt(document.getElementById('cfgFlowTimeout').value, 10) || 180;
    const r = await api('/api/config/flow', { method: 'POST', body: JSON.stringify({ mode, depth, request_timeout_seconds }) });
    toast(r.message, 'ok'); await refreshState(); if (getCfgScopeProfile()) onCfgScopeChange();
  } catch (e) { toast(e.message, 'err'); }
}
async function rebindBotProfile(channelName, channelType, enabled, newRole) {
  try {
    await api('/api/channels/' + encodeURIComponent(channelName), {
      method: 'PUT',
      body: JSON.stringify({ type: channelType, enabled: !!enabled, default_role: newRole }),
    });
    toast(`Bound ${channelName} to @${newRole}`, 'ok');
    loadBots();
  } catch (e) { toast(e.message, 'err'); }
}


// --- v38 Native Touch Swipe Gestures (Edge Drawer Open/Close + Lightbox Gallery Swipe) ---
(function initTouchGestures() {
  let startX = 0, startY = 0, startTime = 0, tracking = false;
  document.addEventListener('touchstart', e => {
    if (!e.touches || e.touches.length !== 1) return;
    if (e.target && e.target.closest && e.target.closest('#prisma3DCanvas, #prismaModel3DCanvas, .voice-visual-panel')) {
      tracking = false;
      return;
    }
    startX = e.touches[0].clientX;
    startY = e.touches[0].clientY;
    startTime = Date.now();
    tracking = true;
  }, { passive: true });

  document.addEventListener('touchend', e => {
    if (!tracking || !e.changedTouches || !e.changedTouches.length) return;
    tracking = false;
    const dx = e.changedTouches[0].clientX - startX;
    const dy = e.changedTouches[0].clientY - startY;
    const dt = Date.now() - startTime;
    if (dt > 550 || Math.abs(dx) < 55 || Math.abs(dx) < Math.abs(dy) * 1.4) return;

    // 1. Inside Lightbox modal: swipe left/right to navigate images
    const lb = document.getElementById('previewModal');
    if (lb && lb.classList.contains('open') && typeof lbGallery !== 'undefined' && lbGallery.length > 1) {
      if (dx < -55) lbStep(1);
      else if (dx > 55) lbStep(-1);
      return;
    }

    const sb = document.querySelector('.sidebar');
    const dr = document.getElementById('rightDrawer');
    const sbOpen = sb && sb.classList.contains('open');
    const drOpen = dr && dr.classList.contains('open');

    // 2. Close open drawers with natural swipe
    if (sbOpen && dx < -55) { closeAllOverlays(); return; }
    if (drOpen && dx > 55 && window.innerWidth <= 1100) { closeAllOverlays(); return; }

    // 3. Edge-swipe to open Left Sidebar or Right Inspector
    if (!sbOpen && !drOpen) {
      if (startX <= 36 && dx > 60 && window.innerWidth <= 860) {
        if (sb) sb.classList.add('open');
        syncMobileBackdrop();
      } else if (startX >= window.innerWidth - 36 && dx < -60 && window.innerWidth <= 1100) {
        if (dr) dr.classList.add('open');
        syncMobileBackdrop();
      }
    }
  }, { passive: true });
})();


// --- v39 Anti-Stuck Watchdog: ensures UI never stays frozen in "thinking" if SSE missed a finish event ---
let _antiStuckBusy = false;
setInterval(async () => {
  if (document.hidden || _antiStuckBusy || (!isSending && !wasBackendRunning)) return;
  _antiStuckBusy = true;
  try {
    const ex = await api('/api/execution/status');
    renderExecutionStatus(ex);
    const inGrace = sendStartedAt && (Date.now() - sendStartedAt < 3500);
    if (!ex.is_running && !ex.is_paused && !ex.pending_approval && !inGrace) {
      isSending = false;
      wasBackendRunning = false;
      refreshState();
    }
  } catch {} finally { _antiStuckBusy = false; }
}, 2000);


// === PRISMA v54: SMART THEME (DARK / LIGHT / AUTO) + EASY SETTINGS + MULTI-PROFILE DOCK + CTRL+K ===
function applyResolvedTheme(pref) {
  const mode = pref || localStorage.getItem('zbb_theme') || 'dark';
  let actual = mode;
  if (mode === 'auto') {
    actual = (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) ? 'light' : 'dark';
  }
  document.documentElement.setAttribute('data-theme', actual);
  if (typeof hydrateMermaidDiagrams === 'function') setTimeout(() => hydrateMermaidDiagrams(true), 60);
}
function toggleTheme() {
  const rendered = document.documentElement.getAttribute('data-theme') || 'dark';
  const next = rendered === 'light' ? 'dark' : 'light';
  if (typeof applyThemePreset === 'function') {
    applyThemePreset(next, true);
    return;
  }
  localStorage.setItem('zbb_theme', next);
  applyResolvedTheme(next);
  const label = next === 'light' ? 'Pure Light' : 'Obsidian Dark';
  toast('Theme: ' + label, 'ok');
}
if (window.matchMedia) {
  try {
    window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => {
      if ((localStorage.getItem('zbb_theme') || 'dark') === 'auto') applyResolvedTheme('auto');
    });
  } catch (_) {}
}
if (typeof applyThemePreset === 'function') { applyThemePreset(localStorage.getItem('zbb_theme_preset') || localStorage.getItem('zbb_theme') || 'dark', false); } else { applyResolvedTheme(localStorage.getItem('zbb_theme') || 'dark'); }

// Easy-First Settings Mode
function setSettingsMode(mode) {
  const sec = document.getElementById('tab-config');
  if (!sec) return;
  const isEasy = (mode !== 'advanced');
  sec.classList.toggle('easy-mode', isEasy);
  const bEasy = document.getElementById('btnCfgEasy');
  const bAdv = document.getElementById('btnCfgAdv');
  if (bEasy) bEasy.classList.toggle('active', isEasy);
  if (bAdv) bAdv.classList.toggle('active', !isEasy);
  if (isEasy && typeof switchCfgSubtab === 'function') {
    const firstTab = document.querySelector('#tab-config .seg-tab');
    switchCfgSubtab('models', firstTab);
  }
  try { localStorage.setItem('prisma_cfg_mode', isEasy ? 'easy' : 'advanced'); } catch (_) {}
  if (!isEasy) {
    document.querySelectorAll('#smContentArea .sm-pane.active details.st-acc').forEach(d => { d.open = true; });
  }
}
