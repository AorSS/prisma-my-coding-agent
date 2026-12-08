/**
 * Prisma Stage 3D Map, SolidWorks CAD Sync & Present Engine
 */
function checkAutoFollow3DMap() {
  if (!prismaStageAutoFollow || !lastStateCache) return;
  const msgs = Array.isArray(lastStateCache.messages) ? lastStateCache.messages : [];
  const sid = lastStateCache.session_id || '';
  const ex = lastStateCache.execution || {};
  const traces = Array.isArray(ex.tool_traces) ? ex.tool_traces : [];
  const tl = Array.isArray(ex.timeline) ? ex.timeline : [];

  // Build signature of latest session + message count + latest assistant traces
  let lastAsstIdx = -1;
  let lastAsstTraces = 0;
  for (let i = msgs.length - 1; i >= 0; i--) {
    if (msgs[i] && msgs[i].role === 'assistant') {
      lastAsstIdx = i;
      lastAsstTraces = Array.isArray(msgs[i]._tool_traces) ? msgs[i]._tool_traces.length : 0;
      break;
    }
  }
  const msgSig = `${sid}|${msgs.length}|${lastAsstIdx}|${lastAsstTraces}`;
  const traceCount = traces.length + tl.length;

  const msgChanged = msgSig !== _lastAutoMapMsgSig;
  const liveToolAdvanced = !!(ex.is_running && traceCount !== _lastAutoMapTraceCount);

  if (msgChanged || liveToolAdvanced) {
    _lastAutoMapMsgSig = msgSig;
    _lastAutoMapTraceCount = traceCount;
    // Follow latest exploration automatically!
    prisma3D.syncedMsgIndex = null;
    prisma3D.focusedFolder = '';
    // v305: Never auto-pop 3D Map when AI finishes answering; refresh only if user opened it
    if (prisma3D.open && prismaStageState.mode === 'map') {
      loadPrisma3DMapData(false);
    }
    // Highlight latest assistant card softly
    document.querySelectorAll('.msg-card.map-synced').forEach(el => el.classList.remove('map-synced'));
    if (lastAsstIdx >= 0) {
      const latestCard = document.querySelector(`.msg-card[data-msg-idx="${lastAsstIdx}"]`);
      if (latestCard) latestCard.classList.add('map-synced');
    }
  }
}

// Hook refreshState so Auto-Follow fires immediately when a reply or session switch finishes
const _origRefreshStateV64 = typeof refreshState === 'function' ? refreshState : null;
if (_origRefreshStateV64) {
  refreshState = async function() {
    const res = await _origRefreshStateV64();
    try { checkAutoFollow3DMap(); } catch (_) {}
    return res;
  };
}
// Also check live tool progress every 1.4s while Auto is checked
setInterval(() => {
  if (document.hidden || !prisma3D || !prisma3D.open) return;
  try { checkAutoFollow3DMap(); } catch (_) {}
}, 4000);


// === PRISMA v65: SKETCHUP-STYLE SOLID 3D STUDIO + FIXED PRESENT BOARD + FIXED LIVE ACTIVITY FEED ===
prismaModel3D.preset = 'kitchen';
prismaModel3D.style = 'shaded';
prismaModel3D.objects = [];
prismaModel3D.panX = 0;
prismaModel3D.panY = 0;
prismaModel3D.autoSpin = false;

function setStage3DStyle(style) {
  prismaModel3D.style = style || 'shaded';
  startModel3DLoop(); if (typeof syncStage3DStudioFrame === 'function') syncStage3DStudioFrame(false);
}

setStage3DPreset = function(preset) {
  prismaModel3D.preset = preset || 'kitchen';
  prismaModel3D.objects = [];
  prismaModel3D.customVerts = [];
  prismaModel3D.customEdges = [];
  const tEl = document.getElementById('model3dTitle');
  const names = { kitchen: 'เคาน์เตอร์ครัว 3D (SketchUp)', room: 'ห้องทำงาน 3D (SketchUp)', house: 'บ้านโมเดิร์น 3D (SketchUp)', prism: 'Prisma Crystal 3D', cube: 'Cube 3D' };
  if (tEl) tEl.textContent = names[prismaModel3D.preset] || prismaModel3D.preset;
  startModel3DLoop(); if (typeof syncStage3DStudioFrame === 'function') syncStage3DStudioFrame(false);
};

resetModel3DView = function() {
  prismaModel3D.rotX = 0.42; prismaModel3D.rotY = -0.62; prismaModel3D.zoom = 1.0; prismaModel3D.panX = 0; prismaModel3D.panY = 0;
};

function getSketchUpPresetObjects(preset) {
  if (preset === 'kitchen') {
    return [
      { type: 'box', pos: [0, 0.45, 0], size: [2.4, 0.9, 0.65], color: '#e2e8f0', label: 'ตู้ล่าง (Base Cabinet)' },
      { type: 'box', pos: [0, 0.93, 0.02], size: [2.48, 0.06, 0.72], color: '#475569', label: 'ท็อปหินแกรนิต' },
      { type: 'box', pos: [-0.72, 0.45, 0.34], size: [0.68, 0.78, 0.03], color: '#cbd5e1', label: 'บานตู้ซ้าย' },
      { type: 'box', pos: [0.0, 0.45, 0.34], size: [0.68, 0.78, 0.03], color: '#cbd5e1', label: 'บานตู้กลาง' },
      { type: 'box', pos: [0.72, 0.45, 0.34], size: [0.68, 0.78, 0.03], color: '#cbd5e1', label: 'บานตู้ขวา' },
      { type: 'box', pos: [0.58, 0.965, 0.0], size: [0.66, 0.03, 0.44], color: '#94a3b8', label: 'ซิงค์ล้างจาน' },
      { type: 'box', pos: [0.58, 1.14, -0.22], size: [0.05, 0.32, 0.05], color: '#cbd5e1', label: 'ก๊อกน้ำ' },
      { type: 'box', pos: [0.58, 1.28, -0.14], size: [0.05, 0.05, 0.18], color: '#cbd5e1', label: '' },
      { type: 'box', pos: [-0.62, 0.97, 0.0], size: [0.64, 0.04, 0.46], color: '#1e293b', label: 'เตาไฟฟ้า 2 หัว' },
      { type: 'box', pos: [0, 1.38, -0.31], size: [2.44, 0.85, 0.04], color: '#f1f5f9', label: 'ผนังกันเปื้อน' },
      { type: 'box', pos: [-0.32, 1.92, -0.14], size: [1.65, 0.62, 0.36], color: '#dbeafe', label: 'ตู้ลอย (Wall Cabinet)' },
      { type: 'box', pos: [-0.62, 1.62, -0.06], size: [0.66, 0.12, 0.42], color: '#64748b', label: 'เครื่องดูดควัน' },
    ];
  }
  if (preset === 'room') {
    return [
      { type: 'box', pos: [0, 0.02, 0], size: [3.2, 0.04, 2.4], color: '#cbd5e1', label: 'พื้นห้อง' },
      { type: 'box', pos: [0, 1.1, -1.18], size: [3.2, 2.2, 0.06], color: '#e2e8f0', label: 'ผนังหลัง' },
      { type: 'box', pos: [-1.58, 1.1, 0], size: [0.06, 2.2, 2.4], color: '#f1f5f9', label: 'ผนังซ้าย' },
      { type: 'box', pos: [-0.2, 0.74, -0.65], size: [1.5, 0.06, 0.72], color: '#d97706', label: 'โต๊ะทำงานไม้' },
      { type: 'box', pos: [-0.88, 0.37, -0.65], size: [0.07, 0.74, 0.66], color: '#334155', label: '' },
      { type: 'box', pos: [0.48, 0.37, -0.65], size: [0.07, 0.74, 0.66], color: '#334155', label: '' },
      { type: 'box', pos: [-0.2, 1.06, -0.82], size: [0.68, 0.42, 0.04], color: '#1e293b', label: 'จอมอนิเตอร์' },
      { type: 'box', pos: [1.05, 0.9, -0.92], size: [0.65, 1.75, 0.36], color: '#94a3b8', label: 'ชั้นวางหนังสือ' },
    ];
  }
  if (preset === 'house') {
    return [
      { type: 'box', pos: [0, 0.08, 0], size: [3.4, 0.16, 2.6], color: '#94a3b8', label: 'ฐานบ้าน' },
      { type: 'box', pos: [-0.35, 0.96, 0], size: [2.2, 1.6, 1.9], color: '#f8fafc', label: 'ตัวบ้านชั้น 1' },
      { type: 'box', pos: [0.95, 0.76, 0.1], size: [0.95, 1.2, 1.6], color: '#cbd5e1', label: 'โรงจอดรถ' },
      { type: 'box', pos: [-0.15, 1.88, 0], size: [2.65, 0.18, 2.25], color: '#334155', label: 'หลังคาโมเดิร์น' },
      { type: 'box', pos: [-0.75, 0.96, 0.96], size: [0.75, 0.72, 0.04], color: '#38bdf8', label: 'หน้าต่างกระจก' },
      { type: 'box', pos: [0.18, 0.66, 0.96], size: [0.46, 1.0, 0.05], color: '#92400e', label: 'ประตูหลัก' },
    ];
  }
  if (preset === 'cube') {
    return [{ type: 'box', pos: [0, 0.6, 0], size: [1.2, 1.2, 1.2], color: '#6366f1', label: 'Cube' }];
  }
  return [
    { type: 'box', pos: [0, 0.5, 0], size: [1.1, 1.0, 1.1], color: '#38bdf8', label: 'Prisma Core' },
    { type: 'box', pos: [0, 1.25, 0], size: [0.65, 0.5, 0.65], color: '#818cf8', label: 'Top Prism' },
  ];
}

function shadeHexColor(hex, factor) {
  const clean = (hex || '#94a3b8').replace('#', '');
  const full = clean.length === 3 ? clean.split('').map(c => c + c).join('') : clean;
  const num = parseInt(full, 16);
  if (isNaN(num)) return '#94a3b8';
  const r = Math.min(255, Math.max(0, Math.round(((num >> 16) & 255) * factor)));
  const g = Math.min(255, Math.max(0, Math.round(((num >> 8) & 255) * factor)));
  const b = Math.min(255, Math.max(0, Math.round((num & 255) * factor)));
  return `rgb(${r},${g},${b})`;
}

function buildBoxPolygons(obj) {
  const [cx, cy, cz] = obj.pos || [0, 0, 0];
  const [w, h, d] = obj.size || [1, 1, 1];
  const hw = w / 2, hh = h / 2, hd = d / 2;
  const v = [
    [cx - hw, cy - hh, cz - hd], [cx + hw, cy - hh, cz - hd],
    [cx + hw, cy + hh, cz - hd], [cx - hw, cy + hh, cz - hd],
    [cx - hw, cy - hh, cz + hd], [cx + hw, cy - hh, cz + hd],
    [cx + hw, cy + hh, cz + hd], [cx - hw, cy + hh, cz + hd],
  ];
  const col = obj.color || '#cbd5e1';
  // 6 faces with directional SketchUp shading (Top bright, Front medium, Sides darker)
  return [
    { pts: [v[3], v[2], v[6], v[7]], color: shadeHexColor(col, 1.12), label: obj.label || '' }, // Top
    { pts: [v[4], v[5], v[6], v[7]], color: shadeHexColor(col, 0.96), label: '' }, // Front (+Z)
    { pts: [v[0], v[1], v[2], v[3]], color: shadeHexColor(col, 0.80), label: '' }, // Back (-Z)
    { pts: [v[1], v[5], v[6], v[2]], color: shadeHexColor(col, 0.86), label: '' }, // Right (+X)
    { pts: [v[0], v[4], v[7], v[3]], color: shadeHexColor(col, 0.74), label: '' }, // Left (-X)
    { pts: [v[0], v[1], v[5], v[4]], color: shadeHexColor(col, 0.62), label: '' }, // Bottom
  ];
}

drawModel3DFrame = function() {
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
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';

  // SketchUp-style soft studio sky/ground gradient background
  const bgGrad = ctx.createLinearGradient(0, 0, 0, h);
  if (isLight) {
    bgGrad.addColorStop(0, '#dbeafe'); bgGrad.addColorStop(0.55, '#f8fafc'); bgGrad.addColorStop(1, '#e2e8f0');
  } else {
    bgGrad.addColorStop(0, '#0f172a'); bgGrad.addColorStop(0.6, '#131b2e'); bgGrad.addColorStop(1, '#0b101d');
  }
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, w, h);

  const cosY = Math.cos(prismaModel3D.rotY), sinY = Math.sin(prismaModel3D.rotY);
  const cosX = Math.cos(prismaModel3D.rotX), sinX = Math.sin(prismaModel3D.rotX);
  const scaleBase = Math.min(w, h) * 0.24 * prismaModel3D.zoom;

  const proj = ([x, y, z]) => {
    const x1 = x * cosY - z * sinY, z1 = x * sinY + z * cosY;
    const y2 = (y - 0.75) * cosX - z1 * sinX, z2 = (y - 0.75) * sinX + z1 * cosX;
    const fov = 7.2;
    const f = fov / (fov + z2 + 3.2);
    return { sx: w / 2 + prismaModel3D.panX + x1 * scaleBase * f, sy: h / 2 + prismaModel3D.panY - y2 * scaleBase * f, depth: z2 };
  };

  // 1. SketchUp Architectural Ground Grid (y = 0)
  ctx.strokeStyle = isLight ? 'rgba(15,23,42,0.10)' : 'rgba(148,163,184,0.14)';
  ctx.lineWidth = 1;
  for (let g = -3; g <= 3; g += 0.5) {
    const a = proj([g, 0, -3]), b = proj([g, 0, 3]);
    ctx.beginPath(); ctx.moveTo(a.sx, a.sy); ctx.lineTo(b.sx, b.sy); ctx.stroke();
    const c1 = proj([-3, 0, g]), d1 = proj([3, 0, g]);
    ctx.beginPath(); ctx.moveTo(c1.sx, c1.sy); ctx.lineTo(d1.sx, d1.sy); ctx.stroke();
  }

  // 2. Classic SketchUp RGB Origin Axes (Red=X, Blue=Y/Up, Green=Z)
  const o0 = proj([0, 0, 0]);
  [
    { to: proj([2.6, 0, 0]), col: '#ef4444' },
    { to: proj([0, 2.2, 0]), col: '#3b82f6' },
    { to: proj([0, 0, 2.6]), col: '#22c55e' },
  ].forEach(ax => {
    ctx.beginPath(); ctx.moveTo(o0.sx, o0.sy); ctx.lineTo(ax.to.sx, ax.to.sy);
    ctx.strokeStyle = ax.col; ctx.lineWidth = 1.8; ctx.stroke();
  });

  // 3. Collect Solid Objects (AI `objects_json` > Preset SketchUp Scene > Auto-fitted raw vertices fallback)
  let objs = (Array.isArray(prismaModel3D.objects) && prismaModel3D.objects.length)
    ? prismaModel3D.objects
    : (prismaModel3D.preset === 'custom' && prismaModel3D.customVerts.length ? [] : getSketchUpPresetObjects(prismaModel3D.preset || 'kitchen'));

  if (objs.length) {
    const allPolys = [];
    objs.forEach(o => buildBoxPolygons(o).forEach(poly => {
      const pp = poly.pts.map(proj);
      const avgDepth = pp.reduce((s, p) => s + p.depth, 0) / pp.length;
      allPolys.push({ pp, color: poly.color, depth: avgDepth, label: poly.label });
    }));
    // Painter's algorithm: draw farthest faces first!
    allPolys.sort((a, b) => b.depth - a.depth);
    const stMode = prismaModel3D.style || 'shaded';
    allPolys.forEach(poly => {
      ctx.save();
      ctx.beginPath();
      poly.pp.forEach((p, idx) => { if (idx === 0) ctx.moveTo(p.sx, p.sy); else ctx.lineTo(p.sx, p.sy); });
      ctx.closePath();
      if (stMode === 'shaded') {
        ctx.fillStyle = poly.color;
        ctx.fill();
      } else if (stMode === 'xray') {
        ctx.globalAlpha = 0.38;
        ctx.fillStyle = poly.color;
        ctx.fill();
        ctx.globalAlpha = 1;
      }
      ctx.strokeStyle = isLight ? '#1e293b' : 'rgba(15,23,42,0.85)';
      ctx.lineWidth = stMode === 'wireframe' ? 1.5 : 1.15;
      if (stMode === 'wireframe') ctx.strokeStyle = '#38bdf8';
      ctx.stroke();
      ctx.restore();
    });
  } else if (prismaModel3D.customVerts.length) {
    // Auto-normalize raw vertices AND auto-connect edges so AI raw vertices NEVER render as bare white dots!
    const rawV = prismaModel3D.customVerts;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity, minZ = Infinity, maxZ = -Infinity;
    rawV.forEach(([x, y, z]) => {
      minX = Math.min(minX, x); maxX = Math.max(maxX, x);
      minY = Math.min(minY, y); maxY = Math.max(maxY, y);
      minZ = Math.min(minZ, z); maxZ = Math.max(maxZ, z);
    });
    const span = Math.max(0.001, maxX - minX, maxY - minY, maxZ - minZ);
    const normV = rawV.map(([x, y, z]) => [((x - (minX + maxX) / 2) / span) * 2.2, ((y - minY) / span) * 1.8, ((z - (minZ + maxZ) / 2) / span) * 2.2]);
    const pts = normV.map(proj);
    let edges = Array.isArray(prismaModel3D.customEdges) && prismaModel3D.customEdges.length ? prismaModel3D.customEdges : [];
    if (!edges.length) {
      // Auto-connect each vertex to its 3 nearest neighbors so it forms a visible 3D solid wireframe!
      for (let i = 0; i < normV.length; i++) {
        const dists = normV.map((v2, j) => ({ j, d: i === j ? Infinity : Math.hypot(normV[i][0] - v2[0], normV[i][1] - v2[1], normV[i][2] - v2[2]) }));
        dists.sort((a, b) => a.d - b.d);
        dists.slice(0, 3).forEach(nb => edges.push([i, nb.j]));
      }
    }
    ctx.strokeStyle = '#38bdf8'; ctx.lineWidth = 1.8;
    edges.forEach(([i, j]) => {
      if (!pts[i] || !pts[j]) return;
      ctx.beginPath(); ctx.moveTo(pts[i].sx, pts[i].sy); ctx.lineTo(pts[j].sx, pts[j].sy); ctx.stroke();
    });
  }
};

// Sync AI `objects` & `style` from server stage_state
const _origSyncStageV65 = typeof syncStageFromServer === 'function' ? syncStageFromServer : null;
