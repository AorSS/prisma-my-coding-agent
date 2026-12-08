/**
 * Prisma Gemini Live Native Voice Engine, Audio Pipeline & Voice Overlay
 */
function _isVoiceLocaleEn() {
  try {
    if (window.PrismaI18n && window.PrismaI18n.locale) return window.PrismaI18n.locale !== 'th';
    return (localStorage.getItem('prisma_ui_lang') || 'en') !== 'th';
  } catch (_) { return false; }
}
function _setVoiceStatusText(lbl, thText, enText) {
  if (!lbl) return;
  const th = String(thText || '');
  const en = String(enText !== undefined && enText !== null ? enText : th);
  const next = _isVoiceLocaleEn() ? en : th;
  lbl.dataset.statusTh = th;
  lbl.dataset.statusEn = en;
  if (lbl.dataset.statusRaw === next && lbl.textContent === next) return;
  lbl.dataset.statusRaw = next;
  lbl.textContent = next;
}

function openPrismaVoiceMode() {
  const m = document.getElementById('prismaVoiceModal');
  if (!m) return;
  prismaVoice.open = true;
  m.classList.add('open');
  const sArts = (lastStateCache && Array.isArray(lastStateCache.session_artifacts)) ? lastStateCache.session_artifacts : [];
  if (sArts.length) {
    prismaLiveEngine.visualCards = sArts.slice().reverse().map(a => ({
      id: a.id || ('vc_' + Date.now()),
      title: a.title || 'พรีเซนต์',
      mode: a.kind || 'html',
      content: a.content || '',
      ts: Date.now(),
    }));
    prismaLiveEngine.visualIdx = prismaLiveEngine.visualCards.length - 1;
    _paintVoiceVisualGalleryCard(false);
  }
  renderTopProfileAndSessionBar();
  renderVoiceOverlayMessages();
  startPrismaVoiceCanvas();
}
function setVoiceStageView(view) {
  const stage = document.getElementById('voiceStageCenter');
  const panel = document.getElementById('voiceVisualPanel');
  const bV = document.getElementById('vTabVoice');
  const bP = document.getElementById('vTabPresent');
  const showPres = (view === 'present');
  if (stage) stage.classList.toggle('showing-present', showPres);
  if (panel) panel.classList.toggle('open', showPres);
  if (bV) bV.classList.toggle('active', !showPres);
  if (bP) bP.classList.toggle('active', showPres);
  if (showPres) _paintVoiceVisualGalleryCard(false);
}
function _extractYouTubeId(url) {
  const u = String(url || '').trim();
  const m = u.match(/(?:youtube\.com\/(?:watch\?v=|embed\/|shorts\/)|youtu\.be\/)([A-Za-z0-9_-]{6,15})/);
  return m ? m[1] : '';
}
function _isImageUrl(url) {
  const u = String(url || '').trim().toLowerCase().split('?')[0].split('#')[0];
  return /\.(png|jpe?g|gif|webp|svg|bmp|avif)$/.test(u) || String(url || '').startsWith('data:image/');
}
function _isVideoUrl(url) {
  const u = String(url || '').trim().toLowerCase().split('?')[0].split('#')[0];
  return /\.(mp4|webm|ogg|mov|m4v)$/.test(u) || !!_extractYouTubeId(url);
}
function _buildFlowchartPresentHtml(content, isLight) {
  const safeCode = String(content || '').trim().replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return `<div style="display:flex;flex-direction:column;gap:8px;height:100%">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
      <span style="font-size:12px;opacity:.75">Flowchart Animation (แตะ/ลากเพื่อดูรายละเอียด)</span>
      <div style="display:flex;gap:6px">
        <button type="button" onclick="window._fScale=Math.min(2.2,(window._fScale||1)+0.15);document.getElementById('flowStage').style.transform='scale('+window._fScale+')'" style="padding:4px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--fg);font-size:12px">+</button>
        <button type="button" onclick="window._fScale=Math.max(0.5,(window._fScale||1)-0.15);document.getElementById('flowStage').style.transform='scale('+window._fScale+')'" style="padding:4px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--fg);font-size:12px">-</button>
        <button type="button" onclick="window._fScale=1;document.getElementById('flowStage').style.transform='scale(1)'" style="padding:4px 10px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--fg);font-size:12px">รีเซ็ต</button>
      </div>
    </div>
    <div style="flex:1;overflow:auto;display:flex;align-items:center;justify-content:center;padding:8px;border-radius:12px;border:1px solid var(--border);background:var(--surface)">
      <div id="flowStage" style="transform-origin:center top;transition:transform .2s ease;width:100%;display:flex;justify-content:center">
        <pre class="mermaid">${safeCode}</pre>
      </div>
    </div>
  </div>`;
}
function _buildMindmapPresentHtml(content, isLight) {
  const raw = String(content || '').trim();
  if (/^mindmap\b/i.test(raw)) {
    const safe = raw.replace(/</g, '&lt;').replace(/>/g, '&gt;');
    return `<div style="padding:8px;border-radius:12px;border:1px solid var(--border);background:var(--surface);overflow:auto"><pre class="mermaid">${safe}</pre></div>`;
  }
  let tree = null;
  try { tree = JSON.parse(raw); } catch (_) {}
  if (!tree || typeof tree !== 'object') {
    const lines = raw.split(/\r?\n/).filter(l => l.trim());
    const rootTitle = (lines[0] || 'Mindmap').replace(/^[-*#\s]+/, '').trim();
    const children = lines.slice(1).map(l => ({ label: l.replace(/^[-*#\s]+/, '').trim() })).filter(x => x.label);
    tree = { label: rootTitle, children };
  }
  const treeJson = JSON.stringify(tree).replace(/</g, '\\u003c');
  return `<div id="mmWrap" style="width:100%;min-height:280px;display:flex;flex-direction:column;gap:8px">
    <div style="font-size:12px;opacity:.75">Interactive Mindmap (แตะที่หัวข้อเพื่อถาม Prisma เพิ่ม)</div>
    <div id="mmCanvas" style="flex:1;border-radius:12px;border:1px solid var(--border);background:var(--surface);padding:14px;overflow:auto"></div>
  </div>
  <script>
  (function(){
    var data = ${treeJson};
    var root = document.getElementById('mmCanvas');
    if (!root) return;
    var colors = ['#6366f1','#0ea5e9','#10b981','#f59e0b','#ec4899','#8b5cf6'];
    function renderNode(node, depth, idx) {
      var lbl = node.label || node.title || node.name || String(node);
      var col = colors[(depth + idx) % colors.length];
      var wrap = document.createElement('div');
      wrap.style.cssText = 'margin:' + (depth === 0 ? '0' : '6px 0 6px 18px') + ';animation:prismaPop .35s ease both;animation-delay:' + ((depth * 80 + idx * 45) % 600) + 'ms;';
      var pill = document.createElement('button');
      pill.type = 'button';
      pill.textContent = lbl;
      pill.style.cssText = 'padding:' + (depth === 0 ? '9px 16px;font-size:14px;font-weight:700;' : '6px 12px;font-size:12.5px;font-weight:600;') +
        'border-radius:99px;border:1.5px solid ' + col + ';background:' + (depth === 0 ? col : 'transparent') +
        ';color:' + (depth === 0 ? '#fff' : 'var(--fg)') + ';cursor:pointer;transition:transform .15s ease,box-shadow .15s ease;';
      pill.onclick = function() { if (window.prismaAsk) window.prismaAsk('อธิบายเพิ่มเติมเรื่อง: ' + lbl); };
      wrap.appendChild(pill);
      var kids = Array.isArray(node.children) ? node.children : (Array.isArray(node.items) ? node.items : []);
      if (kids.length) {
        var box = document.createElement('div');
        box.style.cssText = 'border-left:2px dashed ' + col + '55;margin-left:14px;padding-left:8px;margin-top:4px;';
        kids.forEach(function(k, i) { box.appendChild(renderNode(typeof k === 'string' ? { label: k } : k, depth + 1, i)); });
        wrap.appendChild(box);
      }
      return wrap;
    }
    root.appendChild(renderNode(data, 0, 0));
  })();
  <\/script>`;
}
function _stripCodeFence(raw) {
  const s = String(raw || '').trim();
  const m = s.match(/^```[a-zA-Z0-9_-]*\s*\n([\s\S]*?)\n```$/);
  return m ? m[1].trim() : s;
}
function _buildChartPresentHtml(content, isLight) {
  let cfg = {};
  try { cfg = JSON.parse(_stripCodeFence(content || '{}')); } catch (_) {}
  if (!cfg || typeof cfg !== 'object') cfg = {};
  if (!cfg.data && (cfg.labels || cfg.values || cfg.datasets)) {
    cfg = {
      type: cfg.type || 'bar',
      data: {
        labels: cfg.labels || [],
        datasets: cfg.datasets || [{ label: cfg.label || 'ข้อมูล', data: cfg.values || [] }]
      },
      options: cfg.options || {}
    };
  }
  if (!cfg.data) cfg.data = { labels: [], datasets: [] };
  const initType = String(cfg.type || 'bar');
  const safeCfg = JSON.stringify(cfg).replace(/</g, '\\u003c');
  const selStyle = 'height:26px;padding:0 8px;border-radius:8px;border:1px solid var(--border);background:var(--bg);color:var(--fg);font-size:11.5px;outline:none;cursor:pointer';
  const chkStyle = 'display:inline-flex;align-items:center;gap:4px;font-size:11.5px;cursor:pointer;padding:2px 6px;border-radius:6px;border:1px solid var(--border);background:var(--bg);user-select:none';
  return `<div style="display:flex;flex-direction:column;gap:8px;width:100%;height:100%;min-height:310px">
    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:6px 8px;border-radius:10px;border:1px solid var(--border);background:var(--surface)">
      <select id="pChartType" style="${selStyle}" title="ชนิดแผนภูมิ">
        <option value="bar">แท่ง (Bar)</option>
        <option value="horizontalBar">แท่งนอน (Horizontal)</option>
        <option value="line">เส้น (Line)</option>
        <option value="area">พื้นที่ (Area)</option>
        <option value="doughnut">โดนัท (Doughnut)</option>
        <option value="pie">วงกลม (Pie)</option>
        <option value="radar">เรดาร์ (Radar)</option>
        <option value="polarArea">โพลาร์ (Polar)</option>
        <option value="scatter">กระจาย (Scatter)</option>
      </select>
      <select id="pChartPalette" style="${selStyle}" title="ชุดสี">
        <option value="auto">สีเดิม / อัตโนมัติ</option>
        <option value="indigo">Indigo &amp; Blue</option>
        <option value="ocean">Ocean Teal</option>
        <option value="sunset">Warm Sunset</option>
        <option value="emerald">Emerald Fresh</option>
        <option value="pastel">Soft Pastel</option>
        <option value="slate">Clean Slate</option>
      </select>
      <label style="${chkStyle}"><input id="pChartLegend" type="checkbox" checked /> คำอธิบาย</label>
      <label style="${chkStyle}"><input id="pChartGrid" type="checkbox" checked /> เส้นตาราง</label>
      <label style="${chkStyle}"><input id="pChartSmooth" type="checkbox" checked /> เส้นโค้ง</label>
      <label style="${chkStyle}"><input id="pChartStack" type="checkbox" /> ซ้อนแท่ง</label>
    </div>
    <div style="position:relative;flex:1;width:100%;min-height:260px;padding:12px;border-radius:12px;border:1px solid var(--border);background:var(--surface)">
      <canvas id="prismaVoiceChart"></canvas>
    </div>
  </div>
  <script>
  (function(){
    var baseCfg = ${safeCfg};
    var isLight = ${isLight ? 'true' : 'false'};
    var PALETTES = {
      indigo: ['#4f46e5','#0ea5e9','#10b981','#f59e0b','#ec4899','#8b5cf6','#06b6d4'],
      ocean:  ['#0284c7','#06b6d4','#14b8a6','#3b82f6','#6366f1','#0d9488','#38bdf8'],
      sunset: ['#f97316','#ef4444','#f59e0b','#ec4899','#8b5cf6','#eab308','#fb7185'],
      emerald:['#10b981','#059669','#14b8a6','#84cc16','#06b6d4','#22c55e','#34d399'],
      pastel: ['#818cf8','#67e8f9','#6ee7b7','#fcd34d','#f9a8d4','#c4b5fd','#93c5fd'],
      slate:  ['#475569','#64748b','#334155','#94a3b8','#4f46e5','#0ea5e9','#cbd5e1']
    };
    var typeSel = document.getElementById('pChartType');
    var palSel = document.getElementById('pChartPalette');
    var legChk = document.getElementById('pChartLegend');
    var gridChk = document.getElementById('pChartGrid');
    var smoothChk = document.getElementById('pChartSmooth');
    var stackChk = document.getElementById('pChartStack');
    var initT = String(baseCfg.type || '${initType}');
    if (initT === 'bar' && baseCfg.options && baseCfg.options.indexAxis === 'y') initT = 'horizontalBar';
    if (typeSel) {
      var hasOpt = Array.from(typeSel.options).some(function(o){ return o.value === initT; });
      typeSel.value = hasOpt ? initT : 'bar';
    }
    var chartInst = null;

    function buildEffectiveConfig() {
      var uiType = typeSel ? typeSel.value : 'bar';
      var palKey = palSel ? palSel.value : 'auto';
      var showLegend = legChk ? legChk.checked : true;
      var showGrid = gridChk ? gridChk.checked : true;
      var smooth = smoothChk ? smoothChk.checked : true;
      var stacked = stackChk ? stackChk.checked : false;

      var realType = uiType === 'horizontalBar' ? 'bar' : (uiType === 'area' ? 'line' : uiType);
      var isRadial = ['pie','doughnut','polarArea'].indexOf(realType) >= 0;
      var isRadar = realType === 'radar';
      var pal = PALETTES[palKey] || PALETTES.indigo;
      var fgColor = isLight ? '#334155' : '#cbd5e1';
      var gridColor = isLight ? 'rgba(15,23,42,0.08)' : 'rgba(148,163,184,0.14)';

      var cloned = JSON.parse(JSON.stringify(baseCfg));
      cloned.type = realType;
      var datasets = (cloned.data && Array.isArray(cloned.data.datasets)) ? cloned.data.datasets : [];
      datasets.forEach(function(ds, idx) {
        var col = pal[idx % pal.length];
        if (palKey !== 'auto' || !ds.backgroundColor) {
          if (isRadial) {
            var n = Math.max((ds.data || []).length, 1);
            ds.backgroundColor = Array.from({length: n}, function(_, k){ return pal[k % pal.length] + 'cc'; });
            ds.borderColor = isLight ? '#ffffff' : '#0f172a';
            ds.borderWidth = 2;
          } else if (uiType === 'area') {
            ds.backgroundColor = col + '33';
            ds.borderColor = col;
            ds.fill = true;
          } else if (realType === 'line' || isRadar) {
            ds.backgroundColor = col + '26';
            ds.borderColor = col;
            ds.fill = isRadar;
          } else {
            ds.backgroundColor = datasets.length === 1 && (ds.data || []).length <= 8
              ? (ds.data || []).map(function(_, k){ return pal[k % pal.length] + 'cc'; })
              : col + 'cc';
            ds.borderColor = col;
          }
        }
        if (realType === 'bar') {
          ds.borderRadius = 6;
          ds.maxBarThickness = 48;
        }
        if (realType === 'line') {
          ds.tension = smooth ? 0.36 : 0;
          ds.pointRadius = 3.5;
          ds.pointHoverRadius = 6;
          ds.borderWidth = 2.5;
          if (uiType === 'area') ds.fill = true;
          else if (ds.fill == null) ds.fill = false;
        }
      });

      var opts = Object.assign({}, cloned.options || {});
      opts.responsive = true;
      opts.maintainAspectRatio = false;
      opts.animation = { duration: 680, easing: 'easeOutQuart' };
      if (uiType === 'horizontalBar') opts.indexAxis = 'y';
      else delete opts.indexAxis;

      opts.plugins = Object.assign({}, opts.plugins || {});
      // Upgrade Chart.js v2 options.title -> v4 plugins.title automatically
      if (opts.title && opts.title.text && !opts.plugins.title) {
        opts.plugins.title = { display: opts.title.display !== false, text: opts.title.text, color: fgColor, font: { size: 13.5, weight: '600' }, padding: { bottom: 10 } };
      }
      opts.plugins.legend = Object.assign({ display: showLegend, position: isRadial ? 'right' : 'top', labels: { color: fgColor, boxWidth: 12, padding: 12, font: { size: 11.5 } } }, opts.plugins.legend || {}, { display: showLegend });

      if (!isRadial && !isRadar) {
        opts.scales = {
          x: { stacked: stacked, grid: { display: showGrid, color: gridColor }, ticks: { color: fgColor, font: { size: 11.5 } } },
          y: { stacked: stacked, beginAtZero: true, grid: { display: showGrid, color: gridColor }, ticks: { color: fgColor, font: { size: 11.5 } } }
        };
      } else if (isRadar) {
        opts.scales = {
          r: { grid: { color: gridColor }, angleLines: { color: gridColor }, pointLabels: { color: fgColor, font: { size: 11.5 } }, ticks: { color: fgColor, backdropColor: 'transparent' } }
        };
      } else {
        delete opts.scales;
      }
      cloned.options = opts;
      return cloned;
    }

    function renderChartNow() {
      var canvas = document.getElementById('prismaVoiceChart');
      if (!canvas || !window.Chart) return;
      if (chartInst) { try { chartInst.destroy(); } catch (_) {} chartInst = null; }
      chartInst = new window.Chart(canvas.getContext('2d'), buildEffectiveConfig());
    }

    [typeSel, palSel, legChk, gridChk, smoothChk, stackChk].forEach(function(el) {
      if (el) el.addEventListener('change', renderChartNow);
    });

    var tries = 0;
    function waitChart() {
      if (window.Chart) { renderChartNow(); return; }
      if (++tries < 50) { setTimeout(waitChart, 80); return; }
      // Offline fallback if Chart.js CDN is unreachable
      var canvas = document.getElementById('prismaVoiceChart');
      if (!canvas) return;
      var ctx = canvas.getContext('2d');
      var w = canvas.width = Math.max(240, canvas.parentElement.clientWidth - 24);
      var h = canvas.height = 250;
      var labels = (baseCfg.data && baseCfg.data.labels) || [];
      var vals = (baseCfg.data && baseCfg.data.datasets && baseCfg.data.datasets[0] && baseCfg.data.datasets[0].data) || [];
      var maxV = Math.max.apply(null, vals.concat([1]));
      var bw = Math.max(20, (w - 40) / Math.max(1, vals.length) - 10);
      vals.forEach(function(v, i) {
        var bh = (h - 60) * (Number(v) || 0) / maxV;
        var x = 20 + i * (bw + 10), y = h - 30 - bh;
        ctx.fillStyle = '#4f46e5'; ctx.fillRect(x, y, bw, bh);
        ctx.fillStyle = isLight ? '#0f172a' : '#eef1f7';
        ctx.font = '11px Inter, sans-serif';
        ctx.fillText(String(labels[i] || ''), x, h - 12);
        ctx.fillText(String(v), x, Math.max(14, y - 6));
      });
    }
    waitChart();
  })();
  <\/script>`;
}
