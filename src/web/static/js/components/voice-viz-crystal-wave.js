/* Prisma Voice Visualizer Shaders B: Crystal Core, Hybrid Prism Wave, Cosmic Halo & Classic Wave */
function _drawCrystalCoreViz(ctx, w, h, st) {
  const { t, amp, micLvl, isSpeaking, mode, isLight } = st;
  const spec = isLight ? PRISMA_SPECTRUM_7_LIGHT : PRISMA_SPECTRUM_7_DARK;
  const cx = w / 2, cy = h / 2;
  const energy = Math.min(1.35, amp / 25);
  const r = Math.min(w, h) * 0.30 * (1 + energy * 0.10 + micLvl * 0.13);

  // Soft volumetric core halo
  const coreG = ctx.createRadialGradient(cx, cy, 2, cx, cy, r * 1.85);
  coreG.addColorStop(0, isLight ? 'rgba(99,102,241,0.20)' : 'rgba(129,140,248,0.38)');
  coreG.addColorStop(0.5, isLight ? 'rgba(56,189,248,0.08)' : 'rgba(56,189,248,0.15)');
  coreG.addColorStop(1, 'rgba(99,102,241,0)');
  ctx.fillStyle = coreG;
  ctx.beginPath(); ctx.arc(cx, cy, r * 1.85, 0, Math.PI * 2); ctx.fill();

  // Helper: 7 silky 3D rainbow gyroscopic orbitals (back/front depth-sorted around crystal)
  const draw7Orbitals = (frontPass) => {
    ctx.save();
    if (!isLight) ctx.globalCompositeOperation = 'lighter';
    spec.forEach((col, i) => {
      const ni = (i - 3) / 3;
      const oR = r * (1.22 + Math.abs(ni) * 0.14 + energy * 0.08);
      const tiltX = 0.55 + ni * 0.25;
      const tiltZ = ni * 0.42 + Math.sin(t * 0.25 + i) * 0.12;
      const segs = 56;
      let segPts = [];
      const flush = () => {
        if (segPts.length >= 2) {
          ctx.beginPath();
          _traceSmoothCurve(ctx, segPts);
          ctx.strokeStyle = `rgba(${col.rgb},${frontPass ? (isLight ? 0.55 : 0.72) : (isLight ? 0.16 : 0.22)})`;
          ctx.lineWidth = frontPass ? 1.55 : 0.9;
          ctx.lineCap = 'round';
          if (frontPass) { ctx.shadowColor = col.hex; ctx.shadowBlur = 7; }
          ctx.stroke();
          ctx.shadowBlur = 0;
        }
        segPts = [];
      };
      for (let s = 0; s <= segs; s++) {
        const a = (s / segs) * Math.PI * 2;
        const rr = oR + Math.sin(a * 2 + t * (1.1 + i * 0.12)) * (1.8 + energy * 5);
        const pt = _proj3DPt(Math.cos(a), 0, Math.sin(a), t * (0.32 + i * 0.05) * (i % 2 === 0 ? 1 : -1), tiltX, tiltZ, cx, cy, rr);
        if ((pt.z >= 0) === frontPass) segPts.push([pt.x, pt.y]);
        else flush();
      }
      flush();
    });
    ctx.restore();
  };

  draw7Orbitals(false);

  // Outer Shell: 14-face Faceted 3D Crystal with Real Lambert Directional Shading
  const outerVerts = [[0, -1.28, 0], [0, 1.28, 0]];
  for (let i = 0; i < 7; i++) {
    const a = (i / 7) * Math.PI * 2;
    outerVerts.push([Math.cos(a), (i % 2 === 0 ? -0.15 : 0.15), Math.sin(a)]);
  }
  const ry = t * (mode === 'thinking' ? 1.1 : 0.52);
  const rx = 0.32 + Math.sin(t * 0.35) * 0.16;
  const rz = Math.cos(t * 0.28) * 0.08;
  const explode = 1 + (isSpeaking ? energy * 0.09 : 0) + micLvl * 0.11;
  const oP = outerVerts.map(([x, y, z]) => _proj3DPt(x, y, z, ry, rx, rz, cx, cy, r * explode));

  const oFaces = [];
  for (let i = 0; i < 7; i++) {
    const c1 = 2 + i, c2 = 2 + ((i + 1) % 7);
    oFaces.push({ idx: [0, c1, c2], colIdx: i });
    oFaces.push({ idx: [1, c2, c1], colIdx: (i + 3) % 7 });
  }
  // Light vector from top-left-front
  const Lx = -0.45, Ly = -0.65, Lz = 0.61;
  oFaces.forEach(f => {
    const a = oP[f.idx[0]], b = oP[f.idx[1]], c = oP[f.idx[2]];
    f.avgZ = (a.z + b.z + c.z) / 3;
    const ux = b.wx - a.wx, uy = b.wy - a.wy, uz = b.wz - a.wz;
    const vx = c.wx - a.wx, vy = c.wy - a.wy, vz = c.wz - a.wz;
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const nl = Math.hypot(nx, ny, nz) || 1;
    f.light = Math.max(0.15, Math.min(1, ((nx / nl) * Lx + (ny / nl) * Ly + (nz / nl) * Lz) * 0.6 + 0.52));
  });
  oFaces.sort((a, b) => a.avgZ - b.avgZ);

  oFaces.forEach(f => {
    const [a, b, c] = f.idx;
    const col = spec[f.colIdx];
    ctx.beginPath();
    ctx.moveTo(oP[a].x, oP[a].y); ctx.lineTo(oP[b].x, oP[b].y); ctx.lineTo(oP[c].x, oP[c].y);
    ctx.closePath();
    const alpha = (isLight ? 0.12 : 0.16) + f.light * (isLight ? 0.22 : 0.28);
    ctx.fillStyle = `rgba(${col.rgb},${alpha.toFixed(2)})`;
    ctx.fill();
    ctx.strokeStyle = f.avgZ > 0
      ? (isLight ? `rgba(${col.rgb},0.65)` : `rgba(255,255,255,${(0.35 + f.light * 0.45).toFixed(2)})`)
      : `rgba(${col.rgb},0.20)`;
    ctx.lineWidth = f.avgZ > 0 ? 1.35 : 0.75;
    ctx.lineJoin = 'round';
    ctx.stroke();
  });

  // Inner Counter-Rotating Radiant Heart Diamond
  const iVerts = [[0, -0.66, 0], [0.50, 0, 0], [0, 0, 0.50], [-0.50, 0, 0], [0, 0, -0.50], [0, 0.66, 0]];
  const iP = iVerts.map(([x, y, z]) => _proj3DPt(x, y, z, -t * 1.15, -0.25 + Math.cos(t * 0.5) * 0.2, 0, cx, cy, r * (0.68 + energy * 0.12)));
  const iFaces = [[0,1,2],[0,2,3],[0,3,4],[0,4,1],[5,2,1],[5,3,2],[5,4,3],[5,1,4]];
  iFaces.forEach((idx, fi) => {
    const col = spec[fi % 7];
    ctx.beginPath();
    ctx.moveTo(iP[idx[0]].x, iP[idx[0]].y); ctx.lineTo(iP[idx[1]].x, iP[idx[1]].y); ctx.lineTo(iP[idx[2]].x, iP[idx[2]].y);
    ctx.closePath();
    ctx.fillStyle = `rgba(${col.rgb},${isLight ? 0.24 : 0.34})`;
    ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,0.75)';
    ctx.lineWidth = 0.9;
    ctx.stroke();
  });

  draw7Orbitals(true);
}

// Style 4: 3D Rainbow Silk Wave — 7-Color Silky 3D Twisted Ribbon Wave flowing through a 3D Rotating Diamond Prism
function _drawHybridPrismWaveViz(ctx, w, h, st) {
  const { t, amp, micLvl, isSpeaking, mode, isLight } = st;
  const spec = isLight ? PRISMA_SPECTRUM_7_LIGHT : PRISMA_SPECTRUM_7_DARK;
  const cx = w / 2, cy = h / 2;
  const energy = Math.min(1.35, amp / 25);
  const halfW = w * 0.44;

  // Build 7 3D twisted silk ribbons with depth-sorted Z projection
  const ribbonData = spec.map((col, i) => {
    const ni = (i - 3) / 3; // -1 .. +1
    const zOffset = ni * 0.65;
    const pts = [];
    let avgZ = 0;
    const steps = 44;
    for (let s = 0; s <= steps; s++) {
      const p = s / steps;
      const nx = p * 2 - 1; // -1 .. +1
      const env = Math.pow(Math.max(0, 1 - nx * nx), 1.45);
      // 3D helical wave twisting gently along the X axis
      const twistAng = nx * 2.8 - t * (1.25 + i * 0.08) + i * 0.55;
      const y3 = Math.sin(twistAng) * (amp * 0.98 + micLvl * 22) * (0.72 + Math.cos(ni * 1.1) * 0.28) * env
        + ni * 12 * env;
      const z3 = Math.cos(twistAng) * 0.55 * env + zOffset * 0.45;
      const persp = 2.8 / (2.8 - z3 * 0.72);
      const sx = cx + nx * halfW * persp;
      const sy = cy + y3 * persp;
      pts.push([sx, sy]);
      avgZ += z3;
    }
    return { col, i, pts, avgZ: avgZ / (steps + 1) };
  }).sort((a, b) => a.avgZ - b.avgZ);

  const drawRibbon = (rb) => {
    const depthAlpha = Math.max(0.32, Math.min(0.95, 0.58 + rb.avgZ * 0.35));
    const lg = ctx.createLinearGradient(cx - halfW, cy, cx + halfW, cy);
    lg.addColorStop(0, `rgba(${rb.col.rgb},0)`);
    lg.addColorStop(0.18, `rgba(${rb.col.rgb},${(depthAlpha * (isLight ? 0.85 : 0.95)).toFixed(2)})`);
    lg.addColorStop(0.5, `rgba(${rb.col.rgb},${Math.min(1, depthAlpha * 1.1).toFixed(2)})`);
    lg.addColorStop(0.82, `rgba(${rb.col.rgb},${(depthAlpha * (isLight ? 0.85 : 0.95)).toFixed(2)})`);
    lg.addColorStop(1, `rgba(${rb.col.rgb},0)`);

    // Soft wide volumetric silk under-glow
    ctx.beginPath();
    _traceSmoothCurve(ctx, rb.pts);
    ctx.strokeStyle = `rgba(${rb.col.rgb},${(depthAlpha * (isLight ? 0.15 : 0.22)).toFixed(2)})`;
    ctx.lineWidth = 6.5 + energy * 3.0;
    ctx.lineCap = 'round';
    ctx.stroke();

    // Crisp silky filament
    ctx.beginPath();
    _traceSmoothCurve(ctx, rb.pts);
    ctx.strokeStyle = lg;
    ctx.lineWidth = 1.6 + Math.max(0, rb.avgZ) * 0.9;
    ctx.shadowColor = rb.col.hex;
    ctx.shadowBlur = isSpeaking ? 9 : 4;
    ctx.stroke();
    ctx.shadowBlur = 0;
  };

  ctx.save();
  if (!isLight) ctx.globalCompositeOperation = 'lighter';
  // Draw back ribbons (behind central 3D prism)
  ribbonData.filter(r => r.avgZ < 0).forEach(drawRibbon);
  ctx.restore();

  // Center 3D Rotating Glass Diamond Prism Anchor
  const pR = Math.min(w, h) * 0.16 * (1 + energy * 0.08);
  const halo = ctx.createRadialGradient(cx, cy, 2, cx, cy, pR * 2.5);
  halo.addColorStop(0, isLight ? 'rgba(99,102,241,0.22)' : 'rgba(125,211,252,0.38)');
  halo.addColorStop(1, 'rgba(99,102,241,0)');
  ctx.fillStyle = halo;
  ctx.beginPath(); ctx.arc(cx, cy, pR * 2.5, 0, Math.PI * 2); ctx.fill();

  const dVerts = [[0, -1.15, 0], [0.78, 0, 0], [0, 0, 0.78], [-0.78, 0, 0], [0, 0, -0.78], [0, 1.15, 0]];
  const dP = dVerts.map(([x, y, z]) => _proj3DPt(x, y, z, t * (mode === 'thinking' ? 1.5 : 0.75), 0.26, 0, cx, cy, pR));
  const dFaces = [[0,1,2],[0,2,3],[0,3,4],[0,4,1],[5,2,1],[5,3,2],[5,4,3],[5,1,4]]
    .map((idx, fi) => ({ idx, fi, avgZ: (dP[idx[0]].z + dP[idx[1]].z + dP[idx[2]].z) / 3 }))
    .sort((a, b) => a.avgZ - b.avgZ);
  dFaces.forEach(f => {
    const col = spec[f.fi % 7];
    ctx.beginPath();
    ctx.moveTo(dP[f.idx[0]].x, dP[f.idx[0]].y);
    ctx.lineTo(dP[f.idx[1]].x, dP[f.idx[1]].y);
    ctx.lineTo(dP[f.idx[2]].x, dP[f.idx[2]].y);
    ctx.closePath();
    ctx.fillStyle = isLight ? `rgba(${col.rgb},0.22)` : `rgba(${col.rgb},0.28)`;
    ctx.fill();
    ctx.strokeStyle = f.avgZ > 0 ? (isLight ? 'rgba(79,70,229,0.72)' : 'rgba(255,255,255,0.85)') : `rgba(${col.rgb},0.25)`;
    ctx.lineWidth = f.avgZ > 0 ? 1.35 : 0.7;
    ctx.stroke();
  });

  // Draw front ribbons (passing in front of central 3D prism!)
  ctx.save();
  if (!isLight) ctx.globalCompositeOperation = 'lighter';
  ribbonData.filter(r => r.avgZ >= 0).forEach(drawRibbon);
  ctx.restore();
}

// Style 5: 3D Torus Prism Halo — 7-Color Silky 3D Tilted Soundwave Rings 360° + Floating 3D Prism Core
function _drawCosmicHaloViz(ctx, w, h, st) {
  const { t, amp, micLvl, isSpeaking, mode, isLight } = st;
  const spec = isLight ? PRISMA_SPECTRUM_7_LIGHT : PRISMA_SPECTRUM_7_DARK;
  const cx = w / 2, cy = h / 2;
  const energy = Math.min(1.35, amp / 25);
  const baseR = Math.min(w, h) * 0.34;

  // Soft rainbow aura mist
  const mist = ctx.createRadialGradient(cx, cy, 2, cx, cy, baseR * 1.75);
  mist.addColorStop(0, isLight ? 'rgba(99,102,241,0.14)' : 'rgba(99,102,241,0.28)');
  mist.addColorStop(0.55, isLight ? 'rgba(56,189,248,0.07)' : 'rgba(56,189,248,0.12)');
  mist.addColorStop(1, 'rgba(99,102,241,0)');
  ctx.fillStyle = mist;
  ctx.beginPath(); ctx.arc(cx, cy, baseR * 1.75, 0, Math.PI * 2); ctx.fill();

  // 7 Silky 3D Tilted Polar Wave Rings orbiting in 3D space
  ctx.save();
  if (!isLight) ctx.globalCompositeOperation = 'lighter';
  const segs = 96;
  spec.forEach((col, idx) => {
    const ni = (idx - 3) / 3;
    const tiltX = 0.58 + Math.sin(t * 0.35 + idx * 0.55) * 0.28 + ni * 0.16;
    const tiltZ = ni * 0.38 + Math.cos(t * 0.28 + idx * 0.42) * 0.18;
    const spinY = t * (0.35 + idx * 0.05) * (idx % 2 === 0 ? 1 : -1);
    const ringR = baseR * (0.86 + idx * 0.045);

    const pts = [];
    for (let i = 0; i <= segs; i++) {
      const a = (i / segs) * Math.PI * 2;
      const deform = (
        Math.sin(a * (3 + (idx % 3)) + t * (1.2 + idx * 0.12) + idx) * 0.65 +
        Math.cos(a * (5 - (idx % 2)) - t * 1.1 + idx * 1.4) * 0.35
      ) * (3.0 + energy * 12 + micLvl * 14);
      const rr = ringR + deform;
      const zWave = Math.sin(a * 2 + t * 1.3 + idx) * (6 + energy * 10);
      const pt = _proj3DPt(Math.cos(a), zWave / Math.max(1, rr), Math.sin(a), spinY, tiltX, tiltZ, cx, cy, rr);
      pts.push([pt.x, pt.y]);
    }
    // Soft volumetric glow ring
    ctx.beginPath();
    _traceSmoothCurve(ctx, pts);
    ctx.closePath();
    ctx.strokeStyle = `rgba(${col.rgb},${isLight ? 0.14 : 0.20})`;
    ctx.lineWidth = 5.0;
    ctx.stroke();

    // Crisp silky ring
    ctx.beginPath();
    _traceSmoothCurve(ctx, pts);
    ctx.closePath();
    ctx.strokeStyle = `rgba(${col.rgb},${isLight ? 0.68 : 0.80})`;
    ctx.lineWidth = 1.65;
    ctx.shadowColor = col.hex;
    ctx.shadowBlur = isSpeaking ? 9 : 4;
    ctx.stroke();
    ctx.shadowBlur = 0;

    // 1 glowing stardust bead per rainbow ring
    const bIdx = Math.floor(((t * (0.18 + idx * 0.02) + idx * 0.14) % 1) * segs);
    const bp = pts[Math.min(pts.length - 1, bIdx)];
    ctx.beginPath(); ctx.arc(bp[0], bp[1], 2.1, 0, Math.PI * 2);
    ctx.fillStyle = col.hex;
    ctx.fill();
  });
  ctx.restore();

  // Floating 3D Mini Pyramid Prism in the calm eye
  const pSz = Math.max(10, baseR * 0.28);
  const pVerts = [[0, -1, 0], [0.88, 0.55, 0.5], [-0.88, 0.55, 0.5], [0, 0.55, -0.9]];
  const pP = pVerts.map(([x, y, z]) => _proj3DPt(x, y, z, t * (mode === 'thinking' ? 1.4 : 0.65), 0.28, 0, cx, cy, pSz));
  [[0,1,2],[0,2,3],[0,3,1],[1,3,2]].forEach((idx, fi) => {
    ctx.beginPath();
    ctx.moveTo(pP[idx[0]].x, pP[idx[0]].y); ctx.lineTo(pP[idx[1]].x, pP[idx[1]].y); ctx.lineTo(pP[idx[2]].x, pP[idx[2]].y);
    ctx.closePath();
    ctx.fillStyle = isLight ? `rgba(${spec[fi * 2 % 7].rgb},0.18)` : `rgba(${spec[fi * 2 % 7].rgb},0.24)`;
    ctx.fill();
    ctx.strokeStyle = isLight ? 'rgba(79,70,229,0.72)' : 'rgba(224,231,255,0.85)';
    ctx.lineWidth = 1.3;
    ctx.stroke();
  });
}

// Style 6: Classic 7-Color Silky Wave — Upgraded Classic Aurora Wave with 7 Smooth Rainbow Prism Ribbons & 3D Depth
function _drawClassicWaveViz(ctx, w, h, st) {
  const { t, amp, micLvl, isSpeaking, isLight } = st;
  const spec = isLight ? PRISMA_SPECTRUM_7_LIGHT : PRISMA_SPECTRUM_7_DARK;
  const cx = w / 2, cy = h / 2;
  const energy = Math.min(1.35, amp / 25);

  // Soft Breathing Aurora Core
  const orbR = Math.min(w, h) * 0.44 + amp * 0.35;
  const grd1 = ctx.createRadialGradient(cx + Math.cos(t * 0.55) * 8, cy + Math.sin(t * 0.7) * 5, 4, cx, cy, orbR);
  grd1.addColorStop(0, isLight ? 'rgba(56,189,248,0.22)' : 'rgba(56,189,248,0.38)');
  grd1.addColorStop(0.48, isLight ? 'rgba(129,140,248,0.14)' : 'rgba(129,140,248,0.22)');
  grd1.addColorStop(0.78, isLight ? 'rgba(192,132,252,0.07)' : 'rgba(192,132,252,0.10)');
  grd1.addColorStop(1, 'rgba(99,102,241,0)');
  ctx.fillStyle = grd1;
  ctx.beginPath(); ctx.arc(cx, cy, orbR, 0, Math.PI * 2); ctx.fill();

  // 7 Silky Harmonic Rainbow Ribbons with subtle 3D depth parallax
  ctx.save();
  if (!isLight) ctx.globalCompositeOperation = 'lighter';
  const padX = Math.max(12, w * 0.04);
  spec.forEach((col, i) => {
    const ni = (i - 3) / 3;
    const freq = 0.019 + i * 0.0034;
    const spd = 0.92 + i * 0.16;
    const phase = i * 0.88;
    const scale = 1.04 - Math.abs(ni) * 0.36;
    const pts = [];
    for (let x = padX; x <= w - padX; x += 4) {
      const norm = (x - cx) / (w * 0.44);
      const env = Math.pow(Math.max(0, 1 - norm * norm), 1.55);
      const wave = Math.sin(x * freq + t * spd + phase) * 0.74
        + Math.sin(x * 0.013 - t * 0.65 + phase) * 0.26;
      const y = cy + ni * 6 * env + wave * (amp + micLvl * 18) * scale * env;
      pts.push([x, y]);
    }
    if (pts.length < 3) return;
    // Translucent ribbon body
    ctx.beginPath();
    ctx.moveTo(pts[0][0], cy);
    _traceSmoothCurve(ctx, pts);
    ctx.lineTo(pts[pts.length - 1][0], cy);
    ctx.closePath();
    ctx.fillStyle = `rgba(${col.rgb},${isLight ? 0.07 : 0.10})`;
    ctx.fill();

    // Silky glowing crest
    const lg = ctx.createLinearGradient(padX, cy, w - padX, cy);
    lg.addColorStop(0, `rgba(${col.rgb},0)`);
    lg.addColorStop(0.20, `rgba(${col.rgb},${isLight ? 0.78 : 0.88})`);
    lg.addColorStop(0.80, `rgba(${col.rgb},${isLight ? 0.78 : 0.88})`);
    lg.addColorStop(1, `rgba(${col.rgb},0)`);
    ctx.beginPath();
    _traceSmoothCurve(ctx, pts);
    ctx.strokeStyle = lg;
    ctx.lineWidth = 2.2 - Math.abs(ni) * 0.7;
    ctx.lineCap = 'round';
    ctx.shadowColor = col.hex;
    ctx.shadowBlur = isSpeaking ? 11 : 5;
    ctx.stroke();
    ctx.shadowBlur = 0;
  });
  ctx.restore();
}

