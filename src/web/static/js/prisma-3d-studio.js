/* Prisma 3D CAD & Keyframe Animation Studio (v172)
 * SolidWorks-inspired parametric/curved 3D modeling, PBR materials & procedural textures,
 * interactive part inspector (raycast picking), camera presets, and per-part keyframe timeline.
 */
(function () {
  const _getI18n3d = () => {
    try { return window.PrismaI18n || (window.parent && window.parent.PrismaI18n) || (window.top && window.top.PrismaI18n) || null; }
    catch { return window.PrismaI18n || null; }
  };
  let _activeLabels3d = null;
  const _t3d = (s) => {
    if (_activeLabels3d && Object.prototype.hasOwnProperty.call(_activeLabels3d, s)) return _activeLabels3d[s];
    const i18n = _getI18n3d();
    return (i18n && typeof i18n.translateText === 'function') ? i18n.translateText(s) : s;
  };

  window.initPrisma3DStudio = function (containerId, initialSpec, opts) {
    _activeLabels3d = (opts && opts.labels && typeof opts.labels === 'object') ? opts.labels : null;
    var root = document.getElementById(containerId);
    if (!root) return;
    try {
      const _i18n3d = _getI18n3d();
      if (_i18n3d && typeof _i18n3d.onChange === 'function' && !root.dataset.i18nBound) {
        root.dataset.i18nBound = '1';
        _i18n3d.onChange(() => { try { _i18n3d.applyToDOM(root); } catch {} });
      }
    } catch {}
    var isLight = !!(opts && opts.isLight);
    var spec = (initialSpec && typeof initialSpec === 'object') ? JSON.parse(JSON.stringify(initialSpec)) : {};
    if (!Array.isArray(spec.objects)) spec.objects = [];
    if (!spec.objects.length) {
      spec.objects = [{ id: 'part_1', label: _t3d('ชิ้นงานหลัก'), type: 'rounded_box', color: '#4f46e5', material: 'metal', size: [1.6, 1.2, 1.6], pos: [0, 0.6, 0] }];
    }
    var duration = Math.max(1, Number(spec.duration || 4));

    // Normalize objects
    spec.objects.forEach(function (o, idx) {
      if (!o.id) o.id = 'part_' + (idx + 1);
      if (!o.label) o.label = o.name || (o.type || 'part') + ' ' + (idx + 1);
      if (!o.type) o.type = 'box';
      if (!Array.isArray(o.pos)) o.pos = [Number(o.x || 0), Number(o.y || 0), Number(o.z || 0)];
      if (!Array.isArray(o.rot)) o.rot = [Number(o.rx || 0), Number(o.ry || 0), Number(o.rz || 0)];
      if (!Array.isArray(o.scale)) {
        var sc = typeof o.scale === 'number' ? o.scale : 1;
        o.scale = [sc, sc, sc];
      }
      if (o.metalness == null) o.metalness = (o.material === 'metal' || o.material === 'brushed_metal') ? 0.85 : (o.material === 'carbon' ? 0.45 : 0.15);
      if (o.roughness == null) o.roughness = (o.material === 'glass') ? 0.08 : (o.material === 'metal' ? 0.22 : (o.material === 'brushed_metal' ? 0.35 : 0.48));
    });

    var bgViewport = isLight ? '#edf1f8' : '#0b101d';
    var panelBg = isLight ? '#ffffff' : '#111827';
    var panelSurf = isLight ? '#f4f6fb' : '#1b2436';
    var fgCol = isLight ? '#0f172a' : '#eef1f7';
    var mutedCol = isLight ? '#64748b' : '#94a3b8';
    var brdCol = isLight ? 'rgba(15,23,42,0.12)' : 'rgba(148,163,184,0.18)';

    root.innerHTML = `
      <style>
        html,body{margin:0;padding:0;width:100%;height:100%;overflow:hidden}
        .p3s-shell{display:flex;flex-direction:column;width:100%;height:100vh;min-height:0;background:${bgViewport};color:${fgCol};font-family:Inter,system-ui,sans-serif;font-size:12px;border-radius:0;overflow:hidden;border:none}
        .p3s-top{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:6px 8px;background:${panelBg};border-bottom:1px solid ${brdCol};flex-wrap:wrap}
        .p3s-grp{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
        .p3s-btn{height:26px;padding:0 8px;border-radius:7px;border:1px solid ${brdCol};background:${panelSurf};color:${fgCol};font-size:11.5px;font-weight:500;cursor:pointer;display:inline-flex;align-items:center;gap:4px;transition:all .14s ease}
        .p3s-btn:hover{border-color:#4f46e5;color:#4f46e5}
        .p3s-btn.active{background:#4f46e5;color:#fff;border-color:#4f46e5}
        .p3s-main{position:relative;flex:1 1 0;min-height:0;display:flex;overflow:hidden}
        .p3s-stage{position:relative;flex:1 1 0;min-width:0;height:100%}
        .p3s-canvas{width:100%;height:100%;display:block;touch-action:none;cursor:grab}
        .p3s-canvas:active{cursor:grabbing}
        .p3s-hud{position:absolute;bottom:8px;left:10px;font-size:11px;color:${mutedCol};background:${panelBg}cc;padding:3px 8px;border-radius:99px;border:1px solid ${brdCol};pointer-events:none}
        .p3s-insp{position:absolute!important;right:8px!important;top:54px!important;bottom:60px!important;z-index:7!important;width:236px;max-width:74%;background:${isLight ? 'rgba(255,255,255,0.92)' : 'rgba(15,23,42,0.92)'};backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid ${brdCol};border-radius:16px;box-shadow:0 12px 32px rgba(15,23,42,0.18);display:flex;flex-direction:column;overflow:hidden;transition:opacity .18s ease,transform .18s ease}
        .p3s-insp.collapsed{opacity:0!important;pointer-events:none!important;transform:translateX(16px)!important;width:0!important;border:none!important}
        .p3s-insp-head{padding:7px 9px;font-weight:600;border-bottom:1px solid ${brdCol};display:flex;justify-content:space-between;align-items:center}
        .p3s-parts{max-height:118px;overflow-y:auto;border-bottom:1px solid ${brdCol};padding:4px}
        .p3s-part-row{display:flex;align-items:center;justify-content:space-between;gap:6px;padding:4px 7px;border-radius:6px;cursor:pointer;font-size:11.5px}
        .p3s-part-row:hover{background:${panelSurf}}
        .p3s-part-row.sel{background:rgba(79,70,229,0.14);color:#4f46e5;font-weight:600}
        .p3s-props{flex:1;overflow-y:auto;padding:8px;display:flex;flex-direction:column;gap:7px}
        .p3s-row{display:flex;align-items:center;justify-content:space-between;gap:6px}
        .p3s-row label{font-size:11px;color:${mutedCol};white-space:nowrap}
        .p3s-in{width:100%;height:24px;padding:0 6px;border-radius:6px;border:1px solid ${brdCol};background:${panelSurf};color:${fgCol};font-size:11.5px}
        .p3s-xyz{display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px}
        .p3s-shell{position:relative!important}
        .p3s-top{position:absolute!important;top:10px!important;left:50%!important;transform:translateX(-50%)!important;z-index:8!important;max-width:calc(100% - 20px)!important;width:fit-content!important;background:${isLight ? 'rgba(255,255,255,0.74)' : 'rgba(15,23,42,0.72)'}!important;backdrop-filter:blur(14px)!important;-webkit-backdrop-filter:blur(14px)!important;border:1px solid ${isLight ? 'rgba(99,102,241,0.16)' : 'rgba(148,163,184,0.22)'}!important;border-radius:999px!important;box-shadow:0 8px 24px rgba(15,23,42,0.12)!important;flex-wrap:nowrap!important;overflow-x:auto!important;scrollbar-width:none!important;-webkit-overflow-scrolling:touch;padding:4px 8px!important;min-height:34px!important;gap:5px!important}
        .p3s-top::-webkit-scrollbar{display:none}
        .p3s-top .p3s-in{border-radius:999px!important;border:1px solid transparent!important;background:${isLight ? 'rgba(15,23,42,0.05)' : 'rgba(255,255,255,0.08)'}!important;height:26px!important;padding:0 9px!important;font-weight:500}
        .p3s-top .p3s-btn{border-radius:999px!important;height:26px!important;padding:0 10px!important;border:1px solid transparent!important}
        .p3s-tl{position:absolute!important;bottom:10px!important;left:10px!important;right:10px!important;z-index:8!important;display:flex;align-items:center;gap:8px;padding:6px 10px;background:${isLight ? 'rgba(255,255,255,0.78)' : 'rgba(15,23,42,0.76)'};backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid ${isLight ? 'rgba(99,102,241,0.16)' : 'rgba(148,163,184,0.22)'};border-radius:999px;box-shadow:0 8px 24px rgba(15,23,42,0.14);flex-wrap:nowrap;flex-shrink:0}
        .p3s-tl .p3s-btn{border-radius:999px!important;height:28px!important;padding:0 12px!important;display:inline-flex!important;align-items:center!important;gap:5px!important}
        .p3s-tl .p3s-in{border-radius:999px!important;height:26px!important}
        .p3s-range{flex:1;min-width:90px;accent-color:#4f46e5;cursor:pointer}
        .p3s-time{font-family:ui-monospace,monospace;font-size:11px;min-width:68px;text-align:center;color:${mutedCol}}
        .p3s-grp{flex-wrap:nowrap!important;flex-shrink:0!important}
        .p3s-btn{white-space:nowrap!important;flex-shrink:0!important}
        @media (max-width: 600px){ .p3s-hud{display:none!important} .p3s-insp{right:8px!important;top:54px!important;bottom:60px!important;width:228px;max-width:78%} }
      </style>
      <div class="p3s-shell">
        <div class="p3s-top">
          <div class="p3s-grp">
            <select id="p3sCamSel" class="p3s-in" style="width:auto;height:26px;padding:0 6px;font-size:11.5px;cursor:pointer" title="${_t3d('เลือกมุมกล้อง')}">
              <option value="iso">${_t3d('มุม: Iso')}</option>
              <option value="front">${_t3d('มุม: Front')}</option>
              <option value="top">${_t3d('มุม: Top')}</option>
              <option value="right">${_t3d('มุม: Right')}</option>
            </select>
            <select id="p3sShadeSel" class="p3s-in" style="width:auto;height:26px;padding:0 6px;font-size:11.5px;cursor:pointer" title="${_t3d('โหมดการแสดงผล')}">
              <option value="shaded">Shaded</option>
              <option value="wire">Wire</option>
              <option value="xray">X-Ray</option>
            </select>
          </div>
          <div class="p3s-grp">
            <button type="button" class="p3s-btn active" id="p3sGridBtn" title="${_t3d('แสดง/ซ่อนเส้นตาราง')}">Grid</button>
            <button type="button" class="p3s-btn" id="p3sInspToggle" title="${_t3d('เปิด/ปิดแผงปรับแต่งชิ้นส่วน')}">${_t3d('ชิ้นส่วน')}</button>
          </div>
        </div>
        <div class="p3s-main">
          <div class="p3s-stage">
            <canvas id="${containerId}_cvs" class="p3s-canvas"></canvas>
            <div class="p3s-hud">${_t3d('ลาก: หมุน · ลูกกลิ้ง/2นิ้ว: ซูม · แตะชิ้นงาน: เลือกปรับแต่ง')}</div>
          </div>
          <div class="p3s-insp collapsed" id="${containerId}_insp">
            <div class="p3s-insp-head"><span>${_t3d('ชิ้นส่วน')} (${spec.objects.length})</span><button type="button" class="p3s-btn" id="p3sAddKfBtn" style="height:22px;font-size:10.5px">+ Keyframe</button></div>
            <div class="p3s-parts" id="${containerId}_parts"></div>
            <div class="p3s-props" id="${containerId}_props"></div>
          </div>
        </div>
        <div class="p3s-tl">
          <button type="button" class="p3s-btn" id="${containerId}_play"><svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg><span>${_t3d('เล่น')}</span></button>
          <input type="range" class="p3s-range" id="${containerId}_scrub" min="0" max="${duration}" step="0.02" value="0" />
          <span class="p3s-time" id="${containerId}_time">0.00 / ${duration.toFixed(1)}s</span>
          <select id="${containerId}_spd" class="p3s-in" style="width:58px;height:26px">
            <option value="0.5">0.5x</option>
            <option value="1" selected>1x</option>
            <option value="2">2x</option>
          </select>
        </div>
      </div>
    `;

    var cvs = document.getElementById(containerId + '_cvs');
    var inspEl = document.getElementById(containerId + '_insp');
    var partsEl = document.getElementById(containerId + '_parts');
    var propsEl = document.getElementById(containerId + '_props');
    var playBtn = document.getElementById(containerId + '_play');
    var scrubEl = document.getElementById(containerId + '_scrub');
    var timeEl = document.getElementById(containerId + '_time');
    var spdEl = document.getElementById(containerId + '_spd');
    var inspToggle = root.querySelector('#p3sInspToggle');
    var addKfBtn = root.querySelector('#p3sAddKfBtn');
    var gridBtn = root.querySelector('#p3sGridBtn');

    if (inspToggle && inspEl) {
      inspToggle.onclick = function () {
        inspEl.classList.toggle('collapsed');
        inspToggle.classList.toggle('active', !inspEl.classList.contains('collapsed'));
      };
    }

    function bootThree() {
      if (!window.THREE) {
        // Software wireframe fallback if CDN offline
        var ctx = cvs.getContext('2d');
        var W = cvs.width = cvs.parentElement.clientWidth || 420;
        var H = cvs.height = cvs.parentElement.clientHeight || 300;
        ctx.fillStyle = fgCol;
        ctx.font = '13px Inter, sans-serif';
        ctx.fillText(_t3d('Three.js กำลังออฟไลน์ — แสดงข้อมูลชิ้นส่วน') + ' ' + spec.objects.length, 16, 36);
        return;
      }

      var THREE = window.THREE;
      var renderer = new THREE.WebGLRenderer({ canvas: cvs, antialias: true, alpha: true });
      renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      if (THREE.SRGBColorSpace) renderer.outputColorSpace = THREE.SRGBColorSpace;
      if (THREE.ACESFilmicToneMapping) {
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.1;
      }

      var scene = new THREE.Scene();
      var camera = new THREE.PerspectiveCamera(42, 1.5, 0.05, 300);

      // 3-Point CAD Studio Lighting
      scene.add(new THREE.HemisphereLight(0xffffff, isLight ? 0xcbd5e1 : 0x1e293b, 0.85));
      var keyLight = new THREE.DirectionalLight(0xffffff, 1.25);
      keyLight.position.set(6, 10, 7);
      keyLight.castShadow = true;
      keyLight.shadow.mapSize.width = 1024;
      keyLight.shadow.mapSize.height = 1024;
      scene.add(keyLight);
      var rimLight = new THREE.DirectionalLight(0x818cf8, 0.55);
      rimLight.position.set(-7, 5, -6);
      scene.add(rimLight);
      var fillLight = new THREE.DirectionalLight(0x38bdf8, 0.35);
      fillLight.position.set(0, -4, 6);
      scene.add(fillLight);

      var gridHelper = new THREE.GridHelper(16, 16, isLight ? 0x94a3b8 : 0x334155, isLight ? 0xdbe2ee : 0x1e293b);
      scene.add(gridHelper);
      var axesHelper = new THREE.AxesHelper(2.2);
      axesHelper.position.y = 0.01;
      scene.add(axesHelper);

      if (gridBtn) {
        gridBtn.classList.add('active');
        gridBtn.onclick = function () {
          gridHelper.visible = !gridHelper.visible;
          axesHelper.visible = gridHelper.visible;
          gridBtn.classList.toggle('active', gridHelper.visible);
        };
      }

      // Procedural Texture Factory
      var texCache = {};
      function getProceduralTexture(kind) {
        if (!kind || kind === 'matte' || kind === 'metal' || kind === 'glass' || kind === 'neon') return null;
        if (texCache[kind]) return texCache[kind];
        var c = document.createElement('canvas');
        c.width = 256; c.height = 256;
        var g = c.getContext('2d');
        if (kind === 'brushed_metal') {
          g.fillStyle = '#d4d8df'; g.fillRect(0, 0, 256, 256);
          for (var y = 0; y < 256; y++) {
            var v = 195 + Math.floor(Math.random() * 45);
            g.fillStyle = 'rgb(' + v + ',' + v + ',' + (v + 5) + ')';
            g.fillRect(0, y, 256, 1);
          }
        } else if (kind === 'carbon') {
          g.fillStyle = '#181c24'; g.fillRect(0, 0, 256, 256);
          for (var cy = 0; cy < 256; cy += 16) {
            for (var cx = 0; cx < 256; cx += 16) {
              g.fillStyle = ((cx + cy) / 16) % 2 === 0 ? '#2a3140' : '#11151d';
              g.fillRect(cx, cy, 14, 14);
            }
          }
        } else if (kind === 'wood') {
          g.fillStyle = '#b67c46'; g.fillRect(0, 0, 256, 256);
          for (var wy = 0; wy < 256; wy += 3) {
            g.strokeStyle = wy % 6 === 0 ? 'rgba(92,52,20,0.35)' : 'rgba(235,190,130,0.22)';
            g.beginPath(); g.moveTo(0, wy);
            g.bezierCurveTo(85, wy + Math.sin(wy * 0.1) * 5, 170, wy - Math.cos(wy * 0.1) * 5, 256, wy);
            g.stroke();
          }
        } else if (kind === 'fabric' || kind === 'velvet') {
          g.fillStyle = '#e5e7eb'; g.fillRect(0, 0, 256, 256);
          for (var fy = 0; fy < 256; fy += 4) {
            for (var fx = 0; fx < 256; fx += 4) {
              var shade = 215 + (((fx + fy) % 8 === 0) ? 16 : -10) + Math.floor(Math.random() * 10);
              g.fillStyle = 'rgb(' + shade + ',' + shade + ',' + shade + ')';
              g.fillRect(fx, fy, 3, 3);
            }
          }
        } else if (kind === 'leather') {
          g.fillStyle = '#d6cfc7'; g.fillRect(0, 0, 256, 256);
          for (var li = 0; li < 420; li++) {
            var lx2 = Math.random() * 256, ly2 = Math.random() * 256, lr2 = 2 + Math.random() * 5;
            g.fillStyle = li % 2 === 0 ? 'rgba(0,0,0,0.06)' : 'rgba(255,255,255,0.06)';
            g.beginPath(); g.arc(lx2, ly2, lr2, 0, Math.PI * 2); g.fill();
          }
        } else if (kind === 'checker' || kind === 'grid') {
          g.fillStyle = '#e2e8f0'; g.fillRect(0, 0, 256, 256);
          g.fillStyle = kind === 'grid' ? '#cbd5e1' : '#94a3b8';
          if (kind === 'grid') {
            for (var i = 0; i <= 256; i += 32) { g.fillRect(i, 0, 2, 256); g.fillRect(0, i, 256, 2); }
          } else {
            for (var y2 = 0; y2 < 256; y2 += 32) for (var x2 = 0; x2 < 256; x2 += 32) if (((x2 + y2) / 32) % 2 === 0) g.fillRect(x2, y2, 32, 32);
          }
        }
        var tex = new THREE.CanvasTexture(c);
        tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(2, 2);
        texCache[kind] = tex;
        return tex;
      }

      // Parametric + Curved CAD Geometry Builder
      function buildGeometry(o) {
        var t = String(o.type || 'box').toLowerCase();
        var sz = Array.isArray(o.size) ? o.size : [Number(o.size || 1), Number(o.size || 1), Number(o.size || 1)];
        var sx = Number(sz[0] || 1), sy = Number(sz[1] || sx), szz = Number(sz[2] || sx);

        if (t === 'rounded_box' && THREE.ExtrudeGeometry && THREE.Shape) {
          var r = Math.min(sx, sy, szz) * Number(o.bevel || 0.16);
          var w = Math.max(0.05, sx - 2 * r), h = Math.max(0.05, sy - 2 * r), d = Math.max(0.05, szz - 2 * r);
          var sh = new THREE.Shape();
          var x0 = -w / 2, y0 = -h / 2;
          sh.moveTo(x0, y0);
          sh.lineTo(x0 + w, y0);
          sh.lineTo(x0 + w, y0 + h);
          sh.lineTo(x0, y0 + h);
          sh.closePath();
          var geo = new THREE.ExtrudeGeometry(sh, { depth: d, bevelEnabled: true, bevelSegments: 5, steps: 1, bevelSize: r, bevelThickness: r });
          geo.center();
          return geo;
        }
        if (t === 'sphere') return new THREE.SphereGeometry(sx * 0.55, 36, 28);
        if (t === 'hemisphere') return new THREE.SphereGeometry(sx * 0.55, 36, 24, 0, Math.PI * 2, 0, Math.PI / 2);
        if (t === 'cylinder') return new THREE.CylinderGeometry(Number(o.radiusTop != null ? o.radiusTop : sx * 0.5), Number(o.radiusBottom != null ? o.radiusBottom : sx * 0.5), sy, 36);
        if (t === 'cone') return new THREE.ConeGeometry(sx * 0.55, sy, 36);
        if (t === 'capsule' && THREE.CapsuleGeometry) return new THREE.CapsuleGeometry(sx * 0.36, Math.max(0.1, sy - sx * 0.72), 16, 24);
        if (t === 'torus') return new THREE.TorusGeometry(sx * 0.55, Number(o.tube || sx * 0.18), 20, 48);
        if (t === 'torus_knot') return new THREE.TorusKnotGeometry(sx * 0.45, sx * 0.14, 96, 18);
        if (t === 'icosahedron') return new THREE.IcosahedronGeometry(sx * 0.55, Number(o.detail || 0));
        if (t === 'dodecahedron') return new THREE.DodecahedronGeometry(sx * 0.55, 0);
        if (t === 'octahedron') return new THREE.OctahedronGeometry(sx * 0.55, 0);
        if (t === 'ring') return new THREE.TorusGeometry(sx * 0.6, sx * 0.08, 16, 48);
        if (t === 'plane') return new THREE.BoxGeometry(sx, 0.04, szz);

        // 3D Curved Tube along points [[x,y,z], ...]
        if (t === 'tube' && Array.isArray(o.points) && o.points.length >= 2 && THREE.CatmullRomCurve3) {
          var v3s = o.points.map(function (p) { return new THREE.Vector3(Number(p[0] || 0), Number(p[1] || 0), Number(p[2] || 0)); });
          var curve = new THREE.CatmullRomCurve3(v3s, !!o.closed);
          return new THREE.TubeGeometry(curve, Number(o.segments || 48), Number(o.radius || 0.12), 18, !!o.closed);
        }
        // 360° Revolved Lathe profile [[r, y], ...] (cups, bottles, rims, domes, nozzles)
        if (t === 'lathe' && Array.isArray(o.points) && o.points.length >= 2 && THREE.LatheGeometry) {
          var v2s = o.points.map(function (p) { return new THREE.Vector2(Math.max(0.001, Number(p[0] || 0)), Number(p[1] || 0)); });
          return new THREE.LatheGeometry(v2s, Number(o.segments || 48));
        }
        // 2D Profile Extrusion with smooth CAD Bevel [[x, y], ...]
        if (t === 'extrude' && Array.isArray(o.points) && o.points.length >= 3 && THREE.ExtrudeGeometry) {
          var shape = new THREE.Shape();
          o.points.forEach(function (p, i) {
            if (i === 0) shape.moveTo(Number(p[0] || 0), Number(p[1] || 0));
            else shape.lineTo(Number(p[0] || 0), Number(p[1] || 0));
          });
          shape.closePath();
          var exGeo = new THREE.ExtrudeGeometry(shape, {
            depth: Number(o.depth || szz || 0.4),
            bevelEnabled: o.bevelEnabled !== false,
            bevelThickness: Number(o.bevelThickness || 0.06),
            bevelSize: Number(o.bevelSize || 0.05),
            bevelSegments: 4
          });
          exGeo.center();
          return exGeo;
        }
        return new THREE.BoxGeometry(sx, sy, szz);
      }

      var shadeMode = 'shaded';
      function buildMaterial(o) {
        var colVal = (typeof o.color === 'number') ? o.color : (o.color || '#4f46e5');
        var matKind = String(o.material || 'matte').toLowerCase();
        var tex = getProceduralTexture(matKind);
        var isGlass = matKind === 'glass' || (o.opacity != null && Number(o.opacity) < 0.98);
        var mOpts = {
          color: colVal,
          metalness: Number(o.metalness != null ? o.metalness : (matKind === 'metal' || matKind === 'brushed_metal' ? 0.85 : 0.18)),
          roughness: Number(o.roughness != null ? o.roughness : (isGlass ? 0.08 : 0.42)),
          transparent: isGlass || shadeMode === 'xray',
          opacity: shadeMode === 'xray' ? 0.32 : Number(o.opacity != null ? o.opacity : (isGlass ? 0.42 : 1.0)),
          wireframe: !!o.wireframe || shadeMode === 'wire',
          side: THREE.DoubleSide
        };
        if (tex) mOpts.map = tex;
        if (matKind === 'neon' || o.emissive) {
          mOpts.emissive = o.emissive || colVal;
          mOpts.emissiveIntensity = Number(o.emissiveIntensity != null ? o.emissiveIntensity : 0.85);
        }
        return new THREE.MeshStandardMaterial(mOpts);
      }

      var assembly = new THREE.Group();
      scene.add(assembly);
      var meshMap = {};
      var allMeshes = [];

      spec.objects.forEach(function (o) {
        var mesh = new THREE.Mesh(buildGeometry(o), buildMaterial(o));
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        mesh.position.set(o.pos[0], o.pos[1], o.pos[2]);
        mesh.rotation.set(o.rot[0], o.rot[1], o.rot[2]);
        mesh.scale.set(o.scale[0], o.scale[1], o.scale[2]);
        mesh.userData = { spec: o, basePos: o.pos.slice(), baseRot: o.rot.slice(), baseScale: o.scale.slice() };
        meshMap[o.id] = mesh;
        allMeshes.push(mesh);
      });
      // Attach hierarchy (parent-child)
      spec.objects.forEach(function (o) {
        var mesh = meshMap[o.id];
        if (o.parent && meshMap[o.parent] && meshMap[o.parent] !== mesh) {
          meshMap[o.parent].add(mesh);
        } else {
          assembly.add(mesh);
        }
      });

      // Auto-frame camera to bounding box
      var bbox = new THREE.Box3().setFromObject(assembly);
      var center = new THREE.Vector3();
      var bsize = new THREE.Vector3();
      bbox.getCenter(center);
      bbox.getSize(bsize);
      var maxDim = Math.max(bsize.x, bsize.y, bsize.z, 1.5);
      var target = center.clone();
      var camRadius = maxDim * 2.15;
      var camTheta = Math.PI * 0.25;
      var camPhi = Math.PI * 0.36;

      function updateCamera() {
        var sinP = Math.sin(camPhi);
        camera.position.set(
          target.x + camRadius * sinP * Math.sin(camTheta),
          target.y + camRadius * Math.cos(camPhi),
          target.z + camRadius * sinP * Math.cos(camTheta)
        );
        camera.lookAt(target);
      }
      updateCamera();

      // Camera view presets (compact dropdown)
      var camSel = root.querySelector('#p3sCamSel');
      if (camSel) {
        camSel.onchange = function () {
          var v = camSel.value;
          if (v === 'iso') { camTheta = Math.PI * 0.25; camPhi = Math.PI * 0.36; }
          else if (v === 'front') { camTheta = 0; camPhi = Math.PI * 0.5; }
          else if (v === 'top') { camTheta = 0; camPhi = 0.06; }
          else if (v === 'right') { camTheta = Math.PI * 0.5; camPhi = Math.PI * 0.5; }
          camRadius = maxDim * 2.15;
          updateCamera();
        };
      }

      // Shading modes (compact dropdown)
      var shadeSel = root.querySelector('#p3sShadeSel');
      if (shadeSel) {
        shadeSel.onchange = function () {
          shadeMode = shadeSel.value;
          allMeshes.forEach(function (m) {
            if (m.material) m.material.dispose();
            m.material = buildMaterial(m.userData.spec);
          });
        };
      }

      // Selection + Inspector UI
      var selectedId = spec.objects[0] ? spec.objects[0].id : null;
      function toHexColor(c) {
        if (typeof c === 'number') return '#' + ('000000' + c.toString(16)).slice(-6);
        var s = String(c || '#4f46e5');
        return /^#[0-9a-fA-F]{6}$/.test(s) ? s : '#4f46e5';
      }

      function renderPartsList() {
        if (!partsEl) return;
        partsEl.innerHTML = spec.objects.map(function (o) {
          var sel = o.id === selectedId ? ' sel' : '';
          return '<div class="p3s-part-row' + sel + '" data-pid="' + o.id + '">' +
            '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + (o.label || o.id) + '</span>' +
            '<span style="width:10px;height:10px;border-radius:99px;background:' + toHexColor(o.color) + ';flex-shrink:0;border:1px solid rgba(0,0,0,0.18)"></span>' +
            '</div>';
        }).join('');
        partsEl.querySelectorAll('.p3s-part-row').forEach(function (el) {
          el.onclick = function () { selectedId = el.getAttribute('data-pid'); renderPartsList(); renderProps(); };
        });
      }

      function renderProps() {
        if (!propsEl) return;
        var o = spec.objects.find(function (x) { return x.id === selectedId; });
        var mesh = o ? meshMap[o.id] : null;
        if (!o || !mesh) { propsEl.innerHTML = '<div style="opacity:.6">' + _t3d('เลือกชิ้นส่วนเพื่อปรับแต่ง') + '</div>'; return; }
        propsEl.innerHTML = `
          <div style="font-weight:600;font-size:12px">${o.label} <span style="opacity:.55;font-weight:400">(${o.type})</span></div>
          <div class="p3s-row"><label>${_t3d('สี')}</label><input type="color" id="p3pCol" value="${toHexColor(o.color)}" style="width:48px;height:24px;border:none;background:none;cursor:pointer" /></div>
          <div class="p3s-row"><label>${_t3d('พื้นผิว')}</label>
            <select id="p3pMat" class="p3s-in" style="width:130px">
              <option value="matte">${_t3d('Matte (ด้าน)')}</option>
              <option value="metal">${_t3d('Metal (โลหะเงา)')}</option>
              <option value="brushed_metal">Brushed Metal</option>
              <option value="carbon">Carbon Fiber</option>
              <option value="fabric">${_t3d('Fabric (ผ้า/กำมะหยี่)')}</option>
              <option value="leather">${_t3d('Leather (หนัง)')}</option>
              <option value="wood">${_t3d('Wood (ลายไม้)')}</option>
              <option value="glass">${_t3d('Glass (โปร่งใส)')}</option>
              <option value="neon">${_t3d('Neon (เรืองแสง)')}</option>
              <option value="grid">CAD Grid</option>
            </select>
          </div>
          <div class="p3s-row"><label>${_t3d('โลหะ')}</label><input type="range" id="p3pMet" min="0" max="1" step="0.05" value="${o.metalness}" style="width:120px;accent-color:#4f46e5" /></div>
          <div class="p3s-row"><label>${_t3d('ผิวหยาบ')}</label><input type="range" id="p3pRgh" min="0.05" max="1" step="0.05" value="${o.roughness}" style="width:120px;accent-color:#4f46e5" /></div>
          <div style="font-size:10.5px;color:${mutedCol}">${_t3d('ตำแหน่ง (X / Y / Z)')}</div>
          <div class="p3s-xyz">
            <input type="number" step="0.1" class="p3s-in" id="p3pPx" value="${mesh.position.x.toFixed(2)}" />
            <input type="number" step="0.1" class="p3s-in" id="p3pPy" value="${mesh.position.y.toFixed(2)}" />
            <input type="number" step="0.1" class="p3s-in" id="p3pPz" value="${mesh.position.z.toFixed(2)}" />
          </div>
          <div style="font-size:10.5px;color:${mutedCol}">${_t3d('หมุนองศา (RX / RY / RZ)')}</div>
          <div class="p3s-xyz">
            <input type="number" step="5" class="p3s-in" id="p3pRx" value="${Math.round(mesh.rotation.x * 57.2958)}" />
            <input type="number" step="5" class="p3s-in" id="p3pRy" value="${Math.round(mesh.rotation.y * 57.2958)}" />
            <input type="number" step="5" class="p3s-in" id="p3pRz" value="${Math.round(mesh.rotation.z * 57.2958)}" />
          </div>
        `;
        var matSel = propsEl.querySelector('#p3pMat');
        if (matSel) matSel.value = o.material || 'matte';

        function applyMat() {
          o.color = propsEl.querySelector('#p3pCol').value;
          o.material = matSel.value;
          o.metalness = Number(propsEl.querySelector('#p3pMet').value);
          o.roughness = Number(propsEl.querySelector('#p3pRgh').value);
          if (mesh.material) mesh.material.dispose();
          mesh.material = buildMaterial(o);
          renderPartsList();
        }
        function applyXform() {
          var px = Number(propsEl.querySelector('#p3pPx').value || 0);
          var py = Number(propsEl.querySelector('#p3pPy').value || 0);
          var pz = Number(propsEl.querySelector('#p3pPz').value || 0);
          var rx = Number(propsEl.querySelector('#p3pRx').value || 0) * Math.PI / 180;
          var ry = Number(propsEl.querySelector('#p3pRy').value || 0) * Math.PI / 180;
          var rz = Number(propsEl.querySelector('#p3pRz').value || 0) * Math.PI / 180;
          mesh.position.set(px, py, pz);
          mesh.rotation.set(rx, ry, rz);
          mesh.userData.basePos = [px, py, pz];
          mesh.userData.baseRot = [rx, ry, rz];
          o.pos = [px, py, pz];
          o.rot = [rx, ry, rz];
        }
        ['#p3pCol', '#p3pMat', '#p3pMet', '#p3pRgh'].forEach(function (sel) {
          var el = propsEl.querySelector(sel);
          if (el) el.addEventListener('input', applyMat);
        });
        ['#p3pPx', '#p3pPy', '#p3pPz', '#p3pRx', '#p3pRy', '#p3pRz'].forEach(function (sel) {
          var el = propsEl.querySelector(sel);
          if (el) el.addEventListener('change', applyXform);
        });
      }
      renderPartsList();
      renderProps();

      // Keyframe Timeline Engine
      var curTime = 0;
      var isPlaying = false;
      var playSpeed = 1;
      var _svgPlay = '<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>';
      var _svgPause = '<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 5h4v14H6zm8 0h4v14h-4z"/></svg>';
      function _renderPlayBtnState() {
        if (!playBtn) return;
        playBtn.innerHTML = isPlaying
          ? (_svgPause + '<span>' + _t3d('หยุด') + '</span>')
          : (_svgPlay + '<span>' + _t3d('เล่น') + '</span>');
        playBtn.classList.toggle('active', isPlaying);
      }
      if (playBtn) {
        playBtn.onclick = function () {
          isPlaying = !isPlaying;
          _renderPlayBtnState();
        };
        _renderPlayBtnState();
      }
      if (spdEl) spdEl.onchange = function () { playSpeed = Number(spdEl.value || 1); };
      if (scrubEl) {
        scrubEl.oninput = function () {
          curTime = Number(scrubEl.value || 0);
          applyAnimationAt(curTime);
        };
      }
      if (addKfBtn) {
        addKfBtn.onclick = function () {
          var o = spec.objects.find(function (x) { return x.id === selectedId; });
          var mesh = o ? meshMap[o.id] : null;
          if (!o || !mesh) return;
          if (!Array.isArray(o.keyframes)) o.keyframes = [];
          o.keyframes = o.keyframes.filter(function (k) { return Math.abs(Number(k.t) - curTime) > 0.05; });
          o.keyframes.push({
            t: Number(curTime.toFixed(2)),
            pos: [mesh.position.x, mesh.position.y, mesh.position.z],
            rot: [mesh.rotation.x, mesh.rotation.y, mesh.rotation.z],
            scale: [mesh.scale.x, mesh.scale.y, mesh.scale.z]
          });
          o.keyframes.sort(function (a, b) { return a.t - b.t; });
          addKfBtn.textContent = _t3d('✓ บันทึกแล้ว');
          setTimeout(function () { addKfBtn.textContent = '+ Keyframe'; }, 900);
        };
      }

      function lerpArr(a, b, u) {
        return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];
      }
      function smoothstep(u) { return u * u * (3 - 2 * u); }

      function applyAnimationAt(t) {
        allMeshes.forEach(function (m) {
          var o = m.userData.spec;
          var bp = m.userData.basePos, br = m.userData.baseRot, bs = m.userData.baseScale;
          var kfs = Array.isArray(o.keyframes) && o.keyframes.length ? o.keyframes : null;
          if (kfs) {
            var k0 = kfs[0], k1 = kfs[kfs.length - 1];
            for (var i = 0; i < kfs.length - 1; i++) {
              if (t >= kfs[i].t && t <= kfs[i + 1].t) { k0 = kfs[i]; k1 = kfs[i + 1]; break; }
            }
            var span = Math.max(0.0001, (k1.t - k0.t));
            var u = k1.t === k0.t ? 0 : smoothstep(Math.max(0, Math.min(1, (t - k0.t) / span)));
            var p = lerpArr(k0.pos || bp, k1.pos || bp, u);
            var r = lerpArr(k0.rot || br, k1.rot || br, u);
            var s = lerpArr(k0.scale || bs, k1.scale || bs, u);
            m.position.set(p[0], p[1], p[2]);
            m.rotation.set(r[0], r[1], r[2]);
            m.scale.set(s[0], s[1], s[2]);
          } else if (o.motion && typeof o.motion === 'object') {
            var mo = o.motion;
            var px = bp[0] + (mo.bobX ? Math.sin(t * (mo.speed || 2)) * mo.bobX : 0);
            var py = bp[1] + (mo.bobY ? Math.sin(t * (mo.speed || 2)) * mo.bobY : 0);
            var pz = bp[2] + (mo.bobZ ? Math.cos(t * (mo.speed || 2)) * mo.bobZ : 0);
            if (mo.orbitR) {
              px = Math.cos(t * (mo.speed || 1.5)) * mo.orbitR;
              pz = Math.sin(t * (mo.speed || 1.5)) * mo.orbitR;
            }
            m.position.set(px, py, pz);
            m.rotation.set(
              br[0] + (mo.spinX ? t * mo.spinX : 0) + (mo.swingX ? Math.sin(t * (mo.speed || 2)) * mo.swingX : 0),
              br[1] + (mo.spinY ? t * mo.spinY : 0) + (mo.swingY ? Math.sin(t * (mo.speed || 2)) * mo.swingY : 0),
              br[2] + (mo.spinZ ? t * mo.spinZ : 0) + (mo.swingZ ? Math.sin(t * (mo.speed || 2)) * mo.swingZ : 0)
            );
          } else if (o.spin) {
            m.rotation.set(br[0], br[1] + t * 0.9, br[2]);
          }
        });
        // v256: For static 3D models without custom keyframes/motion/spin, Play smoothly rotates 360deg studio turntable
        var _hasMeshAnim = allMeshes.some(function (m) {
          var sp = m.userData && m.userData.spec;
          return sp && ((Array.isArray(sp.keyframes) && sp.keyframes.length > 1) || (sp.motion && typeof sp.motion === 'object') || !!sp.spin);
        });
        if (!_hasMeshAnim && !dragMode && duration > 0) {
          if (typeof scene !== 'undefined' && allMeshes.length) {
            var _angle = (t / duration) * Math.PI * 2;
            allMeshes.forEach(function (m) {
              var br = m.userData.baseRot || [0, 0, 0];
              var bp = m.userData.basePos || [0, 0, 0];
              var ca = Math.cos(_angle), sa = Math.sin(_angle);
              m.position.set(bp[0] * ca - bp[2] * sa, bp[1], bp[0] * sa + bp[2] * ca);
              m.rotation.set(br[0], br[1] + _angle, br[2]);
            });
          }
        }
        if (scrubEl) scrubEl.value = String(t.toFixed(2));
        if (timeEl) timeEl.textContent = t.toFixed(2) + ' / ' + duration.toFixed(1) + 's';
      }

      // Orbit / Pinch-Zoom / Raycast Click Picking
      var dragMode = 0, lx = 0, ly = 0, downX = 0, downY = 0, pinchDist = 0;
      var raycaster = new THREE.Raycaster();
      var pointer = new THREE.Vector2();

      cvs.addEventListener('pointerdown', function (e) {
        dragMode = (e.button === 2 || e.shiftKey) ? 2 : 1;
        lx = downX = e.clientX; ly = downY = e.clientY;
        cvs.setPointerCapture(e.pointerId);
      });
      cvs.addEventListener('pointermove', function (e) {
        if (!dragMode) return;
        var dx = e.clientX - lx, dy = e.clientY - ly;
        lx = e.clientX; ly = e.clientY;
        if (dragMode === 1) {
          camTheta -= dx * 0.008;
          camPhi = Math.max(0.06, Math.min(Math.PI - 0.06, camPhi - dy * 0.008));
        } else {
          target.x -= dx * 0.004 * camRadius;
          target.y += dy * 0.004 * camRadius;
        }
        updateCamera();
      });
      cvs.addEventListener('pointerup', function (e) {
        var moved = Math.hypot(e.clientX - downX, e.clientY - downY);
        dragMode = 0;
        if (moved < 5) {
          var rect = cvs.getBoundingClientRect();
          pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
          pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
          raycaster.setFromCamera(pointer, camera);
          var hits = raycaster.intersectObjects(allMeshes, false);
          if (hits.length && hits[0].object && hits[0].object.userData.spec) {
            selectedId = hits[0].object.userData.spec.id;
            if (inspEl && inspEl.classList.contains('collapsed')) {
              inspEl.classList.remove('collapsed');
              if (inspToggle) inspToggle.classList.add('active');
            }
            renderPartsList();
            renderProps();
          }
        }
      });
      cvs.addEventListener('contextmenu', function (e) { e.preventDefault(); });
      cvs.addEventListener('wheel', function (e) {
        e.preventDefault();
        camRadius = Math.max(1.2, Math.min(80, camRadius * (e.deltaY > 0 ? 1.1 : 0.9)));
        updateCamera();
      }, { passive: false });
      cvs.addEventListener('touchstart', function (e) {
        if (e.touches && e.touches.length === 2) {
          pinchDist = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
        }
      }, { passive: true });
      cvs.addEventListener('touchmove', function (e) {
        if (e.touches && e.touches.length === 2 && pinchDist > 0) {
          var nd = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
          camRadius = Math.max(1.2, Math.min(80, camRadius * (pinchDist / Math.max(10, nd))));
          pinchDist = nd;
          updateCamera();
        }
      }, { passive: true });

      function resize() {
        var W = cvs.parentElement.clientWidth || 480;
        var H = cvs.parentElement.clientHeight || 320;
        camera.aspect = W / Math.max(1, H);
        camera.updateProjectionMatrix();
        renderer.setSize(W, H, false);
      }
      resize();
      window.addEventListener('resize', resize);
      if (window.ResizeObserver) {
        try { new ResizeObserver(resize).observe(cvs.parentElement); } catch (_) {}
      }

      var lastTs = performance.now();
      (function animate(now) {
        requestAnimationFrame(animate);
        var dt = Math.min(0.1, (now - lastTs) / 1000);
        lastTs = now;
        if (isPlaying) {
          curTime = (curTime + dt * playSpeed) % duration;
          applyAnimationAt(curTime);
        }
        renderer.render(scene, camera);
      })(lastTs);
    }

    var tries = 0;
    (function waitLib() {
      if (window.THREE || ++tries >= 60) bootThree();
      else setTimeout(waitLib, 80);
    })();
  };
})();
