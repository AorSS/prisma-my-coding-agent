/* Prisma Voice Visualizer Shaders A: Smooth Curve, 3D Projection, Liquid Orb & Prism Beam */
function _traceSmoothCurve(ctx, pts) {
  if (!pts || pts.length < 2) return;
  ctx.moveTo(pts[0][0], pts[0][1]);
  for (let i = 1; i < pts.length - 1; i++) {
    const mx = (pts[i][0] + pts[i + 1][0]) * 0.5;
    const my = (pts[i][1] + pts[i + 1][1]) * 0.5;
    ctx.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
  }
  const last = pts[pts.length - 1];
  ctx.lineTo(last[0], last[1]);
}

// Helper: 3D rotation + perspective projection
function _proj3DPt(x, y, z, ry, rx, rz, cx, cy, scale) {
  const cZ = Math.cos(rz), sZ = Math.sin(rz);
  let x0 = x * cZ - y * sZ, y0 = x * sZ + y * cZ, z0 = z;
  const cY = Math.cos(ry), sY = Math.sin(ry);
  let x1 = x0 * cY - z0 * sY, z1 = x0 * sY + z0 * cY;
  const cX = Math.cos(rx), sX = Math.sin(rx);
  let y2 = y0 * cX - z1 * sX, z2 = y0 * sX + z1 * cX;
  const k = 3.6 / (3.6 - z2 * 0.62);
  return { x: cx + x1 * scale * k, y: cy + y2 * scale * k, z: z2, k, wx: x1, wy: y2, wz: z2 };
}

// Style 1: Liquid Prism Sphere 3D — 3D glass sphere with 7-color silky rainbow ribbons orbiting inside & around with true front/back Z-depth
function _drawLiquidOrbViz(ctx, w, h, st) {
  const { t, amp, micLvl, isSpeaking, mode, isLight } = st;
  const spec = isLight ? PRISMA_SPECTRUM_7_LIGHT : PRISMA_SPECTRUM_7_DARK;
  const cx = w / 2, cy = h / 2;
  const energy = Math.min(1.35, amp / 26);
  const baseR = Math.min(w, h) * 0.33;
  const R = baseR * (1 + Math.sin(t * 0.75) * 0.02 + energy * 0.07 + micLvl * 0.11);

  // Soft volumetric rainbow ambient halo
  const aura = ctx.createRadialGradient(cx, cy, R * 0.55, cx, cy, R * 1.95);
  aura.addColorStop(0, isLight ? 'rgba(99,102,241,0.14)' : 'rgba(99,102,241,0.28)');
  aura.addColorStop(0.45, isLight ? 'rgba(56,189,248,0.08)' : 'rgba(56,189,248,0.14)');
  aura.addColorStop(0.75, isLight ? 'rgba(192,132,252,0.04)' : 'rgba(192,132,252,0.07)');
  aura.addColorStop(1, 'rgba(99,102,241,0)');
  ctx.fillStyle = aura;
  ctx.beginPath(); ctx.arc(cx, cy, R * 1.95, 0, Math.PI * 2); ctx.fill();

  // Helper to draw back-half or front-half of 7 silky 3D orbital rainbow ribbons around the sphere
  const drawOuter3DRibbons = (frontPass) => {
    ctx.save();
    if (!isLight) ctx.globalCompositeOperation = 'lighter';
    spec.forEach((col, i) => {
      const ni = (i - 3) / 3;
      const tiltX = 0.42 + ni * 0.24 + Math.sin(t * 0.32 + i * 0.4) * 0.08;
      const tiltZ = -0.22 + ni * 0.18 + Math.cos(t * 0.28 + i * 0.35) * 0.08;
      const orbitR = R * (1.16 + Math.abs(ni) * 0.14 + energy * 0.08);
      const segs = 64;
      let segPts = [];
      const flushSeg = () => {
        if (segPts.length >= 2) {
          ctx.beginPath();
          _traceSmoothCurve(ctx, segPts);
          ctx.strokeStyle = `rgba(${col.rgb},${(frontPass ? (isLight ? 0.55 : 0.72) : (isLight ? 0.18 : 0.24)).toFixed(2)})`;
          ctx.lineWidth = frontPass ? (1.8 + energy * 0.6) : 1.05;
          ctx.lineCap = 'round';
          if (frontPass) { ctx.shadowColor = col.hex; ctx.shadowBlur = isSpeaking ? 9 : 4; }
          ctx.stroke();
          ctx.shadowBlur = 0;
        }
        segPts = [];
      };
      for (let s = 0; s <= segs; s++) {
        const a = (s / segs) * Math.PI * 2;
        const ripple = Math.sin(a * 3 + t * (1.2 + i * 0.12) + i) * (2.2 + energy * 7.5 + micLvl * 9);
        const rr = orbitR + ripple;
        const pt = _proj3DPt(Math.cos(a), 0, Math.sin(a), t * 0.28 + i * 0.2, tiltX, tiltZ, cx, cy, rr);
        const isFront = pt.z >= 0;
        if (isFront === frontPass) {
          segPts.push([pt.x, pt.y]);
        } else {
          flushSeg();
        }
      }
      flushSeg();
    });
    ctx.restore();
  };

  // 1. Back half of 3D rainbow orbitals (behind glass sphere)
  drawOuter3DRibbons(false);

  // 2. Clipped 3D Glass Sphere Interior with 7-Color Silky Liquid Aurora
  ctx.save();
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.clip();

  // 3D Spherical Lighting Base
  const baseG = ctx.createRadialGradient(cx - R * 0.28, cy - R * 0.34, R * 0.06, cx, cy, R * 1.05);
  if (isLight) {
    baseG.addColorStop(0, 'rgba(255,255,255,0.96)');
    baseG.addColorStop(0.55, 'rgba(238,242,255,0.88)');
    baseG.addColorStop(1, 'rgba(199,210,254,0.78)');
  } else {
    baseG.addColorStop(0, 'rgba(36,48,88,0.90)');
    baseG.addColorStop(0.62, 'rgba(18,24,52,0.94)');
    baseG.addColorStop(1, 'rgba(10,14,32,0.98)');
  }
  ctx.fillStyle = baseG;
  ctx.fillRect(cx - R, cy - R, R * 2, R * 2);

  // 7 Soft Swirling Spectral Plasma Clouds inside the orb
  if (!isLight) ctx.globalCompositeOperation = 'lighter';
  spec.forEach((col, i) => {
    const ang = t * (0.48 + i * 0.08) * (i % 2 === 0 ? 1 : -1) + i * (Math.PI * 2 / 7);
    const dist = R * (0.26 + 0.14 * Math.sin(t * 0.6 + i)) * (0.85 + energy * 0.3);
    const bx = cx + Math.cos(ang) * dist;
    const by = cy + Math.sin(ang * 1.12) * dist * 0.85;
    const br = R * (0.58 + energy * 0.16);
    const bg = ctx.createRadialGradient(bx, by, 1, bx, by, br);
    bg.addColorStop(0, `rgba(${col.rgb},${isLight ? 0.30 : 0.42})`);
    bg.addColorStop(0.55, `rgba(${col.rgb},${isLight ? 0.11 : 0.15})`);
    bg.addColorStop(1, `rgba(${col.rgb},0)`);
    ctx.fillStyle = bg;
    ctx.beginPath(); ctx.arc(bx, by, br, 0, Math.PI * 2); ctx.fill();
  });

  // 7 Silky Internal Spectral Waves flowing smoothly across the orb
  spec.forEach((col, i) => {
    const ni = (i - 3) / 3;
    const pts = [];
    for (let s = 0; s <= 28; s++) {
      const nx = (s / 28) * 2 - 1;
      const x = cx + nx * R * 1.02;
      const env = Math.pow(Math.max(0, 1 - nx * nx), 1.35);
      const y = cy + ni * R * 0.16 + Math.sin(nx * (3.6 + i * 0.35) + t * (1.45 + i * 0.16) + i * 0.9) * R * (0.14 + energy * 0.24) * env;
      pts.push([x, y]);
    }
    ctx.beginPath();
    _traceSmoothCurve(ctx, pts);
    ctx.strokeStyle = `rgba(${col.rgb},${isLight ? 0.58 : 0.68})`;
    ctx.lineWidth = 1.65;
    ctx.stroke();
  });

  // 3D Glass Sphere Shading: Top-Left Specular Dome + Bottom Rim Bounce Light
  ctx.globalCompositeOperation = 'source-over';
  const domeSpec = ctx.createRadialGradient(cx - R * 0.34, cy - R * 0.40, R * 0.03, cx - R * 0.24, cy - R * 0.30, R * 0.65);
  domeSpec.addColorStop(0, 'rgba(255,255,255,0.72)');
  domeSpec.addColorStop(0.38, 'rgba(255,255,255,0.20)');
  domeSpec.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = domeSpec;
  ctx.beginPath(); ctx.arc(cx - R * 0.24, cy - R * 0.30, R * 0.65, 0, Math.PI * 2); ctx.fill();

  const innerShadow = ctx.createRadialGradient(cx, cy, R * 0.72, cx, cy, R);
  innerShadow.addColorStop(0, 'rgba(15,23,42,0)');
  innerShadow.addColorStop(1, isLight ? 'rgba(79,70,229,0.22)' : 'rgba(2,6,23,0.48)');
  ctx.fillStyle = innerShadow;
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();
  ctx.restore();

  // Chromatic 7-color subtle glass rim
  const rim = ctx.createLinearGradient(cx - R, cy - R, cx + R, cy + R);
  spec.forEach((c, i) => rim.addColorStop(i / 6, `rgba(${c.rgb},${isLight ? 0.65 : 0.78})`));
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2);
  ctx.strokeStyle = rim;
  ctx.lineWidth = 1.7;
  ctx.shadowColor = isLight ? 'rgba(99,102,241,0.22)' : 'rgba(125,211,252,0.45)';
  ctx.shadowBlur = isSpeaking ? 12 : 6;
  ctx.stroke();
  ctx.shadowBlur = 0;

  // 3. Front half of 3D rainbow orbitals (in front of glass sphere!)
  drawOuter3DRibbons(true);
}

// Style 2: Optical 3D Prism — True 3D Shaded Glass Triangular Prism + Volumetric Light Cone + 7 Silky Rainbow Spectrum Beams
function _drawPrismBeamViz(ctx, w, h, st) {
  const { t, amp, micLvl, isSpeaking, mode, isLight } = st;
  const spec = isLight ? PRISMA_SPECTRUM_7_LIGHT : PRISMA_SPECTRUM_7_DARK;
  const cx = w * 0.43, cy = h * 0.52;
  const energy = Math.min(1.35, amp / 26);
  const sz = Math.min(w * 0.175, h * 0.35) * (1 + energy * 0.045);
  const floatY = Math.sin(t * 0.7) * 3.0;

  // 3D Extruded Triangular Glass Prism with smooth floating rotation
  const ry = -0.36 + Math.sin(t * 0.42) * 0.24 + (mode === 'thinking' ? Math.sin(t * 1.1) * 0.25 : 0);
  const rx = 0.22 + Math.cos(t * 0.36) * 0.08;
  const rz = Math.sin(t * 0.3) * 0.04;
  const d = 0.54;
  const rawPts = [
    [0, -1.02, d], [0.94, 0.68, d], [-0.94, 0.68, d],
    [0, -1.02, -d], [0.94, 0.68, -d], [-0.94, 0.68, -d],
  ];
  const P = rawPts.map(([x, y, z]) => _proj3DPt(x, y, z, ry, rx, rz, cx, cy + floatY, sz));

  const entryX = (P[0].x + P[2].x) * 0.50;
  const entryY = (P[0].y + P[2].y) * 0.50;
  const exitX = (P[0].x + P[1].x) * 0.50;
  const exitY = (P[0].y + P[1].y) * 0.50;

  // Soft ambient prism glow
  const glow = ctx.createRadialGradient(cx, cy + floatY, sz * 0.1, cx, cy + floatY, sz * 2.5);
  glow.addColorStop(0, isLight ? 'rgba(99,102,241,0.14)' : 'rgba(129,140,248,0.26)');
  glow.addColorStop(0.55, isLight ? 'rgba(56,189,248,0.06)' : 'rgba(56,189,248,0.10)');
  glow.addColorStop(1, 'rgba(99,102,241,0)');
  ctx.fillStyle = glow;
  ctx.beginPath(); ctx.arc(cx, cy + floatY, sz * 2.5, 0, Math.PI * 2); ctx.fill();

  // 1. Incoming Soft Volumetric White-Silver Beam from Left
  const startX = Math.max(8, w * 0.035);
  const startY = entryY + sz * 0.32;
  ctx.save();
  const coneG = ctx.createLinearGradient(startX, startY, entryX, entryY);
  coneG.addColorStop(0, isLight ? 'rgba(79,70,229,0)' : 'rgba(255,255,255,0)');
  coneG.addColorStop(0.5, isLight ? 'rgba(79,70,229,0.14)' : 'rgba(226,232,240,0.20)');
  coneG.addColorStop(1, isLight ? 'rgba(79,70,229,0.34)' : 'rgba(255,255,255,0.46)');
  ctx.beginPath();
  ctx.moveTo(startX, startY - 3);
  ctx.lineTo(entryX, entryY - 8 - micLvl * 7);
  ctx.lineTo(entryX, entryY + 8 + micLvl * 7);
  ctx.lineTo(startX, startY + 3);
  ctx.closePath();
  ctx.fillStyle = coneG;
  ctx.fill();

  const inPts = [];
  for (let i = 0; i <= 24; i++) {
    const p = i / 24;
    const x = startX + (entryX - startX) * p;
    const y = startY + (entryY - startY) * p + Math.sin(p * 8.5 - t * 2.6) * (1.0 + micLvl * 9) * Math.sin(p * Math.PI);
    inPts.push([x, y]);
  }
  ctx.beginPath();
  _traceSmoothCurve(ctx, inPts);
  ctx.strokeStyle = isLight ? 'rgba(79,70,229,0.82)' : 'rgba(255,255,255,0.92)';
  ctx.lineWidth = 2.0 + micLvl * 2.0;
  ctx.lineCap = 'round';
  ctx.shadowColor = isLight ? '#6366f1' : '#ffffff';
  ctx.shadowBlur = 10;
  ctx.stroke();
  ctx.restore();

  // 2. Refracted 7-Color Silky Volumetric Rainbow Ribbons Exiting Right Facet
  const endX = w - Math.max(8, w * 0.035);
  const spread = sz * (1.18 + energy * 0.36);

  ctx.save();
  if (!isLight) ctx.globalCompositeOperation = 'lighter';
  spec.forEach((col, i) => {
    const ni = (i - 3) / 3; // -1 .. +1 for 7 colors
    const ex = exitX + ni * sz * 0.06;
    const ey = exitY + ni * sz * 0.17;
    const ty = cy + floatY + ni * spread;
    const pts = [];
    for (let s = 0; s <= 30; s++) {
      const p = s / 30;
      const x = ex + (endX - ex) * p;
      const baseY = ey + (ty - ey) * p;
      const wAmp = (isSpeaking ? (3.0 + energy * 9.5) : (mode === 'thinking' ? 4.8 : 1.8)) * Math.sin(p * Math.PI);
      const y = baseY + Math.sin(p * (6.2 + i * 0.55) - t * (1.9 + i * 0.14) + i * 0.85) * wAmp;
      pts.push([x, y, 2.5 + p * (7 + energy * 5)]);
    }
    // Soft translucent silk glow ribbon body
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let s = 1; s < pts.length; s++) ctx.lineTo(pts[s][0], pts[s][1] - pts[s][2] * 0.55);
    for (let s = pts.length - 1; s >= 0; s--) ctx.lineTo(pts[s][0], pts[s][1] + pts[s][2] * 0.55);
    ctx.closePath();
    const fg = ctx.createLinearGradient(ex, ey, endX, ty);
    fg.addColorStop(0, `rgba(${col.rgb},${isLight ? 0.14 : 0.20})`);
    fg.addColorStop(0.65, `rgba(${col.rgb},${isLight ? 0.09 : 0.14})`);
    fg.addColorStop(1, `rgba(${col.rgb},0)`);
    ctx.fillStyle = fg;
    ctx.fill();

    // Silky luminous core line
    const lg = ctx.createLinearGradient(ex, ey, endX, ty);
    lg.addColorStop(0, `rgba(${col.rgb},${isLight ? 0.85 : 0.92})`);
    lg.addColorStop(0.72, `rgba(${col.rgb},${isLight ? 0.65 : 0.78})`);
    lg.addColorStop(1, `rgba(${col.rgb},0)`);
    ctx.beginPath();
    _traceSmoothCurve(ctx, pts);
    ctx.strokeStyle = lg;
    ctx.lineWidth = isSpeaking ? 2.0 : 1.5;
    ctx.lineCap = 'round';
    ctx.shadowColor = col.hex;
    ctx.shadowBlur = isSpeaking ? 9 : 4;
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Gentle floating light mote along each of the 7 beams
    const mp = ((t * (0.22 + i * 0.025) + i * 0.14) % 1);
    const mi = Math.min(pts.length - 1, Math.floor(mp * (pts.length - 1)));
    ctx.beginPath();
    ctx.arc(pts[mi][0], pts[mi][1], 1.6, 0, Math.PI * 2);
    ctx.fillStyle = `rgba(${col.rgb},${(Math.sin(mp * Math.PI) * 0.9).toFixed(2)})`;
    ctx.fill();
  });
  ctx.restore();

  // 3. Draw 3D Glass Prism Faces with Directional Lighting & Specular Fresnel Sheen
  const prismFaces = [
    { idx: [3, 4, 5], type: 'back' },
    { idx: [0, 2, 5, 3], type: 'left' },
    { idx: [0, 1, 4, 3], type: 'right' },
    { idx: [1, 2, 5, 4], type: 'base' },
    { idx: [0, 1, 2], type: 'front' },
  ].map(f => {
    const avgZ = f.idx.reduce((a, k) => a + P[k].z, 0) / f.idx.length;
    return { ...f, avgZ };
  }).sort((a, b) => a.avgZ - b.avgZ);

  ctx.save();
  prismFaces.forEach(f => {
    ctx.beginPath();
    f.idx.forEach((k, idx) => { if (idx === 0) ctx.moveTo(P[k].x, P[k].y); else ctx.lineTo(P[k].x, P[k].y); });
    ctx.closePath();
    const p0 = P[f.idx[0]], p2 = P[f.idx[Math.min(2, f.idx.length - 1)]];
    const g = ctx.createLinearGradient(p0.x, p0.y, p2.x, p2.y);
    if (isLight) {
      if (f.type === 'front') {
        g.addColorStop(0, 'rgba(255,255,255,0.78)');
        g.addColorStop(0.55, 'rgba(224,231,255,0.44)');
        g.addColorStop(1, 'rgba(186,230,253,0.34)');
      } else {
        g.addColorStop(0, 'rgba(224,231,255,0.36)');
        g.addColorStop(1, 'rgba(199,210,254,0.20)');
      }
      ctx.strokeStyle = f.type === 'front' ? 'rgba(79,70,229,0.68)' : 'rgba(99,102,241,0.30)';
    } else {
      if (f.type === 'front') {
        g.addColorStop(0, 'rgba(255,255,255,0.22)');
        g.addColorStop(0.5, 'rgba(129,140,248,0.14)');
        g.addColorStop(1, 'rgba(56,189,248,0.08)');
      } else {
        g.addColorStop(0, 'rgba(165,180,252,0.16)');
        g.addColorStop(1, 'rgba(56,189,248,0.07)');
      }
      ctx.strokeStyle = f.type === 'front' ? 'rgba(224,231,255,0.88)' : 'rgba(165,180,252,0.34)';
    }
    ctx.fillStyle = g;
    ctx.fill();
    ctx.lineWidth = f.type === 'front' ? 1.8 : 1.0;
    ctx.lineJoin = 'round';
    ctx.stroke();
  });

  // Specular rainbow glint on top crystal apex
  ctx.beginPath(); ctx.arc(P[0].x, P[0].y, 3.2 + energy * 1.4, 0, Math.PI * 2);
  ctx.fillStyle = isLight ? '#4f46e5' : '#ffffff';
  ctx.shadowColor = '#38bdf8'; ctx.shadowBlur = 12;
  ctx.fill();
  ctx.restore();
}

// Style 3: 3D Iridescent Crystal — Dual-Shell 3D Crystal with Real Surface Lighting + 7 Tilted 3D Rainbow Orbitals
