/* Modular part 4 extracted from views/stage-3d-map-view.js */
function startPrisma3DLoop() {
  if (prisma3D.animFrame) return;
  const tick = () => {
    if (prisma3D.open) drawPrisma3DFrame();
    prisma3D.animFrame = requestAnimationFrame(tick);
  };
  prisma3D.animFrame = requestAnimationFrame(tick);
}

async function openPrismaFileInspector(node) {
  const insp = document.getElementById('prismaFileInspector');
  const title = document.getElementById('prismaInspTitle');
  const badge = document.getElementById('prismaInspBadge');
  const body = document.getElementById('prismaInspBody');
  if (!insp || !body) return;
  insp.classList.add('open');
  if (title) title.textContent = node.path;
  if (badge) {
    if (node.status && node.status !== 'idle') {
      badge.style.display = 'inline-flex';
      badge.textContent = `@${node.profile || 'ai'} ${node.status === 'editing' ? 'กำลังแก้ไข' : 'กำลังอ่าน'}`;
    } else {
      badge.style.display = 'none';
    }
  }
  if (node.diff && node.diff.trim()) {
    body.textContent = `=== Live Diff (${node.path}) ===

` + node.diff;
    return;
  }
  body.textContent = 'กำลังโหลดเนื้อหาไฟล์...';
  try {
    const r = await api('/api/workspace/file-preview?path=' + encodeURIComponent(node.path));
    body.textContent = r.content || '(ไฟล์ว่าง)';
  } catch (e) {
    body.textContent = '⚠️ โหลดไฟล์ไม่สำเร็จ: ' + (e.message || e);
  }
}
function closePrismaFileInspector() {
  const insp = document.getElementById('prismaFileInspector');
  if (insp) insp.classList.remove('open');
}

function setPrisma3DFilter(mode) {
  prisma3D.filterMode = (mode === 'hot') ? 'hot' : 'all';
  const bAll = document.getElementById('btn3DFilterAll');
  const bHot = document.getElementById('btn3DFilterHot');
  if (bAll && bHot) {
    bAll.className = 'btn btn-xs ' + (prisma3D.filterMode === 'all' ? 'btn-primary' : 'btn-secondary');
    bHot.className = 'btn btn-xs ' + (prisma3D.filterMode === 'hot' ? 'btn-primary' : 'btn-secondary');
  }
}

function renderMap3DFolderChips() {
  const box = document.getElementById('map3DFolderChips');
  if (!box) return;
  if (prisma3D.focusedFolder) {
    box.innerHTML = '';
    return;
  }
  const clusters = (prisma3D.clusters || []).slice(0, 5);
  box.innerHTML = clusters.map(c => {
    const lbl = c.folder === 'root' ? 'root/' : (c.folder + '/');
    return `<button type="button" class="btn btn-ghost btn-xs" onclick="enterPrismaFolderDrilldown('${escapeHtml(c.folder)}')" style="height:26px;border-radius:99px;font-size:11px;white-space:nowrap;background:var(--bg-elev);color:var(--text);border:1px solid var(--border-strong)"><i class="ri-folder-3-line"></i> ${escapeHtml(lbl)}</button>`;
  }).join('');
}

function togglePrisma3DSpin() {
  prisma3D.spinPaused = !prisma3D.spinPaused;
  const b = document.getElementById('btn3DSpinToggle');
  if (b) b.innerHTML = prisma3D.spinPaused ? '<i class="ri-play-fill"></i>' : '<i class="ri-pause-fill"></i>';
}

function askPrismaAboutInspectedFile() {
  const pathTxt = (document.getElementById('prismaInspTitle') && document.getElementById('prismaInspTitle').textContent || '').trim();
  if (!pathTxt) return;
  const inp = document.getElementById('chatInput');
  if (inp) {
    inp.value = `ช่วยวิเคราะห์และอธิบายไฟล์ \`${pathTxt}\` ให้หน่อย: `;
    inp.focus();
  }
  closePrismaFileInspector();
  if (window.innerWidth <= 900 && typeof togglePrisma3DMap === 'function') {
    togglePrisma3DMap(false);
  }
  toast('Inserted file path into chat — type your question!', 'ok');
}

function copyInspectedFilePath() {
  const pathTxt = (document.getElementById('prismaInspTitle') && document.getElementById('prismaInspTitle').textContent || '').trim();
  if (!pathTxt) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(pathTxt).then(() => toast('Path copied', 'ok')).catch(() => {});
  }
}

function onPrisma3DSearch(query) {
  const q = String(query || '').trim().toLowerCase();
  prisma3D.searchQuery = q;
  const box = document.getElementById('prisma3DSearchResults');
  if (!box) return;
  if (!q) {
    box.style.display = 'none';
    box.innerHTML = '';
    return;
  }
  const matches = [];
  (prisma3D.nodes || []).forEach(n => {
    const hay = ((n.name || '') + ' ' + (n.path || '')).toLowerCase();
    if (hay.includes(q)) matches.push({ kind: 'file', item: n });
  });
  (prisma3D.clusters || []).forEach(c => {
    if ((c.folder || '').toLowerCase().includes(q)) matches.push({ kind: 'folder', item: c });
  });
  if (!matches.length) {
    box.innerHTML = '<div style="padding:8px 10px;font-size:11.5px;color:var(--text-3)">ไม่พบไฟล์หรือโฟลเดอร์ที่ตรงกัน</div>';
    box.style.display = 'block';
    return;
  }
  box.innerHTML = matches.slice(0, 10).map(m => {
    if (m.kind === 'folder') {
      return `<button type="button" class="btn btn-ghost btn-xs" style="width:100%;justify-content:flex-start;text-align:left;height:28px" onclick="enterPrismaFolderDrilldown('${escapeHtml(m.item.folder)}');document.getElementById('prisma3DSearchResults').style.display='none';"><i class="ri-folder-3-line"></i> ${escapeHtml(m.item.folder)}/</button>`;
    }
    return `<button type="button" class="btn btn-ghost btn-xs" style="width:100%;justify-content:flex-start;text-align:left;height:28px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" onclick="openPrismaFileByPath('${escapeHtml(m.item.path)}')"><i class="ri-file-code-line"></i> ${escapeHtml(m.item.path)}</button>`;
  }).join('');
  box.style.display = 'block';
}

function openPrismaFileByPath(fpath) {
  const node = (prisma3D.nodes || []).find(n => n.path === fpath);
  const box = document.getElementById('prisma3DSearchResults');
  if (box) box.style.display = 'none';
  if (node) openPrismaFileInspector(node);
}

// Bind Canvas 3D Orbit / Pan / Zoom / Click-Node + Split Resizer
(function initPrisma3DAndResizer() {
  const canvas = document.getElementById('prisma3DCanvas');
  if (canvas) {
    canvas.addEventListener('contextmenu', e => e.preventDefault());
    canvas.addEventListener('mousedown', e => {
      prisma3D.dragging = true;
      prisma3D.dragMoved = false;
      prisma3D.dragMode = (e.button === 2 || e.shiftKey) ? 'pan' : 'rotate';
      prisma3D.lastX = e.clientX; prisma3D.lastY = e.clientY;
    });
    window.addEventListener('mousemove', e => {
      if (!prisma3D.dragging) return;
      const dx = e.clientX - prisma3D.lastX;
      const dy = e.clientY - prisma3D.lastY;
      if (Math.abs(dx) + Math.abs(dy) > 3) prisma3D.dragMoved = true;
      prisma3D.lastX = e.clientX; prisma3D.lastY = e.clientY;
      if (prisma3D.dragMode === 'pan') {
        prisma3D.panX += dx; prisma3D.panY += dy;
      } else {
        prisma3D.rotY += dx * 0.008;
        prisma3D.rotX = Math.max(-1.4, Math.min(1.4, prisma3D.rotX + dy * 0.008));
      }
    });
    window.addEventListener('mouseup', () => { prisma3D.dragging = false; });
    canvas.addEventListener('wheel', e => {
      e.preventDefault();
      zoomPrisma3D(e.deltaY < 0 ? 1.09 : 0.91);
    }, { passive: false });

    function bind3DTouchGestures(el, state, opts) {
      if (!el || !state) return;
      let mode = 'none';
      let lastX = 0, lastY = 0, startX = 0, startY = 0;
      let lastDist = 0, lastMidX = 0, lastMidY = 0;
      const minZoom = (opts && opts.minZoom) || 0.35;
      const maxZoom = (opts && opts.maxZoom) || 3.0;
      const clampX = (opts && opts.clampRotX) !== false;
      el.addEventListener('touchstart', e => {
        if (!e.touches || !e.touches.length) return;
        e.preventDefault();
        if (e.touches.length === 1) {
          mode = 'rotate';
          lastX = startX = e.touches[0].clientX;
          lastY = startY = e.touches[0].clientY;
          state.dragMoved = false;
        } else if (e.touches.length >= 2) {
          mode = 'pinch';
          const t0 = e.touches[0], t1 = e.touches[1];
          lastDist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY) || 1;
          lastMidX = (t0.clientX + t1.clientX) / 2;
          lastMidY = (t0.clientY + t1.clientY) / 2;
          state.dragMoved = true;
        }
      }, { passive: false });
      el.addEventListener('touchmove', e => {
        if (!e.touches || !e.touches.length) return;
        e.preventDefault();
        if (e.touches.length === 1 && mode === 'rotate') {
          const cx = e.touches[0].clientX, cy = e.touches[0].clientY;
          const dx = cx - lastX, dy = cy - lastY;
          if (Math.hypot(cx - startX, cy - startY) > 12) state.dragMoved = true;
          lastX = cx; lastY = cy;
          state.rotY += dx * 0.01;
          const nextRx = state.rotX + dy * 0.01;
          state.rotX = clampX ? Math.max(-1.4, Math.min(1.4, nextRx)) : nextRx;
        } else if (e.touches.length >= 2) {
          mode = 'pinch';
          const t0 = e.touches[0], t1 = e.touches[1];
          const dist = Math.hypot(t1.clientX - t0.clientX, t1.clientY - t0.clientY) || 1;
          const midX = (t0.clientX + t1.clientX) / 2;
          const midY = (t0.clientY + t1.clientY) / 2;
          const factor = dist / (lastDist || dist);
          state.zoom = Math.max(minZoom, Math.min(maxZoom, (state.zoom || 1) * factor));
          if (typeof state.panX === 'number') state.panX += (midX - lastMidX);
          if (typeof state.panY === 'number') state.panY += (midY - lastMidY);
          lastDist = dist; lastMidX = midX; lastMidY = midY;
          state.dragMoved = true;
        }
      }, { passive: false });
      el.addEventListener('touchend', e => {
        const wasTap = mode === 'rotate' && !state.dragMoved && (!e.touches || e.touches.length === 0);
        if (wasTap && opts && typeof opts.onTap === 'function') {
          const ct = (e.changedTouches && e.changedTouches[0]) || null;
          opts.onTap(ct ? ct.clientX : startX, ct ? ct.clientY : startY);
        }
        if (!e.touches || e.touches.length === 0) {
          mode = 'none';
        } else if (e.touches.length === 1) {
          mode = 'rotate';
          lastX = e.touches[0].clientX;
          lastY = e.touches[0].clientY;
        }
      }, { passive: true });
      el.addEventListener('touchcancel', () => { mode = 'none'; }, { passive: true });
    }
    window._bind3DTouchGestures = bind3DTouchGestures;
    function handlePrisma3DMapTap(clientX, clientY) {
      const rect = canvas.getBoundingClientRect();
      const mx = clientX - rect.left, my = clientY - rect.top;
      const isTouch = window.innerWidth <= 860;
      const hitRad = isTouch ? 36 : 26;
      // 1. Check 3D File Cards first (front-to-back, including label area below card)
      for (let i = prisma3D.projectedNodes.length - 1; i >= 0; i--) {
        const { node, p } = prisma3D.projectedNodes[i];
        const distCenter = Math.hypot(mx - p.sx, my - p.sy);
        const distLabel = Math.hypot(mx - p.sx, my - (p.sy + 26 * Math.min(1.2, p.scale)));
        if (distCenter <= hitRad || distLabel <= (isTouch ? 28 : 20)) {
          openPrismaFileInspector(node);
          return true;
        }
      }
      // 2. Check 3D Folder Islands in Overview mode
      if (!prisma3D.focusedFolder && Array.isArray(prisma3D.projectedFolders) && prisma3D.projectedFolders.length) {
        for (let i = prisma3D.projectedFolders.length - 1; i >= 0; i--) {
          const { c, p } = prisma3D.projectedFolders[i];
          const bw = Math.max(66, 92 * p.scale), bh = Math.max(42, 58 * p.scale);
          if (Math.abs(mx - p.sx) <= bw * 0.72 && Math.abs(my - p.sy) <= bh * 0.78) {
            if (typeof enterPrismaFolderDrilldown === 'function') enterPrismaFolderDrilldown(c.folder);
            return true;
          }
        }
      }
      return false;
    }
    window.handlePrisma3DMapTap = handlePrisma3DMapTap;
    bind3DTouchGestures(canvas, prisma3D, {
      minZoom: 0.35,
      maxZoom: 3.0,
      clampRotX: true,
      onTap: (tx, ty) => handlePrisma3DMapTap(tx, ty),
    });
    canvas.addEventListener('click', e => {
      if (prisma3D.dragMoved) return;
      handlePrisma3DMapTap(e.clientX, e.clientY);
    });
  }

  // Resizable Split Divider
  const resizer = document.getElementById('prismaSplitResizer');
  const mapPane = document.getElementById('prismaMapPane');
  const splitWrap = document.getElementById('prismaSplitWrap');
  if (resizer && mapPane && splitWrap) {
    let resizing = false;
    resizer.addEventListener('mousedown', e => { resizing = true; resizer.classList.add('dragging'); e.preventDefault(); });
    window.addEventListener('mousemove', e => {
      if (!resizing) return;
      const r = splitWrap.getBoundingClientRect();
      const pct = Math.max(26, Math.min(72, ((e.clientX - r.left) / r.width) * 100));
      mapPane.style.width = pct.toFixed(1) + '%';
    });
    window.addEventListener('mouseup', () => {
      if (resizing) { resizing = false; resizer.classList.remove('dragging'); }
    });
  }
})();

// === PRISMA VOICE MODE (3D WAVEFORM + OVERLAID GLASS CHAT) ===
const prismaVoice = { open: false, micOn: true, mode: 'listening', anim: null, t: 0 };

