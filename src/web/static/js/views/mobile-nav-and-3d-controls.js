/* Modular part 3 extracted from views/stage-3d-map-view.js */
async function switchTopSession(sid) {
  if (!sid) return;
  saveActiveRoomDraft();
  if (prismaVoice.open && typeof _flushVoiceTurnToSession === 'function') {
    await _flushVoiceTurnToSession();
  }
  if (typeof selectSession === 'function') {
    await selectSession(sid);
  } else {
    if (window.PrismaUX) window.PrismaUX.showChatSkeleton();
    await api('/api/sessions/' + encodeURIComponent(sid) + '/resume', { method: 'POST' });
    if (typeof refreshState === 'function') await refreshState();
  }
  renderVoiceOverlayMessages();
  if (prismaVoice.open && typeof startNativeGeminiLive === 'function') {
    const prof = (lastStateCache && lastStateCache.active_profile) || 'prisma';
    startNativeGeminiLive(prof);
  }
}

// === TRUE 3D ROTATABLE + PANNABLE + ZOOMABLE FOLDER-CLUSTER FILE MAP ===
const prisma3D = {
  open: false,
  autoOpenedRunId: '',
  clusters: [],
  nodes: [],
  links: [],
  touchedMap: {},
  rotX: -0.32,
  rotY: 0.42,
  panX: 0,
  panY: 0,
  zoom: 1.0,
  dragging: false,
  dragMode: 'rotate',
  lastX: 0,
  lastY: 0,
  dragMoved: false,
  projectedNodes: [],
  animFrame: null,
  t: 0,
};

function syncMobileBottomNav() {
  const isStageOpen = !!(typeof prisma3D !== 'undefined' && prisma3D.open);
  const sbOpen = !!document.getElementById('sidebar')?.classList.contains('open');
  const smOpen = !!document.getElementById('settingsModalOverlay')?.classList.contains('open');
  const setAct = (id, on) => { const el = document.getElementById(id); if (el) el.classList.toggle('active', !!on); };
  setAct('mNavSettings', smOpen);
  setAct('mNavSessions', !smOpen && sbOpen);
  setAct('mNavStage', !smOpen && !sbOpen && isStageOpen);
  setAct('mNavChat', !smOpen && !sbOpen && !isStageOpen);
}

function mobileNavAction(action) {
  const closeSbIfOpen = () => {
    const sb = document.getElementById('sidebar');
    if (sb && sb.classList.contains('open') && typeof toggleSidebarMobile === 'function') {
      toggleSidebarMobile(false);
    }
  };
  if (action === 'chat') {
    closeSbIfOpen();
    if (typeof closeSettingsModal === 'function') closeSettingsModal();
    if (typeof switchTab === 'function') switchTab('chat', document.getElementById('navBtnChat'));
    togglePrisma3DMap(false);
  } else if (action === 'stage') {
    closeSbIfOpen();
    if (typeof closeSettingsModal === 'function') closeSettingsModal();
    if (typeof switchTab === 'function') switchTab('chat', document.getElementById('navBtnChat'));
    togglePrisma3DMap(true);
  } else if (action === 'sessions') {
    if (typeof closeSettingsModal === 'function') closeSettingsModal();
    if (typeof toggleSidebarMobile === 'function') toggleSidebarMobile();
  } else if (action === 'voice') {
    closeSbIfOpen();
    if (typeof openPrismaVoiceMode === 'function') openPrismaVoiceMode();
  } else if (action === 'settings') {
    closeSbIfOpen();
    if (typeof openSettingsModal === 'function') openSettingsModal('models');
  }
  setTimeout(syncMobileBottomNav, 40);
}

function togglePrisma3DMap(forceOpen) {
  const wrap = document.getElementById('prismaSplitWrap');
  const btn = document.getElementById('btnToggle3DMap');
  if (!wrap) return;
  prisma3D.open = (typeof forceOpen === 'boolean') ? forceOpen : !prisma3D.open;
  wrap.classList.toggle('map-closed', !prisma3D.open);
  if (btn) btn.classList.toggle('active', prisma3D.open);
  if (prisma3D.open) {
    loadPrisma3DMapData(false);
    startPrisma3DLoop();
  }
  syncMobileBottomNav();
}

function zoomPrisma3D(factor) {
  prisma3D.zoom = Math.max(0.45, Math.min(2.6, prisma3D.zoom * factor));
}
function resetPrisma3DView() {
  prisma3D.rotX = -0.32; prisma3D.rotY = 0.42; prisma3D.panX = 0; prisma3D.panY = 0; prisma3D.zoom = 1.0;
}

async function loadPrisma3DMapData(showToast) {
  try {
    const data = await api('/api/workspace/file-map');
    const clusters = data.clusters || [];
    const touched = data.touched || [];
    prisma3D.touchedMap = {};
    touched.forEach(t => { prisma3D.touchedMap[t.path] = t; });

    // Layout folder clusters in 3D space (spherical/spiral distribution)
    prisma3D.clusters = [];
    prisma3D.nodes = [];
    prisma3D.links = [];
    const cCount = Math.max(1, clusters.length);
    clusters.forEach((c, ci) => {
      const ang = (ci / cCount) * Math.PI * 2;
      const rad = cCount === 1 ? 0 : 155;
      const cx = Math.cos(ang) * rad;
      const cz = Math.sin(ang) * rad;
      const cy = ((ci % 3) - 1) * 62;
      prisma3D.clusters.push({ folder: c.folder, x: cx, y: cy, z: cz, count: (c.files || []).length });
      const files = (c.files || []).slice(0, 9);
      files.forEach((f, fi) => {
        const fa = (fi / Math.max(1, files.length)) * Math.PI * 2 + ci * 0.5;
        const fr = 34 + (fi % 2) * 18;
        const fx = cx + Math.cos(fa) * fr;
        const fy = cy + Math.sin(fa) * fr * 0.72;
        const fz = cz + Math.sin(fa * 1.5) * 26;
        const tInfo = prisma3D.touchedMap[f.path] || null;
        prisma3D.nodes.push({
          name: f.name, path: f.path, folder: c.folder, clusterIdx: ci,
          x: fx, y: fy, z: fz,
          status: tInfo ? tInfo.status : 'idle',
          profile: tInfo ? tInfo.profile : '',
          diff: tInfo ? tInfo.diff : '',
        });
      });
    });

    // Build cross-folder links between active/touched files & hub files
    const activeNodes = prisma3D.nodes.filter(n => n.status !== 'idle');
    for (let i = 0; i < activeNodes.length - 1; i++) {
      prisma3D.links.push({ a: activeNodes[i], b: activeNodes[i + 1], hot: true });
    }
    // Also connect cluster centers subtly so the constellation feels cohesive
    for (let i = 0; i < prisma3D.clusters.length; i++) {
      const firstA = prisma3D.nodes.find(n => n.clusterIdx === i);
      const firstB = prisma3D.nodes.find(n => n.clusterIdx === ((i + 1) % prisma3D.clusters.length));
      if (firstA && firstB && firstA !== firstB) {
        prisma3D.links.push({ a: firstA, b: firstB, hot: false });
      }
    }

    const st = document.getElementById('prismaMapStats');
    if (st) st.textContent = `${clusters.length} folder(s) · ${prisma3D.nodes.length} files`;
    if (showToast) toast('3D file map refreshed', 'ok');
  } catch (e) {
    if (showToast) toast(e.message || 'Failed to load file map', 'err');
  }
}

function project3D(x, y, z, w, h) {
  // Rotate around Y then X
  const cosY = Math.cos(prisma3D.rotY), sinY = Math.sin(prisma3D.rotY);
  const cosX = Math.cos(prisma3D.rotX), sinX = Math.sin(prisma3D.rotX);
  const x1 = x * cosY - z * sinY;
  const z1 = x * sinY + z * cosY;
  const y2 = y * cosX - z1 * sinX;
  const z2 = y * sinX + z1 * cosX;
  const fov = 560;
  const scale = (fov / (fov + z2 + 320)) * prisma3D.zoom;
  return {
    sx: w / 2 + prisma3D.panX + x1 * scale,
    sy: h / 2 + prisma3D.panY + y2 * scale,
    scale,
    depth: z2,
  };
}

function drawPrisma3DFrame() {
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
  prisma3D.t += 0.025;
  if (!prisma3D.dragging) prisma3D.rotY += 0.0014; // gentle ambient 3D drift

  // 1. Draw subtle 3D floor grid
  ctx.strokeStyle = isLight ? 'rgba(79,70,229,0.08)' : 'rgba(129,140,248,0.08)';
  ctx.lineWidth = 1;
  for (let g = -220; g <= 220; g += 55) {
    const p1 = project3D(g, 130, -220, w, h);
    const p2 = project3D(g, 130, 220, w, h);
    ctx.beginPath(); ctx.moveTo(p1.sx, p1.sy); ctx.lineTo(p2.sx, p2.sy); ctx.stroke();
    const p3 = project3D(-220, 130, g, w, h);
    const p4 = project3D(220, 130, g, w, h);
    ctx.beginPath(); ctx.moveTo(p3.sx, p3.sy); ctx.lineTo(p4.sx, p4.sy); ctx.stroke();
  }

  // 2. Draw Folder Cluster rings & labels
  prisma3D.clusters.forEach(c => {
    const pc = project3D(c.x, c.y, c.z, w, h);
    const r = Math.max(26, 52 * pc.scale);
    ctx.save();
    ctx.beginPath();
    ctx.ellipse(pc.sx, pc.sy, r, r * 0.62, 0, 0, Math.PI * 2);
    ctx.fillStyle = isLight ? 'rgba(79,70,229,0.055)' : 'rgba(99,102,241,0.08)';
    ctx.fill();
    ctx.strokeStyle = isLight ? 'rgba(79,70,229,0.22)' : 'rgba(56,189,248,0.24)';
    ctx.lineWidth = 1.2;
    ctx.stroke();
    ctx.font = `600 ${Math.max(10, Math.round(11.5 * pc.scale))}px Inter, sans-serif`;
    ctx.fillStyle = isLight ? '#4338ca' : '#7dd3fc';
    ctx.textAlign = 'center';
    ctx.fillText('📁 ' + (c.folder === '.' ? 'root/' : c.folder + '/'), pc.sx, pc.sy - r * 0.62 - 6);
    ctx.restore();
  });

  // 3. Draw Fiber-Optic Links
  prisma3D.links.forEach(lk => {
    const pa = project3D(lk.a.x, lk.a.y, lk.a.z, w, h);
    const pb = project3D(lk.b.x, lk.b.y, lk.b.z, w, h);
    const mx = (pa.sx + pb.sx) / 2;
    const my = (pa.sy + pb.sy) / 2 - 22;
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(pa.sx, pa.sy);
    ctx.quadraticCurveTo(mx, my, pb.sx, pb.sy);
    if (lk.hot) {
      const grad = ctx.createLinearGradient(pa.sx, pa.sy, pb.sx, pb.sy);
      grad.addColorStop(0, '#38bdf8'); grad.addColorStop(0.5, '#a855f7'); grad.addColorStop(1, '#6366f1');
      ctx.strokeStyle = grad; ctx.lineWidth = 2.2;
    } else {
      ctx.strokeStyle = isLight ? 'rgba(79,70,229,0.16)' : 'rgba(148,163,184,0.18)';
      ctx.lineWidth = 1;
    }
    ctx.stroke();
    ctx.restore();
  });

  // 4. Depth-sort & draw 3D File Nodes
  const projected = prisma3D.nodes.map(n => ({ node: n, p: project3D(n.x, n.y, n.z, w, h) }));
  projected.sort((a, b) => b.p.depth - a.p.depth);
  prisma3D.projectedNodes = projected;

  const q3d = (prisma3D.searchQuery || '').trim().toLowerCase();
  const hotOnly = prisma3D.filterMode === 'hot';
  projected.forEach(({ node, p }) => {
    const isHot = node.status !== 'idle';
    if (hotOnly && !isHot) return;
    const isMatch = q3d && (((node.name || '') + ' ' + (node.path || '')).toLowerCase().includes(q3d));
    const rad = Math.max(5.5, (isHot ? 10.5 : 7) * p.scale);
    ctx.save();
    if (q3d && !isMatch) ctx.globalAlpha = 0.25;
    if (isHot || isMatch) {
      const pulse = 1 + Math.sin(prisma3D.t * 3) * 0.28;
      ctx.beginPath();
      ctx.arc(p.sx, p.sy, rad * 1.9 * pulse, 0, Math.PI * 2);
      ctx.strokeStyle = node.status === 'editing' ? 'rgba(168,85,247,0.65)' : 'rgba(56,189,248,0.65)';
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    ctx.beginPath();
    ctx.arc(p.sx, p.sy, rad, 0, Math.PI * 2);
    ctx.fillStyle = node.status === 'editing' ? '#a855f7' : (node.status === 'reading' ? '#38bdf8' : (isLight ? '#4f46e5' : '#818cf8'));
    ctx.fill();
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = isHot ? 1.8 : 0.9;
    ctx.stroke();

    // Node filename pill
    ctx.font = `${isHot ? '700' : '500'} ${Math.max(10, Math.round(11 * p.scale))}px Inter, monospace`;
    ctx.fillStyle = isLight ? '#0f172a' : '#eef1f7';
    ctx.textAlign = 'center';
    ctx.fillText(node.name, p.sx, p.sy + rad + 13);

    if (isHot) {
      const tag = `@${node.profile || 'ai'} ${node.status === 'editing' ? 'กำลังแก้' : 'กำลังอ่าน'}`;
      ctx.font = '700 10px Inter, sans-serif';
      ctx.fillStyle = node.status === 'editing' ? '#c084fc' : '#38bdf8';
      ctx.fillText(tag, p.sx, p.sy - rad - 8);
    }
    ctx.restore();
  });
}

