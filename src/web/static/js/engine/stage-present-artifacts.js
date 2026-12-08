
function getPrismaStageViewport() {
  const winW = window.innerWidth || 1280;
  const winH = window.innerHeight || 720;
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const device = winW <= 640 ? 'mobile' : (winW <= 1024 ? 'tablet' : 'desktop');
  const pane = document.getElementById('prismaPresentPane');
  const list = document.getElementById('prismaPresentList');
  let w = 0;
  let h = 0;
  if (list && list.clientWidth > 120 && list.clientHeight > 120) {
    w = list.clientWidth - 24;
    h = list.clientHeight - 24;
  } else if (pane && pane.clientWidth > 120 && pane.clientHeight > 120) {
    w = pane.clientWidth - 24;
    h = pane.clientHeight - 72;
  } else {
    const mapPane = document.getElementById('prismaMapPane');
    w = (mapPane && mapPane.clientWidth > 140) ? (mapPane.clientWidth - 28) : Math.round(winW * (winW <= 900 ? 0.92 : 0.44));
    h = Math.max(320, winH - 160);
  }
  const iframeW = Math.max(240, Math.round(w - 28));
  const iframeH = Math.max(240, Math.round(h - 68));
  const aspect = iframeW > iframeH * 1.15 ? 'landscape' : (iframeH > iframeW * 1.15 ? 'portrait' : 'square');
  return {
    width: Math.round(w),
    height: Math.round(h),
    iframe_width: iframeW,
    iframe_height: iframeH,
    window_width: winW,
    window_height: winH,
    device,
    aspect,
    theme: isLight ? 'light' : 'dark',
    dpr: +(window.devicePixelRatio || 1).toFixed(2),
  };
}
window.getPrismaStageViewport = getPrismaStageViewport;

let _stageVpTimer = null;
function _scheduleStageViewportSync() {
  if (_stageVpTimer) clearTimeout(_stageVpTimer);
  _stageVpTimer = setTimeout(() => {
    const box = document.getElementById('prismaPresentList');
    if (box && box.classList.contains('single-card')) {
      box.dataset.presentSig = '';
      if (typeof renderLeftPresentBoard === 'function') renderLeftPresentBoard();
    }
    if (typeof api === 'function' && typeof prisma3D !== 'undefined' && prisma3D.open) {
      api('/api/stage', { method: 'POST', body: JSON.stringify({ action: 'set_viewport', viewport: getPrismaStageViewport() }) }).catch(() => {});
    }
  }, 220);
}
if (typeof ResizeObserver !== 'undefined') {
  setTimeout(() => {
    const pane = document.getElementById('prismaPresentPane');
    if (pane && !pane.dataset.vpObserved) {
      pane.dataset.vpObserved = '1';
      new ResizeObserver(_scheduleStageViewportSync).observe(pane);
    }
  }, 400);
}
window.addEventListener('resize', _scheduleStageViewportSync);

/* Modular part 2 extracted from engine/stage-3d-engine.js */
function syncStage3DStudioFrame(forceReload = false) {
  const ifr = document.getElementById('prismaModel3DStudioFrame');
  if (!ifr || prismaStageState.mode !== 'model3d') return;
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  let objs = (Array.isArray(prismaModel3D.objects) && prismaModel3D.objects.length)
    ? prismaModel3D.objects
    : (typeof getSketchUpPresetObjects === 'function' ? getSketchUpPresetObjects(prismaModel3D.preset || 'prism') : []);
  const sceneObj = {
    title: (document.getElementById('model3dTitle') || {}).textContent || 'Prisma 3D CAD Studio',
    duration: Number((lastStateCache && lastStateCache.stage && lastStateCache.stage.model3d && lastStateCache.stage.model3d.duration) || 4),
    objects: objs,
  };
  const _loc = (window.PrismaI18n && window.PrismaI18n.locale) || 'en';
  const sig = (isLight ? 'L:' : 'D:') + _loc + ':' + JSON.stringify(sceneObj);
  if (!forceReload && ifr.dataset.sceneSig === sig) return;
  ifr.dataset.sceneSig = sig;
  const frag = _build3DPresentHtml(JSON.stringify(sceneObj), isLight);
  ifr.srcdoc = _buildVoiceVisualHtmlDoc(frag, isLight);
}

syncStageFromServer = function(st) {
  if (st && st.model3d) {
    prismaModel3D.objects = Array.isArray(st.model3d.objects) ? st.model3d.objects : [];
    if (st.model3d.style) {
      prismaModel3D.style = st.model3d.style;
      const ss = document.getElementById('model3dStyleSel');
      if (ss) ss.value = st.model3d.style;
    }
  }
  if (_origSyncStageV65) _origSyncStageV65(st);
  syncStage3DStudioFrame(false);
};

function _detectPresentKind(rawKind, content) {
  let k = String(rawKind || 'markdown').toLowerCase().trim();
  const c = _stripCodeFence(content || '');
  if (['flowchart', 'mermaid', 'mindmap', 'chart', '3d', 'html', 'image', 'video', 'url', 'link'].includes(k)) {
    return k;
  }
  if (/^\s*<(?:!doctype|html|svg)\b/i.test(c)) return 'html';
  if (/^\s*(?:graph\s+(?:LR|TD|TB|RL|BT)|flowchart\s+(?:LR|TD|TB|RL|BT)|sequenceDiagram|stateDiagram|gantt)\b/m.test(c) && !c.includes('```')) return 'flowchart';
  if (/^\s*mindmap\b/i.test(c) && !c.includes('```')) return 'mindmap';
  if (c.startsWith('{') && c.endsWith('}')) {
    try {
      const obj = JSON.parse(c);
      if (obj && Array.isArray(obj.objects)) return '3d';
      if (obj && (obj.datasets || (obj.data && obj.data.datasets))) return 'chart';
    } catch (_) {}
  }
  if ((k === 'url' || k === 'link') && _isImageUrl(c)) return 'image';
  if ((k === 'url' || k === 'link') && _isVideoUrl(c)) return 'video';
  return k;
}

window._presentArtifactsCache = [];
function copyPresentArtifact(idx) {
  const item = (window._presentArtifactsCache || [])[idx];
  if (!item) return;
  copyText(String(item.content || ''), 'คัดลอกงานพรีเซนต์แล้ว');
}
function openPresentArtifactFullscreen(idx) {
  const item = (window._presentArtifactsCache || [])[idx];
  if (!item) return;
  const mode = _detectPresentKind(item.kind, item.content);
  const content = String(item.content || '').trim();
  if ((mode === 'url' || mode === 'link' || mode === 'image' || mode === 'video') && content) {
    window.open(content, '_blank');
    return;
  }
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  let bodyContent = content;
  if (mode === 'markdown' || mode === 'code' || mode === 'table') {
    bodyContent = `<div style="max-width:820px;margin:0 auto">${typeof renderMarkdown === 'function' ? renderMarkdown(content) : escapeHtml(content)}</div>`;
  } else if (mode === 'flowchart' || mode === 'mermaid') bodyContent = _buildFlowchartPresentHtml(content, isLight);
  else if (mode === 'mindmap') bodyContent = _buildMindmapPresentHtml(content, isLight);
  else if (mode === 'chart') bodyContent = _buildChartPresentHtml(content, isLight);
  else if (mode === '3d') bodyContent = _build3DPresentHtml(content, isLight);
  const rawHtml = _buildVoiceVisualHtmlDoc(bodyContent, isLight);
  const blob = new Blob([rawHtml], { type: 'text/html;charset=utf-8' });
  const u = URL.createObjectURL(blob);
  window.open(u, '_blank');
  setTimeout(() => URL.revokeObjectURL(u), 30000);
}

// === FIX PRESENT BOARD: Rich Universal Renderer (Flowchart, 3D, Chart, Mindmap, HTML, Media, Markdown) ===
renderLeftPresentBoard = function() {
  const box = document.getElementById('prismaPresentList');
  if (!box) return;
  // v305: Present Board holds ONLY user-pinned items & bot rich media (never auto-harvest chat replies/code boxes)
  let items = getActiveStageArtifacts();
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  const sig = JSON.stringify({
    t: isLight ? 'L' : 'D',
    list: items.map(x => [x.id || '', x.kind || '', x.title || '', (x.content || '').length])
  });
  if (box.dataset.presentSig === sig) return;
  box.dataset.presentSig = sig;
  window._presentArtifactsCache = items;

  if (!items.length) {
    box.classList.remove('single-card');
    box.innerHTML = `<div style="color:var(--text-3);font-size:12.5px;text-align:center;padding:34px 14px">ยังไม่มีงานพรีเซนต์ในห้องนี้<br/>กดปุ่ม <b>"ส่งข้อความล่าสุดขึ้นบอร์ด"</b> ด้านบน หรือคุยกับบอทเพื่อแสดงงานพรีเซนต์ที่นี่ครับ</div>`;
    return;
  }

  const isSingleCard = items.length === 1;
  box.classList.toggle('single-card', isSingleCard);
  const vpNow = getPrismaStageViewport();
  const availFrameH = Math.max(320, vpNow.iframe_height || 420);

  box.innerHTML = '';
  let hasMarkdown = false;
  items.forEach((a, idx) => {
    const mode = _detectPresentKind(a.kind, a.content);
    const content = String(a.content || '').trim();
    const card = document.createElement('div');
    card.className = 'present-card' + (isSingleCard ? ' present-card-fill' : '');

    const header = document.createElement('div');
    header.className = 'row';
    header.style.cssText = 'justify-content:space-between;gap:8px;margin-bottom:8px;flex-wrap:wrap';
    header.innerHTML = `
      <strong style="font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:60%">${escapeHtml(a.title || 'งานพรีเซนต์')}</strong>
      <div class="row" style="gap:4px">
        <span class="badge enabled" style="font-size:10.5px">@${escapeHtml(a.sender || a.profile || 'prisma')}</span>
        <button type="button" class="btn btn-ghost btn-xs" onclick="openPresentArtifactFullscreen(${idx})" title="เปิดเต็มจอ"><i class="ri-fullscreen-line"></i></button>
        <button type="button" class="btn btn-ghost btn-xs" onclick="copyPresentArtifact(${idx})">คัดลอก</button>
        <button type="button" class="btn btn-ghost btn-xs" onclick="removeStageArtifact('${escapeHtml(a.id || String(idx))}')">ลบ</button>
      </div>`;
    card.appendChild(header);

    const bodyWrap = document.createElement('div');
    bodyWrap.className = 'present-card-rendered';

    if (mode === 'image') {
      const imgMaxH = isSingleCard ? `${availFrameH}px` : '380px';
      bodyWrap.innerHTML = `<div style="text-align:center;padding:6px;flex:1;display:flex;align-items:center;justify-content:center"><img src="${escapeHtml(content)}" alt="${escapeHtml(a.title || '')}" style="max-width:100%;max-height:${imgMaxH};object-fit:contain;border-radius:10px;cursor:zoom-in" onclick="if(typeof openMediaLightbox==='function'){openMediaLightbox(this.src,this.alt||'Present Image');}else{window.open(this.src,'_blank');}" /></div>`;
    } else if (mode === 'video') {
      const ytId = _extractYouTubeId(content);
      if (ytId) {
        bodyWrap.innerHTML = `<iframe style="width:100%;height:260px;border:none;border-radius:10px" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen src="https://www.youtube.com/embed/${escapeHtml(ytId)}?rel=0"></iframe>`;
      } else {
        bodyWrap.innerHTML = `<video controls playsinline src="${escapeHtml(content)}" style="width:100%;max-height:320px;border-radius:10px"></video>`;
      }
    } else if (mode === 'url' || mode === 'link') {
      bodyWrap.innerHTML = `<div style="display:flex;flex-direction:column;gap:6px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-2)">${escapeHtml(content)}</span>
          <a href="${escapeHtml(content)}" target="_blank" rel="noopener noreferrer" class="btn btn-primary btn-xs" style="text-decoration:none;flex-shrink:0">เปิดลิงก์ ↗</a>
        </div>
        <iframe style="width:100%;height:320px;border:1px solid var(--border);border-radius:10px" sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-presentation" src="${escapeHtml(content)}"></iframe>
      </div>`;
    } else if (['flowchart', 'mermaid', 'mindmap', 'chart', '3d', 'html'].includes(mode)) {
      let htmlFragment = content;
      if (mode === 'flowchart' || mode === 'mermaid') htmlFragment = _buildFlowchartPresentHtml(content, isLight);
      else if (mode === 'mindmap') htmlFragment = _buildMindmapPresentHtml(content, isLight);
      else if (mode === 'chart') htmlFragment = _buildChartPresentHtml(content, isLight);
      else if (mode === '3d') htmlFragment = _build3DPresentHtml(content, isLight);
      const ifr = document.createElement('iframe');
      const targetH = isSingleCard ? '100%' : ((mode === '3d' ? Math.max(460, availFrameH) : Math.max(370, Math.min(availFrameH, 560))) + 'px');
      ifr.style.cssText = 'width:100%;height:' + targetH + ';border:none;border-radius:10px;background:transparent;display:block' + (isSingleCard ? ';flex:1 1 0;min-height:260px' : '');
      ifr.setAttribute('sandbox', 'allow-scripts allow-popups allow-popups-to-escape-sandbox allow-forms allow-modals');
      ifr.srcdoc = _buildVoiceVisualHtmlDoc(htmlFragment, isLight);
      bodyWrap.appendChild(ifr);
    } else {
      hasMarkdown = true;
      const fixedMd = content.replace(/!\[([^\]]*)\]\s+\(([^)]+)\)/g, '![$1]($2)');
      bodyWrap.innerHTML = (typeof renderMarkdown === 'function') ? renderMarkdown(fixedMd) : escapeHtml(fixedMd);
      bodyWrap.querySelectorAll('img').forEach(img => {
        img.style.cursor = 'zoom-in';
        img.onclick = (ev) => {
          ev.stopPropagation();
          if (typeof openMediaLightbox === 'function') openMediaLightbox(img.src, img.alt || a.title || 'Present Image');
          else window.open(img.src, '_blank');
        };
      });
    }

    card.appendChild(bodyWrap);
    box.appendChild(card);
  });

  if (hasMarkdown && typeof hydrateMermaidDiagrams === 'function') {
    setTimeout(() => { try { hydrateMermaidDiagrams(); } catch (_) {} }, 30);
  }
};

// === FIX LIVE ACTIVITY FEED: Read REAL execution.timeline + lastStateCache.events + message _tool_traces! ===
renderLeftActivityFeed = function() {
  const box = document.getElementById('prismaActivityList');
  if (!box) return;
  const rows = [];
  const ex = (lastStateCache && lastStateCache.execution) || {};
  const tl = Array.isArray(ex.timeline) ? ex.timeline : [];
  tl.slice(-16).reverse().forEach(it => {
    const lbl = it.tool_name && typeof describePrismaTool === 'function' ? describePrismaTool(it.tool_name, it.detail) : (it.label || it.phase || 'step');
    rows.push(`<div class="activity-row"><span class="prisma-step-ok">●</span><div><strong>${escapeHtml(lbl)}</strong><div style="font-size:11px;color:var(--text-3)">${escapeHtml(it.detail || '')}</div></div></div>`);
  });
  // Pull tool_traces from recent messages in current session!
  const msgs = (lastStateCache && Array.isArray(lastStateCache.messages)) ? lastStateCache.messages : [];
  msgs.slice(-8).reverse().forEach(m => {
    if (m && Array.isArray(m._tool_traces)) {
      m._tool_traces.slice().reverse().forEach(tr => {
        const tn = tr.name || tr.tool || 'tool';
        const desc = typeof describePrismaTool === 'function' ? describePrismaTool(tn, '') : tn;
        const statusCls = tr.status === 'error' ? 'prisma-step-err' : 'prisma-step-ok';
        rows.push(`<div class="activity-row"><span class="${statusCls}"><i class="${tr.status === 'error' ? 'ri-error-warning-line' : 'ri-check-line'}"></i></span><div><strong>${escapeHtml(desc)}</strong><div style="font-size:11px;color:var(--text-3)"><code>${escapeHtml(tn)}</code> · ${escapeHtml(String(tr.summary || '').slice(0, 90))}</div></div></div>`);
      });
    }
  });
  // Also include recent system events
  const evs = (lastStateCache && Array.isArray(lastStateCache.events)) ? lastStateCache.events : [];
  evs.slice(-10).reverse().forEach(ev => {
    const msg = typeof ev === 'string' ? ev : `[${ev.type || 'event'}] ${ev.message || ''}`;
    rows.push(`<div class="activity-row"><span style="color:var(--cyan)">•</span><div style="font-size:12px;color:var(--text-2)">${escapeHtml(msg)}</div></div>`);
  });

  const nextHtml = !rows.length
    ? '<div style="color:var(--text-3);font-size:12.5px;text-align:center;padding:34px 12px">No activity in this turn yet — live timeline will appear here as the bot works</div>'
    : rows.slice(0, 35).join('');
  if (box._lastActivityHtml === nextHtml) return;
  box._lastActivityHtml = nextHtml;
  box.innerHTML = nextHtml;
};


// === PRISMA v66: LOCK STAGE PROFILE FILTER TO SESSION/ROOM + AUTO-REFRESH ALL 4 STAGE TABS ===
function syncStageProfileFilterScoped() {
  const spf = document.getElementById('stageProfileFilter');
  if (!spf || document.activeElement === spf) return;
  const activeProf = (lastStateCache && lastStateCache.active_profile) || 'prisma';
  const rm = (typeof prismaGroupState !== 'undefined') ? prismaGroupState.activeRoom : null;
  if (rm && Array.isArray(rm.members) && rm.members.length) {
    // Group Room: unlock & show ONLY invited members of THIS room!
    spf.disabled = false;
    spf.title = 'กรองงานฝั่งซ้ายตามสมาชิกในห้องกลุ่มนี้';
    const curVal = spf.value || '';
    spf.innerHTML = '<option value="">ทุกโปรไฟล์ในห้อง</option>' + rm.members.map(m =>
      `<option value="${escapeHtml(m)}">@${escapeHtml(m)}</option>`
    ).join('');
    spf.value = rm.members.includes(curVal) ? curVal : '';
    prismaStageFilterProfile = spf.value;
  } else {
    // Solo Session: lock strictly to THIS session's active profile!
    spf.disabled = true;
    spf.title = 'ล็อกตามโปรไฟล์ของ Session ปัจจุบัน';
    spf.innerHTML = `<option value="${escapeHtml(activeProf)}" selected>@${escapeHtml(activeProf)}</option>`;
    spf.value = activeProf;
    prismaStageFilterProfile = activeProf;
  }
}

// Wrap renderTopProfileAndSessionBar to enforce scoped stage profile filter
const _origRenderTopV66 = typeof renderTopProfileAndSessionBar === 'function' ? renderTopProfileAndSessionBar : null;
renderTopProfileAndSessionBar = function() {
  if (_origRenderTopV66) _origRenderTopV66();
  syncStageProfileFilterScoped();
};

// Upgrade Auto-Follow to refresh ALL 4 Stage Board tabs (3D Map, Present, 3D Model, Activity) automatically!
const _origCheckAutoV66 = typeof checkAutoFollow3DMap === 'function' ? checkAutoFollow3DMap : null;
checkAutoFollow3DMap = function() {
  syncStageProfileFilterScoped();
  if (_origCheckAutoV66) _origCheckAutoV66();
  if (!prismaStageAutoFollow || !lastStateCache) return;
  if (prisma3D.open) {
    if (prismaStageState.mode === 'present') renderLeftPresentBoard();
    else if (prismaStageState.mode === 'activity') renderLeftActivityFeed();
    else if (prismaStageState.mode === 'model3d') drawModel3DFrame();
  }
};



if (window.PrismaI18n && typeof window.PrismaI18n.onChange === 'function') { window.PrismaI18n.onChange(() => { try { syncStage3DStudioFrame(true); } catch (_) {} }); }

window.addEventListener('message', (ev) => {
  if (ev && ev.data && ev.data.type === 'prisma_open_lightbox' && ev.data.src) {
    if (typeof openMediaLightbox === 'function') openMediaLightbox(ev.data.src, ev.data.title || 'Present Image');
  }
});
