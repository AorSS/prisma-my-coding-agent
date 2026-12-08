/* Prisma View: Left Stage Board & Live Activity Feed */
// === 3-MODE LEFT STAGE BOARD (3D Map | บอร์ดพรีเซนต์ | ความเคลื่อนไหว) ===
const prismaStageState = {
  mode: 'map',
  localArtifacts: [], // for solo sessions; group rooms persist to /api/rooms/<id>/artifacts
};

function setLeftStageMode(mode) {
  prismaStageState.mode = mode || 'map';
  try { localStorage.setItem('prisma_stage_mode', prismaStageState.mode); } catch (_) {}
  const stSel = document.getElementById('stageModeSelect');
  if (stSel && stSel.value !== prismaStageState.mode) {
    stSel.value = prismaStageState.mode;
    if (window.PrismaSelect && typeof window.PrismaSelect.sync === 'function') window.PrismaSelect.sync(stSel);
  }
  ['Map', 'Present', 'Model3d', 'Activity'].forEach(k => {
    const b = document.getElementById('stageTab' + k);
    if (b) b.classList.toggle('active', k.toLowerCase() === prismaStageState.mode);
  });
  const pPane = document.getElementById('prismaPresentPane');
  const aPane = document.getElementById('prismaActivityPane');
  if (pPane) pPane.classList.toggle('active', prismaStageState.mode === 'present');
  if (aPane) aPane.classList.toggle('active', prismaStageState.mode === 'activity');
  if (!prisma3D.open) togglePrisma3DMap(true);
  if (prismaStageState.mode === 'present') renderLeftPresentBoard();
  if (prismaStageState.mode === 'activity') renderLeftActivityFeed();
}

function getActiveStageArtifacts() {
  if (prismaGroupState.activeRoom && Array.isArray(prismaGroupState.activeRoom.artifacts)) {
    return prismaGroupState.activeRoom.artifacts;
  }
  const sessArts = (lastStateCache && Array.isArray(lastStateCache.session_artifacts)) ? lastStateCache.session_artifacts : [];
  if (sessArts.length) return sessArts;
  return prismaStageState.localArtifacts;
}

function renderLeftPresentBoard() { /* unified v170 implementation below */ }

async function pinLatestReplyToStage() {
  let latest = null;
  if (prismaGroupState.activeRoom && prismaGroupState.activeRoom.messages && prismaGroupState.activeRoom.messages.length) {
    const rev = [...prismaGroupState.activeRoom.messages].reverse();
    latest = rev.find(m => m.role === 'assistant') || rev[0];
  } else if (lastStateCache && Array.isArray(lastStateCache.history) && lastStateCache.history.length) {
    const rev = [...lastStateCache.history].reverse();
    latest = rev.find(m => m.role === 'assistant') || rev[0];
  }
  if (!latest) { toast('No chat message to send to Stage', 'err'); return; }
  const text = typeof latest.content === 'string' ? latest.content : JSON.stringify(latest.content || '', null, 2);
  const title = (text.split('\n')[0] || 'สรุปจากแชท').replace(/^#+\s*/, '').slice(0, 60);
  const sender = latest.sender || (lastStateCache && lastStateCache.active_profile) || 'prisma';
  if (prismaGroupState.activeRoom) {
    const r = await api('/api/rooms/' + encodeURIComponent(prismaGroupState.activeRoom.id) + '/artifacts', {
      method: 'POST', body: JSON.stringify({ title, content: text, sender, kind: 'markdown' })
    });
    prismaGroupState.activeRoom = r.room;
  } else {
    const lid = 'loc_' + Date.now();
    prismaStageState.localArtifacts.unshift({ id: lid, title, content: text, sender });
    try {
      await api('/api/stage', {
        method: 'POST',
        body: JSON.stringify({ action: 'present_add', item_id: lid, title, content: text, kind: 'markdown', user_pin: true }),
      });
      if (typeof refreshState === 'function') refreshState();
    } catch (_) {}
  }
  setLeftStageMode('present');
  toast('Sent to Stage Board', 'ok');
}

async function addCustomStageNote() {
  const title = await prismaDialogPrompt('ตั้งชื่อหัวข้อที่จะพรีเซนต์บนบอร์ด', 'โน้ตพรีเซนต์');
  if (!title) return;
  const content = await prismaDialogPrompt('ใส่รายละเอียดหรือโค้ดที่ต้องการปักหมุด', '');
  if (content === null) return;
  if (prismaGroupState.activeRoom) {
    const r = await api('/api/rooms/' + encodeURIComponent(prismaGroupState.activeRoom.id) + '/artifacts', {
      method: 'POST', body: JSON.stringify({ title, content, sender: 'user', kind: 'markdown' })
    });
    prismaGroupState.activeRoom = r.room;
  } else {
    const lid = 'loc_' + Date.now();
    prismaStageState.localArtifacts.unshift({ id: lid, title, content, sender: 'user' });
    try {
      await api('/api/stage', {
        method: 'POST',
        body: JSON.stringify({ action: 'present_add', item_id: lid, title, content, kind: 'markdown', user_pin: true }),
      });
      if (typeof refreshState === 'function') refreshState();
    } catch (_) {}
  }
  renderLeftPresentBoard();
}

function removeStageArtifact(id) {
  if (prismaGroupState.activeRoom) {
    prismaGroupState.activeRoom.artifacts = (prismaGroupState.activeRoom.artifacts || []).filter(a => a.id !== id);
  } else {
    prismaStageState.localArtifacts = prismaStageState.localArtifacts.filter(a => a.id !== id);
    if (lastStateCache && lastStateCache.stage && Array.isArray(lastStateCache.stage.items)) {
      lastStateCache.stage.items = lastStateCache.stage.items.filter(a => a.id !== id);
    }
    api('/api/stage', {
      method: 'POST',
      body: JSON.stringify({ action: 'present_delete', item_id: id }),
    }).catch(() => {});
  }
  renderLeftPresentBoard();
}

function renderLeftActivityFeed() {
  const box = document.getElementById('prismaActivityList');
  if (!box) return;
  const ex = (lastStateCache && lastStateCache.execution) || {};
  const traces = Array.isArray(ex.tool_traces) ? ex.tool_traces : [];
  const evs = Array.isArray(ex.recent_events) ? ex.recent_events : [];
  let nextHtml = '';
  if (!traces.length && !evs.length) {
    nextHtml = '<div style="color:var(--text-3);font-size:12.5px;text-align:center;padding:34px 12px">No activity in this turn yet — live timeline will appear here as the bot works</div>';
  } else {
    const rows = [];
    traces.slice(-16).reverse().forEach(tr => {
      const tn = tr.tool || tr.name || 'tool';
      const desc = (typeof describePrismaTool === 'function') ? describePrismaTool(tn, tr.args || {}) : tn;
      rows.push(`<div class="activity-row"><span class="prisma-step-ok">◈</span><div><strong>${escapeHtml(desc)}</strong><div style="font-size:11px;color:var(--text-3)">${escapeHtml(tn)}</div></div></div>`);
    });
    evs.slice(-10).reverse().forEach(ev => {
      rows.push(`<div class="activity-row"><span style="color:var(--cyan)">•</span><div>${escapeHtml(String(ev))}</div></div>`);
    });
    nextHtml = rows.join('');
  }
  if (box._lastActivityHtml === nextHtml) return;
  box._lastActivityHtml = nextHtml;
  box.innerHTML = nextHtml;
}

