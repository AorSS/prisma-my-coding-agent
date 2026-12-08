/* Modular part 2 extracted from views/stage-model3d-view.js */
function exitPrismaFolderDrilldown() {
  prisma3D.focusedFolder = '';
  const bc = document.getElementById('prismaMapBreadcrumb');
  if (bc) bc.style.display = 'none';
  resetPrisma3DView();
  loadPrisma3DMapData(false);
}

function enterPrismaFolderDrilldown(folderName) {
  prisma3D.focusedFolder = folderName || '';
  const bc = document.getElementById('prismaMapBreadcrumb');
  const lbl = document.getElementById('prismaMapCrumbLbl');
  if (bc) bc.style.display = 'inline-flex';
  if (lbl) lbl.textContent = 'โฟลเดอร์: ' + (folderName === 'root' ? 'root/' : folderName + '/');
  resetPrisma3DView();
  prisma3D.zoom = 1.12;
  loadPrisma3DMapData(false);
}

loadPrisma3DMapData = async function(showToast) {
  try {
    const activeSid = (lastStateCache && lastStateCache.session_id) || '';
    const filterProf = prismaStageFilterProfile || ((lastStateCache && lastStateCache.active_profile) || '');
    const qs = new URLSearchParams();
    if (activeSid) qs.set('session_id', activeSid);
    if (filterProf) qs.set('profile', filterProf);
    if (prisma3D.focusedFolder) qs.set('folder', prisma3D.focusedFolder);

    const data = await api('/api/workspace/file-map?' + qs.toString());
    const clusters = data.clusters || [];
    const touched = data.touched || [];
    prisma3D.touchedMap = {};
    touched.forEach(t => { prisma3D.touchedMap[t.path] = t; });

    prisma3D.clusters = [];
    prisma3D.nodes = [];
    prisma3D.links = [];

    if (prisma3D.focusedFolder && clusters.length) {
      // DRILL-DOWN MODE: Show EVERY file in this folder arranged in a spacious 3D showcase grid/spiral!
      const c = clusters[0];
      const files = c.files || [];
      prisma3D.clusters.push({ folder: c.folder, total_files: c.total_files || files.length, x: 0, y: 0, z: 0, count: files.length });
      const isMob3D = window.innerWidth <= 860;
      const cols = isMob3D ? Math.max(2, Math.min(3, Math.ceil(Math.sqrt(files.length)))) : Math.max(3, Math.ceil(Math.sqrt(files.length)));
      const spacingX = isMob3D ? 156 : 165, spacingZ = isMob3D ? 148 : 155;
      files.forEach((f, idx) => {
        const col = idx % cols;
        const row = Math.floor(idx / cols);
        const fx = (col - (cols - 1) / 2) * spacingX;
        const fz = (row - Math.floor((files.length - 1) / cols) / 2) * spacingZ;
        const fy = Math.sin(idx * 0.65) * 18;
        const tInfo = prisma3D.touchedMap[f.path] || null;
        prisma3D.nodes.push({
          name: f.name, path: f.path, folder: c.folder, ext: f.ext || '', clusterIdx: 0,
          x: fx, y: fy, z: fz,
          status: tInfo ? tInfo.status : 'idle',
          profile: tInfo ? tInfo.profile : '',
          diff: tInfo ? tInfo.diff : '',
        });
      });
    } else {
      // OVERVIEW MODE: Spacious 3D Folder Islands — wide separation so ZERO overlap!
      const cCount = Math.max(1, clusters.length);
      const radius = cCount <= 4 ? 290 : Math.min(460, 240 + cCount * 32);
      clusters.forEach((c, ci) => {
        const ang = (ci / cCount) * Math.PI * 2;
        const cx = cCount === 1 ? 0 : Math.cos(ang) * radius;
        const cz = cCount === 1 ? 0 : Math.sin(ang) * radius;
        const cy = ((ci % 3) - 1) * 95;
        prisma3D.clusters.push({ folder: c.folder, total_files: c.total_files || (c.files || []).length, x: cx, y: cy, z: cz, count: (c.files || []).length });
        // In Overview mode, show up to 3 spacious orbiting files around each 3D Folder Island
        const allF = c.files || [];
        const hotF = allF.filter(f => prisma3D.touchedMap[f.path]);
        const previewF = [...hotF, ...allF.filter(f => !prisma3D.touchedMap[f.path])].slice(0, 3);
        previewF.forEach((f, fi) => {
          const fa = (fi / Math.max(1, previewF.length)) * Math.PI * 2 + ci * 0.7;
          const fr = 102;
          const tInfo = prisma3D.touchedMap[f.path] || null;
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

    // Links: connect hot/touched files across folders + subtle hub links
    const hotNodes = prisma3D.nodes.filter(n => n.status !== 'idle');
    for (let i = 0; i < hotNodes.length - 1; i++) {
      prisma3D.links.push({ a: hotNodes[i], b: hotNodes[i + 1], hot: true });
    }
    const st = document.getElementById('prismaMapStats');
    if (st) {
      st.textContent = prisma3D.focusedFolder
        ? `${prisma3D.focusedFolder}/ · ${prisma3D.nodes.length} files`
        : `${clusters.length} folder(s) · Click a folder to view all files`;
    }
    if (showToast) toast('3D map refreshed', 'ok');
  } catch (e) {
    if (showToast) toast(e.message || 'Failed to load 3D map', 'err');
  }
};

// Draw Detailed 3D Frosted Glass Folder Islands + Modern Document Crystal Cards (v237)!
drawPrisma3DFrame = function() {
  const canvas = document.getElementById('prisma3DCanvas');
  if (!canvas || !prisma3D.open) return;
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 10 || rect.height < 10) return;
  const dpr = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(rect.width * dpr) || canvas.height !== Math.round(rect.height * dpr)) {
    canvas.width = Math.round(rect.width * dpr);
    canvas.height = Math.round(rect.height * dpr);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = rect.width, h = rect.height;
  ctx.clearRect(0, 0, w, h);

  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  prisma3D.t += 0.02;
  if (!prisma3D.dragging && !prisma3D.spinPaused) prisma3D.rotY += 0.0011;

  // 0. Atmospheric Studio / Nebula Backdrop
  const bgGrd = ctx.createRadialGradient(w * 0.5, h * 0.38, 12, w * 0.5, h * 0.5, Math.max(w, h) * 0.78);
  if (isLight) {
    bgGrd.addColorStop(0, 'rgba(238, 242, 255, 0.92)');
    bgGrd.addColorStop(0.55, 'rgba(244, 246, 252, 0.96)');
    bgGrd.addColorStop(1, 'rgba(232, 237, 250, 1)');
  } else {
    bgGrd.addColorStop(0, 'rgba(24, 30, 56, 0.96)');
    bgGrd.addColorStop(0.55, 'rgba(11, 15, 28, 0.98)');
    bgGrd.addColorStop(1, 'rgba(7, 10, 18, 1)');
  }
  ctx.fillStyle = bgGrd;
  ctx.fillRect(0, 0, w, h);

  // 1. Iron Man JARVIS Perspective 3D Holographic Radar & Grid
  ctx.strokeStyle = isLight ? 'rgba(99,102,241,0.065)' : 'rgba(99,102,241,0.09)';
  ctx.lineWidth = 1;
  for (let g = -360; g <= 360; g += 90) {
    const p1 = project3D(g, 165, -360, w, h), p2 = project3D(g, 165, 360, w, h);
    ctx.beginPath(); ctx.moveTo(p1.sx, p1.sy); ctx.lineTo(p2.sx, p2.sy); ctx.stroke();
    const p3 = project3D(-360, 165, g, w, h), p4 = project3D(360, 165, g, w, h);
    ctx.beginPath(); ctx.moveTo(p3.sx, p3.sy); ctx.lineTo(p4.sx, p4.sy); ctx.stroke();
  }
  [145, 255, 360].forEach((rad, rIdx) => {
    ctx.beginPath();
    for (let a = 0; a <= 48; a++) {
      const ang = (a / 48) * Math.PI * 2;
      const pt = project3D(Math.cos(ang) * rad, 165, Math.sin(ang) * rad, w, h);
      if (a === 0) ctx.moveTo(pt.sx, pt.sy);
      else ctx.lineTo(pt.sx, pt.sy);
    }
    ctx.strokeStyle = isLight
      ? `rgba(99,102,241,${0.15 - rIdx * 0.035})`
      : `rgba(56,189,248,${0.20 - rIdx * 0.045})`;
    ctx.setLineDash(rIdx === 1 ? [6, 6] : []);
    ctx.lineWidth = rIdx === 0 ? 1.4 : 1;
    ctx.stroke();
    ctx.setLineDash([]);
  });

  // Holographic Core Aura
  const coreP = project3D(0, 10, 0, w, h);
  const coreGrd = ctx.createRadialGradient(coreP.sx, coreP.sy, 6, coreP.sx, coreP.sy, Math.max(120, 195 * coreP.scale));
  coreGrd.addColorStop(0, isLight ? 'rgba(99,102,241,0.16)' : 'rgba(99,102,241,0.22)');
  coreGrd.addColorStop(0.5, isLight ? 'rgba(139,92,246,0.06)' : 'rgba(56,189,248,0.09)');
  coreGrd.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = coreGrd;
  ctx.beginPath(); ctx.arc(coreP.sx, coreP.sy, Math.max(120, 195 * coreP.scale), 0, Math.PI * 2); ctx.fill();

  // 2. Depth-sorted 3D Frosted Glass Folder Islands (Overview mode)
  prisma3D.projectedFolders = [];
  const clusterScreenByIdx = {};
  if (!prisma3D.focusedFolder) {
    const pClusters = prisma3D.clusters.map((c, idx) => ({ c, idx, p: project3D(c.x, c.y, c.z, w, h) }));
    pClusters.forEach(item => { clusterScreenByIdx[item.idx] = item.p; });
    pClusters.sort((a, b) => b.p.depth - a.p.depth);
    prisma3D.projectedFolders = pClusters;
    pClusters.forEach(({ c, p }) => {
      const bw = Math.max(66, 92 * p.scale);
      const bh = Math.max(42, 58 * p.scale);
      const x = p.sx - bw / 2, y = p.sy - bh / 2;

      ctx.save();
      // Soft Holographic Pedestal Beam to floor
      const floorP = project3D(c.x, 165, c.z, w, h);
      const beamGrd = ctx.createLinearGradient(p.sx, p.sy + bh / 2, floorP.sx, floorP.sy);
      beamGrd.addColorStop(0, isLight ? 'rgba(99,102,241,0.22)' : 'rgba(56,189,248,0.30)');
      beamGrd.addColorStop(1, 'rgba(99,102,241,0.01)');
      ctx.strokeStyle = beamGrd;
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(p.sx, p.sy + bh / 2); ctx.lineTo(floorP.sx, floorP.sy); ctx.stroke();
      ctx.beginPath(); ctx.ellipse(floorP.sx, floorP.sy, 16 * p.scale, 5 * p.scale, 0, 0, Math.PI * 2);
      ctx.strokeStyle = isLight ? 'rgba(99,102,241,0.24)' : 'rgba(56,189,248,0.34)';
      ctx.stroke();

      // Soft drop shadow + Rounded 3D Frosted Glass Folder Island
      ctx.shadowColor = isLight ? 'rgba(79,70,229,0.16)' : 'rgba(0,0,0,0.48)';
      ctx.shadowBlur = 16;
      ctx.shadowOffsetY = 6;
      ctx.beginPath();
      ctx.roundRect(x, y, bw, bh, 12);
      const grad = ctx.createLinearGradient(x, y, x + bw, y + bh);
      grad.addColorStop(0, isLight ? 'rgba(255,255,255,0.96)' : 'rgba(30,41,68,0.94)');
      grad.addColorStop(1, isLight ? 'rgba(238,242,255,0.94)' : 'rgba(18,24,44,0.94)');
      ctx.fillStyle = grad;
      ctx.fill();
      ctx.shadowBlur = 0;
      ctx.shadowOffsetY = 0;

      // Glowing Top Indigo-Cyan Accent Bar
      ctx.beginPath();
      ctx.roundRect(x + 8, y + 4, bw - 16, 3.5, 2);
      const topGrd = ctx.createLinearGradient(x, y, x + bw, y);
      topGrd.addColorStop(0, '#6366f1');
      topGrd.addColorStop(1, '#38bdf8');
      ctx.fillStyle = topGrd;
      ctx.fill();

      ctx.beginPath();
      ctx.roundRect(x, y, bw, bh, 12);
      ctx.strokeStyle = isLight ? 'rgba(99,102,241,0.32)' : 'rgba(129,140,248,0.45)';
      ctx.lineWidth = 1.4;
      ctx.stroke();

      // Folder Title & Crisp Pill Count
      const fTitle = (c.folder === 'root' ? 'root/' : c.folder + '/');
      const shortF = fTitle.length > 13 ? fTitle.slice(0, 11) + '…/' : fTitle;
      ctx.font = `700 ${Math.max(11, Math.round(12.5 * p.scale))}px Inter, sans-serif`;
      ctx.fillStyle = isLight ? '#1e1b4b' : '#f8fafc';
      ctx.textAlign = 'center';
      ctx.fillText(shortF, p.sx, p.sy + 1);
      ctx.font = `600 ${Math.max(9.5, Math.round(10.5 * p.scale))}px Inter, sans-serif`;
      ctx.fillStyle = isLight ? '#5b52f6' : '#7dd3fc';
      ctx.fillText(`${c.total_files || c.count} files`, p.sx, p.sy + 16 * Math.min(1.15, p.scale));
      ctx.restore();
    });
  }

  // 3. Draw Folder-to-File Orbit Tethers + Fiber-Optic Links + Animated Energy Pulses
  const projected = prisma3D.nodes.map(n => ({ node: n, p: project3D(n.x, n.y, n.z, w, h) }));
  if (!prisma3D.focusedFolder) {
    projected.forEach(({ node, p }) => {
      const cp = clusterScreenByIdx[node.clusterIdx];
      if (!cp) return;
      ctx.save();
      ctx.beginPath();
      ctx.moveTo(cp.sx, cp.sy);
      ctx.quadraticCurveTo((cp.sx + p.sx) / 2, Math.min(cp.sy, p.sy) - 14, p.sx, p.sy);
      ctx.strokeStyle = isLight ? 'rgba(99,102,241,0.16)' : 'rgba(129,140,248,0.22)';
      ctx.lineWidth = 1.1;
      ctx.stroke();
      ctx.restore();
    });
  }
  prisma3D.links.forEach((lk, lIdx) => {
    const pa = project3D(lk.a.x, lk.a.y, lk.a.z, w, h);
    const pb = project3D(lk.b.x, lk.b.y, lk.b.z, w, h);
    const cx = (pa.sx + pb.sx) / 2;
    const cy = (pa.sy + pb.sy) / 2 - 28;
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(pa.sx, pa.sy);
    ctx.quadraticCurveTo(cx, cy, pb.sx, pb.sy);
    const grad = ctx.createLinearGradient(pa.sx, pa.sy, pb.sx, pb.sy);
    grad.addColorStop(0, '#38bdf8'); grad.addColorStop(0.5, '#a855f7'); grad.addColorStop(1, '#6366f1');
    ctx.strokeStyle = grad; ctx.lineWidth = 2.2; ctx.stroke();

    const u = (prisma3D.t * 0.45 + lIdx * 0.23) % 1;
    const inv = 1 - u;
    const px = inv * inv * pa.sx + 2 * inv * u * cx + u * u * pb.sx;
    const py = inv * inv * pa.sy + 2 * inv * u * cy + u * u * pb.sy;
    ctx.beginPath();
    ctx.arc(px, py, 3.2, 0, Math.PI * 2);
    ctx.fillStyle = '#e0f2fe';
    ctx.shadowColor = '#38bdf8';
    ctx.shadowBlur = 8;
    ctx.fill();
    ctx.restore();
  });

  // 4. Depth-sorted Modern 3D Document File Cards + Frosted Pill Labels
  projected.sort((a, b) => b.p.depth - a.p.depth);
  prisma3D.projectedNodes = projected;

  const isNarrow3D = w < 520;
  const placedLabels = (prisma3D.projectedFolders || []).map(({ p }) => ({
    l: p.sx - Math.max(36, 52 * p.scale),
    r: p.sx + Math.max(36, 52 * p.scale),
    t: p.sy - Math.max(24, 34 * p.scale),
    b: p.sy + Math.max(24, 34 * p.scale),
  }));
  projected.forEach(({ node, p }) => {
    const isHot = node.status !== 'idle';
    const isDrill = !!prisma3D.focusedFolder;
    const cw = Math.max(32, (isDrill ? 52 : 36) * p.scale);
    const ch = Math.max(38, (isDrill ? 60 : 42) * p.scale);
    const x = p.sx - cw / 2, y = p.sy - ch / 2;
    const accent = isHot ? (node.status === 'editing' ? '#c084fc' : '#38bdf8') : getExtColor(node.ext);

    ctx.save();
    if (isHot) {
      const pulse = 1 + Math.sin(prisma3D.t * 3.2) * 0.22;
      ctx.beginPath();
      ctx.arc(p.sx, p.sy, Math.max(cw, ch) * 0.72 * pulse, 0, Math.PI * 2);
      ctx.strokeStyle = accent; ctx.lineWidth = 2; ctx.stroke();
    }
    // Modern Rounded Document Card with soft elevation shadow
    ctx.shadowColor = isLight ? 'rgba(15,23,42,0.12)' : 'rgba(0,0,0,0.45)';
    ctx.shadowBlur = 12;
    ctx.shadowOffsetY = 4;
    ctx.beginPath();
    ctx.roundRect(x, y, cw, ch, 10);
    ctx.fillStyle = isLight ? 'rgba(255,255,255,0.97)' : 'rgba(22,29,48,0.95)';
    ctx.fill();
    ctx.shadowBlur = 0;
    ctx.shadowOffsetY = 0;
    ctx.strokeStyle = isHot ? accent : (isLight ? 'rgba(99,102,241,0.22)' : 'rgba(148,163,184,0.25)');
    ctx.lineWidth = isHot ? 2 : 1.2;
    ctx.stroke();

    // Top Colored Header Ribbon + Crisp Extension Pill Badge
    ctx.beginPath();
    ctx.roundRect(x + 4, y + 4, cw - 8, Math.max(13, ch * 0.34), 6);
    ctx.fillStyle = accent;
    ctx.fill();
    const extLbl = (node.ext || 'FILE').toUpperCase().slice(0, 4);
    ctx.font = `800 ${Math.max(8, Math.round(9.5 * p.scale))}px Inter, monospace`;
    ctx.fillStyle = '#ffffff';
    ctx.textAlign = 'center';
    ctx.fillText(extLbl, p.sx, y + 4 + Math.max(10, ch * 0.24));

    // Clean mini code lines inside lower half
    ctx.fillStyle = isLight ? 'rgba(100,116,139,0.28)' : 'rgba(148,163,184,0.32)';
    ctx.beginPath();
    ctx.roundRect(x + 6, y + ch * 0.54, (cw - 12) * 0.85, 2.5, 1.5);
    ctx.roundRect(x + 6, y + ch * 0.70, (cw - 12) * 0.58, 2.5, 1.5);
    ctx.fill();

    // Frosted Pill Filename Label cleanly below card
    const maxLen = isNarrow3D ? 14 : 22;
    const shortName = node.name.length > maxLen ? node.name.slice(0, maxLen - 2) + '…' : node.name;
    const lblY = y + ch + 14;
    ctx.font = `${isHot || isDrill ? '700' : '600'} ${Math.max(10, Math.round((isDrill ? 11.5 : 10.5) * p.scale))}px Inter, monospace`;
    const tw = ctx.measureText(shortName).width;
    const pillW = tw + 12, pillH = 18;
    const estRect = { l: p.sx - pillW / 2, r: p.sx + pillW / 2, t: lblY - 12, b: lblY + 6 };
    const overlaps = (!isDrill && !isHot) && placedLabels.some(b => !(estRect.r < b.l || estRect.l > b.r || estRect.b < b.t || estRect.t > b.b));
    if (!overlaps) {
      placedLabels.push(estRect);
      ctx.beginPath();
      ctx.roundRect(p.sx - pillW / 2, lblY - 12, pillW, pillH, 9);
      ctx.fillStyle = isLight ? 'rgba(255,255,255,0.92)' : 'rgba(15,23,42,0.88)';
      ctx.fill();
      ctx.strokeStyle = isLight ? 'rgba(99,102,241,0.16)' : 'rgba(148,163,184,0.22)';
      ctx.lineWidth = 1;
      ctx.stroke();
      ctx.fillStyle = isLight ? '#0f172a' : '#f1f5f9';
      ctx.textAlign = 'center';
      ctx.fillText(shortName, p.sx, lblY + 1);
    }

    if (isHot) {
      ctx.font = '700 10px Inter, sans-serif';
      ctx.fillStyle = accent;
      ctx.fillText(`@${node.profile || 'ai'} ${node.status === 'editing' ? 'กำลังแก้' : 'กำลังอ่าน'}`, p.sx, y - 7);
    }
    ctx.restore();
  });
};

// Support clicking BOTH 3D File Cards AND 3D Folder Boxes (Drill-Down)!
(function bindPrisma3DFolderClick() {
  // v237: Unified mouse click & mobile touch tap handled by window.handlePrisma3DMapTap in stage-3d-inspector-view.js
})();

// Scope Present Board artifacts strictly to active Session + Profile Filter!
const _origGetStageArtsV62 = typeof getActiveStageArtifacts === 'function' ? getActiveStageArtifacts : null;
getActiveStageArtifacts = function() {
  const all = _origGetStageArtsV62 ? _origGetStageArtsV62() : [];
  const activeSid = (lastStateCache && lastStateCache.session_id) || '';
  return all.filter(it => {
    if (it.session_id && activeSid && it.session_id !== activeSid) return false;
    return true;
  });
};


// === PRISMA v63: MESSAGE-SYNCED 3D MAP (CLICK ANY BOT MESSAGE -> SYNC 3D MAP TO ITS EXPLORED FOLDER/FILES!) ===
prisma3D.syncedMsgIndex = null;
prisma3D.scanRoot = '';
prisma3D.isExternalRoot = false;

