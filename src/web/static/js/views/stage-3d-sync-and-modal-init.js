/* Modular part 3 extracted from views/stage-model3d-view.js */
function sync3DMapToMessage(msgIdx, cardEl) {
  prisma3D.syncedMsgIndex = (typeof msgIdx === 'number' && msgIdx >= 0) ? msgIdx : null;
  prisma3D.focusedFolder = '';
  document.querySelectorAll('.msg-card.map-synced').forEach(el => el.classList.remove('map-synced'));
  if (cardEl) cardEl.classList.add('map-synced');
  if (!prisma3D.open) togglePrisma3DMap(true);
  setLeftStageMode('map');
  resetPrisma3DView();
  loadPrisma3DMapData(false);
}

function reset3DMapToWorkspace() {
  prisma3D.syncedMsgIndex = null;
  prisma3D.focusedFolder = '';
  prisma3D.scanRoot = '';
  document.querySelectorAll('.msg-card.map-synced').forEach(el => el.classList.remove('map-synced'));
  const bc = document.getElementById('prismaMapBreadcrumb');
  if (bc) bc.style.display = 'none';
  resetPrisma3DView();
  loadPrisma3DMapData(false);
}

const _origLoadMapV62 = loadPrisma3DMapData;
loadPrisma3DMapData = async function(showToast) {
  try {
    const activeSid = (lastStateCache && lastStateCache.session_id) || '';
    const filterProf = prismaStageFilterProfile || ((lastStateCache && lastStateCache.active_profile) || '');
    const qs = new URLSearchParams();
    if (activeSid) qs.set('session_id', activeSid);
    if (filterProf) qs.set('profile', filterProf);
    if (prisma3D.focusedFolder) qs.set('folder', prisma3D.focusedFolder);
    if (prisma3D.syncedMsgIndex !== null && prisma3D.syncedMsgIndex !== undefined) {
      qs.set('msg_index', String(prisma3D.syncedMsgIndex));
    }

    const data = await api('/api/workspace/file-map?' + qs.toString());
    prisma3D.scanRoot = data.scan_root || '';
    prisma3D.isExternalRoot = !!data.is_external_root;

    const clusters = data.clusters || [];
    const touched = data.touched || [];
    prisma3D.touchedMap = {};
    touched.forEach(t => {
      prisma3D.touchedMap[t.path] = t;
      if (t.abs_path) prisma3D.touchedMap[t.abs_path] = t;
    });

    prisma3D.clusters = [];
    prisma3D.nodes = [];
    prisma3D.links = [];

    if (prisma3D.focusedFolder && clusters.length) {
      const c = clusters[0];
      const files = c.files || [];
      prisma3D.clusters.push({ folder: c.folder, total_files: c.total_files || files.length, x: 0, y: 0, z: 0, count: files.length });
      const cols = Math.max(3, Math.ceil(Math.sqrt(files.length)));
      const spacingX = 115, spacingZ = 105;
      files.forEach((f, idx) => {
        const col = idx % cols, row = Math.floor(idx / cols);
        const tInfo = prisma3D.touchedMap[f.path] || prisma3D.touchedMap[f.abs_path] || null;
        prisma3D.nodes.push({
          name: f.name, path: f.path, folder: c.folder, ext: f.ext || '', clusterIdx: 0,
          x: (col - (cols - 1) / 2) * spacingX,
          y: Math.sin(idx * 0.7) * 26,
          z: (row - Math.floor((files.length - 1) / cols) / 2) * spacingZ,
          status: tInfo ? tInfo.status : 'idle',
          profile: tInfo ? tInfo.profile : '',
          diff: tInfo ? tInfo.diff : '',
        });
      });
    } else {
      const cCount = Math.max(1, clusters.length);
      const radius = cCount <= 4 ? 220 : Math.min(340, 180 + cCount * 22);
      clusters.forEach((c, ci) => {
        const ang = (ci / cCount) * Math.PI * 2;
        const cx = cCount === 1 ? 0 : Math.cos(ang) * radius;
        const cz = cCount === 1 ? 0 : Math.sin(ang) * radius;
        const cy = ((ci % 3) - 1) * 75;
        prisma3D.clusters.push({ folder: c.folder, total_files: c.total_files || (c.files || []).length, x: cx, y: cy, z: cz, count: (c.files || []).length });
        const allF = c.files || [];
        const hotF = allF.filter(f => prisma3D.touchedMap[f.path] || prisma3D.touchedMap[f.abs_path]);
        const previewF = [...hotF, ...allF.filter(f => !prisma3D.touchedMap[f.path] && !prisma3D.touchedMap[f.abs_path])].slice(0, 4);
        previewF.forEach((f, fi) => {
          const fa = (fi / Math.max(1, previewF.length)) * Math.PI * 2 + ci * 0.6;
          const fr = 66;
          const tInfo = prisma3D.touchedMap[f.path] || prisma3D.touchedMap[f.abs_path] || null;
          prisma3D.nodes.push({
            name: f.name, path: f.path, folder: c.folder, ext: f.ext || '', clusterIdx: ci,
            x: cx + Math.cos(fa) * fr,
            y: cy - 36 + Math.sin(fa * 1.2) * 18,
            z: cz + Math.sin(fa) * fr,
            status: tInfo ? tInfo.status : 'idle',
            profile: tInfo ? tInfo.profile : '',
            diff: tInfo ? tInfo.diff : '',
          });
        });
      });
    }

    const hotNodes = prisma3D.nodes.filter(n => n.status !== 'idle');
    for (let i = 0; i < hotNodes.length - 1; i++) {
      prisma3D.links.push({ a: hotNodes[i], b: hotNodes[i + 1], hot: true });
    }

    // Update breadcrumb when viewing external explored folder OR drilled-down folder
    const bc = document.getElementById('prismaMapBreadcrumb');
    const lbl = document.getElementById('prismaMapCrumbLbl');
    if (prisma3D.focusedFolder) {
      if (bc) bc.style.display = 'inline-flex';
      if (lbl) lbl.textContent = (data.scan_root_label || '') + ' / ' + prisma3D.focusedFolder + '/';
    } else if (prisma3D.isExternalRoot) {
      if (bc) bc.style.display = 'inline-flex';
      if (lbl) lbl.textContent = 'Explored folder: ' + (data.scan_root_label || data.scan_root);
    } else if (prisma3D.syncedMsgIndex !== null) {
      if (bc) bc.style.display = 'inline-flex';
      if (lbl) lbl.textContent = `Synced to message #${prisma3D.syncedMsgIndex + 1} (${touched.length} files)`;
    } else if (bc) {
      bc.style.display = 'none';
    }

    const st = document.getElementById('prismaMapStats');
    if (st) {
      st.textContent = `${data.scan_root_label || ''} · ${clusters.length} folder(s)${touched.length ? ' · ' + touched.length + ' AI-touched' : ''}`;
    }
    if (showToast) toast('3D map updated', 'ok');
  } catch (e) {
    if (showToast) toast(e.message || 'Failed to load 3D map', 'err');
  }
};

// When "← กลับภาพรวม" is clicked: exit drill-down first, or if at external/message sync, return to main workspace!
exitPrismaFolderDrilldown = function() {
  if (prisma3D.focusedFolder) {
    prisma3D.focusedFolder = '';
    resetPrisma3DView();
    loadPrisma3DMapData(false);
  } else {
    reset3DMapToWorkspace();
  }
};


// === PRISMA v64: TRUE REAL-TIME AUTO-FOLLOW FOR 3D MAP ===
let _lastAutoMapMsgSig = '';
let _lastAutoMapTraceCount = 0;

// [v200] Stage 3D & Present engine moved to /static/js/engine/stage-3d-engine.js
function initSettingsModalLayout() {
  if (_smInitialized) return;
  _smInitialized = true;
  const move = (el, targetId) => {
    const dst = document.getElementById(targetId);
    if (el && dst) dst.appendChild(el);
  };
  // 1. Move Profile Scope selector compactly into Settings Modal header
  const scopeBar = document.getElementById('cfgScopeBar');
  if (scopeBar) {
    scopeBar.style.cssText = 'margin:0;padding:0;border:none;background:transparent;box-shadow:none;display:flex;align-items:center;gap:6px;flex-wrap:wrap;';
    const hint = document.getElementById('cfgScopeHint');
    if (hint) hint.style.display = 'none';
    move(scopeBar, 'smScopeMount');
  }
  // 2. Models & API pane (keep clean upfront card, tuck secondary cards into accordions)
  const modelsPane = document.getElementById('cfg-sub-models');
  if (modelsPane) {
    move(document.getElementById('savedModelsCard'), 'smMountSavedModels');
    move(document.getElementById('kvVaultAcc'), 'smMountKeyRouting');
    move(document.getElementById('kvFallbackAcc'), 'smMountKeyRouting');
    move(document.getElementById('kvStatsAcc'), 'smMountKeyRouting');
    const _rsc = document.getElementById('roleSwapCard'); if (_rsc) _rsc.remove();
    move(document.getElementById('cloneProfileBar'), 'smMountCloneBar');
    move(document.getElementById('settingsAvatarCard'), 'smMountAvatar');
    move(document.getElementById('voiceSettingsCard'), 'smMountVoice');
    // Hide the redundant Easy Step 3 banner since sidebar has direct tabs now
    const easyJump = modelsPane.querySelector('.card.cfg-easy-only');
    if (easyJump) easyJump.style.display = 'none';
    move(modelsPane, 'smMountModelsPrimary');
  }
  // 3. Profiles pane
  const profTab = document.querySelector('#tab-profiles .page-scroll');
  if (profTab) {
    const h = profTab.querySelector('.page-title'); if (h) h.style.display = 'none';
    const sub = profTab.querySelector('.page-sub'); if (sub) sub.style.display = 'none';
    move(profTab, 'smMountProfiles');
  }
  // 4. Separate Tunnel Hub & Auto-Start OUT of Bots tab into their own clean Core tabs!
  const tCard = document.getElementById('tunnelHubCard') || (document.getElementById('tunnelLiveBadge') && document.getElementById('tunnelLiveBadge').closest('.card'));
  const aCard = document.getElementById('autostartCard') || (document.getElementById('autostartOsBadge') && document.getElementById('autostartOsBadge').closest('.card'));
  if (tCard) tCard.style.marginTop = '0';
  if (aCard) aCard.style.marginTop = '0';
  move(tCard, 'smMountTunnel');
  move(aCard, 'smMountAutostart');
  const botsTab = document.querySelector('#tab-bots .page-scroll');
  if (botsTab) {
    const h = botsTab.querySelector('.page-title'); if (h) h.style.display = 'none';
    const sub = botsTab.querySelector('.page-sub'); if (sub) sub.style.display = 'none';
    move(botsTab, 'smMountBots');
  }
  // 5. MCP Servers pane
  const mcpTab = document.querySelector('#tab-mcp .page-scroll');
  if (mcpTab) {
    const h = mcpTab.querySelector('.page-title'); if (h) h.style.display = 'none';
    const sub = mcpTab.querySelector('.page-sub'); if (sub) sub.style.display = 'none';
    move(mcpTab, 'smMountMcp');
  }
  // 6. Tokens & Security pane
  move(document.getElementById('cfg-sub-tokens'), 'smMountTokens');
  move(document.getElementById('cfg-sub-security'), 'smMountSecurity');
  // 7. Global Update, YAML & Logs pane
  move(document.getElementById('globalCoreSystemBar'), 'smMountGlobalBar');
  move(document.getElementById('cfg-sub-update'), 'smMountUpdate');
  move(document.getElementById('cfg-sub-yaml'), 'smMountYaml');
  const logsTab = document.querySelector('#tab-logs .page-scroll');
  if (logsTab) {
    const h = logsTab.querySelector('.page-title'); if (h) h.style.display = 'none';
    const sub = logsTab.querySelector('.page-sub'); if (sub) sub.style.display = 'none';
    move(logsTab, 'smMountLogs');
  }
}

// [v200] Unified Settings Modal & Cloud Updater UI moved to /static/js/components/settings-modal.js
