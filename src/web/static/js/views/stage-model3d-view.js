/**
 * Prisma 3D Model Showcase, Folder Drilldown & Multi-Room Stage View
 */
function onStageAutoFollowChange(checked) {
  prismaStageAutoFollow = !!checked;
  api('/api/stage', { method: 'POST', body: JSON.stringify({ action: 'set_auto_follow', auto_follow: prismaStageAutoFollow }) }).catch(() => {});
}
function onStageProfileFilterChange(val) {
  prismaStageFilterProfile = (val || '').trim().toLowerCase();
  renderLeftPresentBoard();
  renderLeftActivityFeed();
}

const _origSetLeftStageMode = typeof setLeftStageMode === 'function' ? setLeftStageMode : null;
setLeftStageMode = function(mode) {
  prismaStageState.mode = mode || 'map';
  [['Map', 'map'], ['Present', 'present'], ['Model3d', 'model3d'], ['Activity', 'activity']].forEach(([k, m]) => {
    const b = document.getElementById('stageTab' + k);
    if (b) b.classList.toggle('active', m === prismaStageState.mode);
  });
  const pPane = document.getElementById('prismaPresentPane');
  const mPane = document.getElementById('prismaModel3DPane');
  const aPane = document.getElementById('prismaActivityPane');
  if (pPane) pPane.classList.toggle('active', prismaStageState.mode === 'present');
  if (mPane) mPane.classList.toggle('active', prismaStageState.mode === 'model3d');
  if (aPane) aPane.classList.toggle('active', prismaStageState.mode === 'activity');
  if (!prisma3D.open) togglePrisma3DMap(true);
  if (prismaStageState.mode === 'present') renderLeftPresentBoard();
  if (prismaStageState.mode === 'model3d') startModel3DLoop(); if (typeof syncStage3DStudioFrame === 'function') syncStage3DStudioFrame(false);
  if (prismaStageState.mode === 'activity') renderLeftActivityFeed();
};

// Override getActiveStageArtifacts to merge server AI stage items + group room artifacts + profile filter!
const _origGetStageArts = typeof getActiveStageArtifacts === 'function' ? getActiveStageArtifacts : null;
getActiveStageArtifacts = function() {
  const base = _origGetStageArts ? _origGetStageArts() : [];
  const srvItems = (lastStateCache && lastStateCache.stage && Array.isArray(lastStateCache.stage.items)) ? lastStateCache.stage.items : [];
  const merged = [...srvItems.map(x => ({ ...x, sender: x.profile || x.sender || 'prisma' })), ...base];
  if (!prismaStageFilterProfile) return merged;
  return merged.filter(it => String(it.sender || it.profile || '').toLowerCase() === prismaStageFilterProfile);
};

let lastSyncedStageSessionId = '';
function syncStageFromServer(st) {
  if (!st || typeof st !== 'object') return;
  const ver = Number(st.version || 0);
  const sid = String(st.session_id || (st.model3d && st.model3d.session_id) || '');
  const sessionChanged = !!(sid && sid !== lastSyncedStageSessionId);
  if (!sessionChanged && ver <= lastSyncedStageVersion) return;
  if (sid) lastSyncedStageSessionId = sid;
  lastSyncedStageVersion = ver;
  // Update 3D model data always
  if (st.model3d) {
    prismaModel3D.preset = st.model3d.preset || 'prism';
    prismaModel3D.color = st.model3d.color || '#38bdf8';
    prismaModel3D.customVerts = Array.isArray(st.model3d.vertices) ? st.model3d.vertices : [];
    prismaModel3D.customEdges = Array.isArray(st.model3d.edges) ? st.model3d.edges : [];
    const tEl = document.getElementById('model3dTitle'); if (tEl) tEl.textContent = st.model3d.title || '3D Model';
    const pEl = document.getElementById('model3dProfBadge'); if (pEl) pEl.textContent = '@' + (st.model3d.profile || 'prisma');
    const nEl = document.getElementById('model3dNotes'); if (nEl && st.model3d.notes) nEl.textContent = st.model3d.notes;
    const sel = document.getElementById('model3dPresetSel'); if (sel && st.model3d.preset !== 'custom') sel.value = st.model3d.preset;
  }
  // Only auto-switch / auto-open if Auto checkbox is ON!
  try { const _savedAf = localStorage.getItem('prisma_stage_auto_follow'); if (_savedAf !== null) prismaStageAutoFollow = (_savedAf === '1'); } catch (_) {}
  if (!prismaStageAutoFollow) return;
  const _isMapOnly = !st.mode || st.mode === 'map';
  if (st.open && !prisma3D.open && !_isMapOnly) togglePrisma3DMap(true);
  if (!st.open && prisma3D.open && st.mode === 'closed') togglePrisma3DMap(false);
  if (st.open && st.mode && (!_isMapOnly || prisma3D.open)) setLeftStageMode(st.mode);
  if (prismaStageState.mode === 'present') renderLeftPresentBoard();
}

// === INTERACTIVE 3D MODEL VIEWER CANVAS (PRISM / CUBE / SPHERE / TORUS / CUSTOM AI MESH) ===
const prismaModel3D = {
  preset: 'prism',
  color: '#38bdf8',
  customVerts: [],
  customEdges: [],
  rotX: 0.45,
  rotY: 0.6,
  zoom: 1.0,
  dragging: false,
  lastX: 0,
  lastY: 0,
  raf: null,
};

function setStage3DPreset(preset) {
  prismaModel3D.preset = preset || 'prism';
  prismaModel3D.customVerts = [];
  prismaModel3D.customEdges = [];
  startModel3DLoop(); if (typeof syncStage3DStudioFrame === 'function') syncStage3DStudioFrame(false);
}
function resetModel3DView() { prismaModel3D.rotX = 0.45; prismaModel3D.rotY = 0.6; prismaModel3D.zoom = 1.0; }

function getModel3DGeometry() {
  if (prismaModel3D.preset === 'custom' && prismaModel3D.customVerts.length) {
    return { v: prismaModel3D.customVerts, e: prismaModel3D.customEdges };
  }
  if (prismaModel3D.preset === 'cube') {
    const v = [[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],[-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]];
    const e = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
    return { v, e };
  }
  if (prismaModel3D.preset === 'sphere') {
    const v = [], e = [], latN = 8, lonN = 12;
    for (let i = 0; i <= latN; i++) {
      const th = (i / latN) * Math.PI;
      for (let j = 0; j < lonN; j++) {
        const ph = (j / lonN) * Math.PI * 2;
        v.push([Math.sin(th) * Math.cos(ph) * 1.25, Math.cos(th) * 1.25, Math.sin(th) * Math.sin(ph) * 1.25]);
      }
    }
    for (let i = 0; i < latN; i++) {
      for (let j = 0; j < lonN; j++) {
        const cur = i * lonN + j, nxt = i * lonN + ((j + 1) % lonN), dn = (i + 1) * lonN + j;
        e.push([cur, nxt], [cur, dn]);
      }
    }
    return { v, e };
  }
  if (prismaModel3D.preset === 'torus') {
    const v = [], e = [], R = 1.05, r = 0.38, segU = 16, segV = 8;
    for (let i = 0; i < segU; i++) {
      const u = (i / segU) * Math.PI * 2;
      for (let j = 0; j < segV; j++) {
        const w = (j / segV) * Math.PI * 2;
        v.push([(R + r * Math.cos(w)) * Math.cos(u), r * Math.sin(w), (R + r * Math.cos(w)) * Math.sin(u)]);
      }
    }
    for (let i = 0; i < segU; i++) {
      for (let j = 0; j < segV; j++) {
        const a = i * segV + j, b = i * segV + ((j + 1) % segV), c = ((i + 1) % segU) * segV + j;
        e.push([a, b], [a, c]);
      }
    }
    return { v, e };
  }
  // Default: Prisma Octahedral Crystal
  const v = [[0, 1.5, 0], [0, -1.5, 0], [1.05, 0, 0], [-1.05, 0, 0], [0, 0, 1.05], [0, 0, -1.05]];
  const e = [[0,2],[0,3],[0,4],[0,5],[1,2],[1,3],[1,4],[1,5],[2,4],[4,3],[3,5],[5,2]];
  return { v, e };
}

function drawModel3DFrame() {
  const c = document.getElementById('prismaModel3DCanvas');
  if (!c || prismaStageState.mode !== 'model3d' || !prisma3D.open) return;
  const r = c.getBoundingClientRect();
  if (r.width < 10 || r.height < 10) return;
  const dpr = window.devicePixelRatio || 1;
  if (c.width !== Math.round(r.width * dpr) || c.height !== Math.round(r.height * dpr)) {
    c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
  }
  const ctx = c.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = r.width, h = r.height;
  ctx.clearRect(0, 0, w, h);
  if (!prismaModel3D.dragging) prismaModel3D.rotY += 0.012;

  const { v, e } = getModel3DGeometry();
  const cosY = Math.cos(prismaModel3D.rotY), sinY = Math.sin(prismaModel3D.rotY);
  const cosX = Math.cos(prismaModel3D.rotX), sinX = Math.sin(prismaModel3D.rotX);
  const scaleBase = Math.min(w, h) * 0.27 * prismaModel3D.zoom;
  const pts = v.map(([x, y, z]) => {
    const x1 = x * cosY - z * sinY, z1 = x * sinY + z * cosY;
    const y2 = y * cosX - z1 * sinX, z2 = y * sinX + z1 * cosX;
    const f = 4.2 / (4.2 + z2);
    return [w / 2 + x1 * scaleBase * f, h / 2 - y2 * scaleBase * f];
  });

  const grad = ctx.createLinearGradient(w * 0.2, h * 0.2, w * 0.8, h * 0.8);
  grad.addColorStop(0, prismaModel3D.color || '#38bdf8');
  grad.addColorStop(0.5, '#818cf8');
  grad.addColorStop(1, '#c084fc');
  ctx.strokeStyle = grad;
  ctx.lineWidth = 1.9;
  e.forEach(([i, j]) => {
    if (!pts[i] || !pts[j]) return;
    ctx.beginPath(); ctx.moveTo(pts[i][0], pts[i][1]); ctx.lineTo(pts[j][0], pts[j][1]); ctx.stroke();
  });
  ctx.fillStyle = '#ffffff';
  pts.forEach(([px, py]) => {
    ctx.beginPath(); ctx.arc(px, py, 2.5, 0, Math.PI * 2); ctx.fill();
  });
}

function startModel3DLoop() {
  if (prismaModel3D.raf) return;
  const loop = () => {
    if (prismaStageState.mode === 'model3d' && prisma3D.open) drawModel3DFrame();
    prismaModel3D.raf = requestAnimationFrame(loop);
  };
  prismaModel3D.raf = requestAnimationFrame(loop);
}

(function bindModel3DCanvas() {
  const c = document.getElementById('prismaModel3DCanvas');
  if (!c) return;
  c.addEventListener('mousedown', e => { prismaModel3D.dragging = true; prismaModel3D.lastX = e.clientX; prismaModel3D.lastY = e.clientY; });
  window.addEventListener('mousemove', e => {
    if (!prismaModel3D.dragging) return;
    prismaModel3D.rotY += (e.clientX - prismaModel3D.lastX) * 0.01;
    prismaModel3D.rotX += (e.clientY - prismaModel3D.lastY) * 0.01;
    prismaModel3D.lastX = e.clientX; prismaModel3D.lastY = e.clientY;
  });
  window.addEventListener('mouseup', () => { prismaModel3D.dragging = false; });
  c.addEventListener('wheel', e => {
    e.preventDefault();
    prismaModel3D.zoom = Math.max(0.45, Math.min(2.4, prismaModel3D.zoom * (e.deltaY < 0 ? 1.09 : 0.91)));
  }, { passive: false });
  if (typeof window._bind3DTouchGestures === 'function') {
    window._bind3DTouchGestures(c, prismaModel3D, { minZoom: 0.45, maxZoom: 2.4, clampRotX: false });
  }
})();


// === PRISMA v61: MULTI-ROOM LIVE STATUS PILLS ===
function renderMultiRoomActivePills(activeRuns) {
  const box = document.getElementById('execActiveRooms');
  if (!box) return;
  const runs = Array.isArray(activeRuns) ? activeRuns : [];
  if (runs.length <= 1) { box.innerHTML = ''; return; }
  box.innerHTML = runs.map(r =>
    `<button type="button" class="exec-room-pill" onclick="switchTopSession('${escapeHtml(r.session_id)}')" title="${escapeHtml(r.detail || r.state)}">● @${escapeHtml(r.profile_id || 'prisma')}</button>`
  ).join('');
}
setInterval(() => {
  if (document.hidden) return;
  try {
    if (lastStateCache && Array.isArray(lastStateCache.active_runs) && lastStateCache.active_runs.length > 1) {
      renderMultiRoomActivePills(lastStateCache.active_runs);
    }
  } catch (_) {}
}, 6000);


// === PRISMA v62: HIGH-DETAIL 3D GLASS FOLDER MODELS + CLICK-TO-DRILL-DOWN + SESSION/PROFILE ISOLATION ===
prisma3D.focusedFolder = '';
prisma3D.projectedFolders = [];

function getExtColor(ext) {
  const m = { py: '#38bdf8', js: '#facc15', ts: '#60a5fa', html: '#c084fc', css: '#f472b6', md: '#34d399', json: '#fbbf24', yaml: '#fb923c', yml: '#fb923c', sh: '#2dd4bf' };
  return m[ext] || '#818cf8';
}

