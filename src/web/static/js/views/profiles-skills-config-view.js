/**
 * Prisma Profiles, Cron, Skills Studio, MCP, Bots & Model Config View
 */
async function activateProfile(name) {
  try {
    await api(`/api/profiles/${encodeURIComponent(name)}/activate`, { method: 'POST', body: '{}' });
    toast(`Switched to @${name} (isolated workspace & memory)`, 'ok');
    refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
async function loadProfiles() {
  try {
    const data = await api('/api/profiles');
    profilesCache = data.profiles || [];
    document.getElementById('profileSelect').innerHTML = profilesCache.map(p => `<option value="${p.name}">@${p.name} (${p.session_count} sessions)</option>`).join('');
    loadSelectedProfile();
  } catch (e) { toast(e.message, 'err'); }
}
function loadSelectedProfile() {
  const found = profilesCache.find(p => p.name === document.getElementById('profileSelect').value);
  document.getElementById('profileEditor').value = found ? found.content : '';
  const metaEl = document.getElementById('profileIsolationMeta');
  if (metaEl && found) {
    const ch = (found.bound_channels && found.bound_channels.length) ? found.bound_channels.join(', ') : 'Web UI';
    metaEl.innerHTML = `<i class="ri-folder-3-line"></i> โฟลเดอร์แยกอิสระ: <code>workspace_memory/${escapeHtml(found.agent_dir || ('agents/' + found.name))}</code> · <i class="ri-chat-3-line"></i> ${found.session_count || 0} ห้อง · <i class="ri-robot-2-line"></i> ช่องทาง: <b>${escapeHtml(ch)}</b> · ประสานงานข้ามโปรไฟล์ได้ผ่าน <code>talk_to_agent</code>`;
  }
  loadProfileCron();
}
function _formatCronScheduleLabel(j) {
  const t = String(j.schedule_type || 'daily');
  const v = String(j.schedule_value || '');
  const wd = j.weekdays ? ` (${j.weekdays})` : '';
  if (t === 'daily') return `รายวัน ${v}${wd}`;
  if (t === 'interval') return `ทุกๆ ${v} นาที`;
  return `Cron: ${v}`;
}

function _renderCronJobCardsHtml(jobs, fallbackPid) {
  if (!jobs || !jobs.length) return '';
  return '<div style="display:flex;flex-direction:column;gap:10px">' + jobs.map(j => {
    const pid = j.profile_id || fallbackPid || 'prisma';
    const sched = _formatCronScheduleLabel(j);
    const statusPill = j.enabled
      ? '<span class="badge ok" style="white-space:nowrap">● เปิดทำงาน</span>'
      : '<span class="badge disabled" style="white-space:nowrap">● พักไว้</span>';
    const metaParts = [sched];
    if (j.notify_channel) metaParts.push('แจ้งเตือน: ' + j.notify_channel + (j.notify_chat_id ? ' (' + j.notify_chat_id + ')' : ''));
    metaParts.push((j.last_run_at ? ('ล่าสุด ' + j.last_run_at) : 'ยังไม่เคยรัน') + ` · ${j.run_count || 0} ครั้ง`);
    return `<div class="cron-job-card" style="padding:13px 15px;border-radius:13px;border:1px solid var(--border);background:var(--surface);display:flex;flex-direction:column;gap:10px">
      <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:10px;flex-wrap:wrap">
        <div style="display:flex;align-items:flex-start;gap:11px;min-width:0;flex:1">
          <span style="width:34px;height:34px;border-radius:10px;background:var(--accent-soft);color:var(--accent);display:inline-flex;align-items:center;justify-content:center;font-size:17px;flex-shrink:0"><i class="ri-timer-line"></i></span>
          <div style="min-width:0;flex:1;display:flex;flex-direction:column;gap:3px">
            <div style="display:flex;align-items:center;gap:7px;flex-wrap:wrap">
              <strong style="font-size:13.5px;color:var(--text)">${escapeHtml(j.name || 'AI Cron Task')}</strong>
              <span class="badge in_review" style="font-size:11px;white-space:nowrap">@${escapeHtml(pid)}</span>
              ${statusPill}
            </div>
            <div style="font-size:11.8px;color:var(--text-3)">${escapeHtml(metaParts.join(' · '))}</div>
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:6px;flex-shrink:0;flex-wrap:wrap">
          <button type="button" class="btn btn-secondary btn-xs" style="white-space:nowrap" onclick="runCronNow('${escapeHtml(pid)}','${escapeHtml(j.id)}')"><i class="ri-play-line"></i> รันทันที</button>
          <button type="button" class="btn btn-secondary btn-xs" style="white-space:nowrap" onclick="toggleCronJob('${escapeHtml(pid)}','${escapeHtml(j.id)}',${j.enabled ? 'false' : 'true'})">${j.enabled ? 'พักไว้' : 'เปิดใช้'}</button>
          <button type="button" class="icon-btn-xs" style="color:#ef4444" title="ลบงาน Cron" onclick="deleteCronJob('${escapeHtml(pid)}','${escapeHtml(j.id)}')"><i class="ri-delete-bin-6-line"></i></button>
        </div>
      </div>
      <div style="font-size:12.2px;color:var(--text-2);background:var(--surface-2);padding:8px 10px;border-radius:9px;line-height:1.45">${escapeHtml((j.prompt || '').slice(0, 220))}</div>
    </div>`;
  }).join('') + '</div>';
}

function openCronCreatorInProfiles() {
  if (typeof switchSettingsPane === 'function') switchSettingsPane('profiles');
  setTimeout(() => {
    const inp = document.getElementById('cronJobName');
    if (inp) {
      inp.scrollIntoView({ behavior: 'smooth', block: 'center' });
      inp.focus();
    }
  }, 120);
}

async function loadAllCronJobsList() {
  const listEl = document.getElementById('allCronJobsList');
  if (!listEl) return;
  const filterSel = document.getElementById('allCronProfileFilter');
  if (filterSel) {
    const prev = filterSel.value;
    const profs = (Array.isArray(profilesCache) && profilesCache.length)
      ? profilesCache.map(p => p.name)
      : ((typeof lastStateCache !== 'undefined' && lastStateCache && Array.isArray(lastStateCache.profiles)) ? lastStateCache.profiles.map(p => (typeof p === 'string' ? p : p.name)) : ['prisma']);
    filterSel.innerHTML = '<option value="">ทุกโปรไฟล์</option>' + profs.map(n => `<option value="${escapeHtml(n)}">@${escapeHtml(n)}</option>`).join('');
    if (prev && profs.includes(prev)) filterSel.value = prev;
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(filterSel);
  }
  const picked = filterSel ? filterSel.value : '';
  const url = picked ? ('/api/cron?profile=' + encodeURIComponent(picked)) : '/api/cron';
  try {
    const data = await api(url);
    const jobs = Array.isArray(data.jobs) ? data.jobs : [];
    listEl.innerHTML = jobs.length
      ? _renderCronJobCardsHtml(jobs, picked)
      : `<div style="font-size:12.5px;color:var(--text-3);padding:14px 6px;text-align:center">ยังไม่มีรายการ AI Cron Job${picked ? ' ในโปรไฟล์ @' + escapeHtml(picked) : ''} — กดปุ่ม "+ สร้างงาน Cron" ด้านบนเพื่อเริ่มต้นได้เลย</div>`;
  } catch (e) {
    listEl.innerHTML = `<div style="color:var(--red);font-size:12px">${escapeHtml(e.message)}</div>`;
  }
}

async function loadProfileCron() {
  const pid = (document.getElementById('profileSelect') || {}).value || 'prisma';
  const listEl = document.getElementById('profileCronList');
  const runsEl = document.getElementById('profileCronRuns');
  if (!listEl) return;
  try {
    const data = await api('/api/cron?profile=' + encodeURIComponent(pid));
    const jobs = data.jobs || [];
    const runs = data.runs || [];
    listEl.innerHTML = jobs.length
      ? _renderCronJobCardsHtml(jobs, pid)
      : `<div style="font-size:12px;color:var(--text-3);padding:8px 0">ยังไม่มี AI Cron Job ในโปรไฟล์ @${escapeHtml(pid)}</div>`;
    if (runsEl) {
      runsEl.innerHTML = runs.length
        ? `<div style="font-size:11.5px;font-weight:600;color:var(--text-2);margin-bottom:4px">ประวัติการรันล่าสุด (@${escapeHtml(pid)})</div>` +
          runs.slice(0, 5).map(r => `<div style="font-size:11.5px;padding:6px 8px;border:1px solid var(--border);border-radius:8px;margin-bottom:4px;background:var(--surface-solid)"><span class="badge ${r.status==='ok'?'ok':'error'}">${escapeHtml(r.status)}</span> <b>${escapeHtml(r.job_name)}</b> <span style="color:var(--text-3)">${escapeHtml(r.ts)} · ${r.elapsed_ms||0}ms</span><div style="color:var(--text-2);margin-top:2px">${escapeHtml((r.reply||'').slice(0,200))}</div></div>`).join('')
        : '';
    }
  } catch (e) { listEl.innerHTML = `<div style="color:var(--red);font-size:12px">${escapeHtml(e.message)}</div>`; }
}
async function createProfileCron() {
  const pid = (document.getElementById('profileSelect') || {}).value || 'prisma';
  const name = (document.getElementById('cronJobName').value || '').trim();
  const prompt = (document.getElementById('cronPrompt').value || '').trim();
  if (!prompt) { toast('Please enter an AI prompt first', 'err'); return; }
  try {
    await api('/api/cron', {
      method: 'POST',
      body: JSON.stringify({
        profile_id: pid,
        name: name || 'AI Cron Task',
        prompt,
        schedule_type: document.getElementById('cronSchedType').value,
        schedule_value: document.getElementById('cronSchedVal').value.trim(),
        weekdays: document.getElementById('cronWeekdays').value.trim(),
        notify_channel: document.getElementById('cronNotifyChan').value.trim(),
        notify_chat_id: document.getElementById('cronNotifyChat').value.trim(),
      }),
    });
    document.getElementById('cronJobName').value = '';
    document.getElementById('cronPrompt').value = '';
    toast('Created AI Cron Job', 'ok');
    loadProfileCron();
    loadAllCronJobsList();
  } catch (e) { toast(e.message, 'err'); }
}
async function runCronNow(pid, jid) {
  toast('Running AI Cron Job...', 'info');
  try {
    const r = await api(`/api/cron/${encodeURIComponent(pid)}/${encodeURIComponent(jid)}/run`, { method: 'POST', body: '{}' });
    toast(`Completed (${r.elapsed_ms||0}ms)`, r.ok ? 'ok' : 'err');
    loadProfileCron();
    loadAllCronJobsList();
  } catch (e) { toast(e.message, 'err'); }
}
async function toggleCronJob(pid, jid, enabled) {
  try {
    await api(`/api/cron/${encodeURIComponent(pid)}/${encodeURIComponent(jid)}`, { method: 'PATCH', body: JSON.stringify({ enabled }) });
    loadProfileCron();
    loadAllCronJobsList();
  } catch (e) { toast(e.message, 'err'); }
}
async function deleteCronJob(pid, jid) {
  if (!(await prismaDialogConfirm('ยืนยันลบ AI Cron Job นี้?', { danger: true, okText: 'ลบงาน' }))) return;
  try {
    await api(`/api/cron/${encodeURIComponent(pid)}/${encodeURIComponent(jid)}`, { method: 'DELETE' });
    toast('Deleted Cron Job', 'ok');
    loadProfileCron();
    loadAllCronJobsList();
  } catch (e) { toast(e.message, 'err'); }
}
async function renameSelectedProfile() {
  const oldName = document.getElementById('profileSelect').value;
  if (!oldName) return;
  const next = await prismaDialogPrompt(`เปลี่ยนชื่อโปรไฟล์ @${oldName} เป็น:`, oldName, { placeholder: 'ภาษาอังกฤษ/ตัวเลข/ขีดล่าง' });
  if (!next || !next.trim() || next.trim() === oldName) return;
  try {
    await api('/api/profiles/' + encodeURIComponent(oldName), { method: 'PATCH', body: JSON.stringify({ new_name: next.trim() }) });
    toast(`Renamed profile to @${next.trim()}`, 'ok');
    await loadProfiles();
    await refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
async function createProfile() {
  try {
    const name = document.getElementById('newProfName').value.trim();
    const desc = document.getElementById('newProfDesc').value.trim();
    if (!name) { toast('Please enter a profile name', 'err'); return; }
    const content = `# Profile: ${name}\n${desc || 'คุณคือ AI ผู้เชี่ยวชาญเฉพาะทางที่ทำงานแบบ Native ReAct Loop และมีบริบทแยกอิสระ'}\n`;
    await api('/api/profiles', { method: 'POST', body: JSON.stringify({ name, content }) });
    document.getElementById('newProfName').value = '';
    document.getElementById('newProfDesc').value = '';
    toast(`Created profile @${name}`, 'ok');
    await loadProfiles();
    await refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
async function saveProfile() {
  try {
    const name = (document.getElementById('profileSelect').value || '').trim();
    if (!name) { toast('Please select a profile before saving', 'err'); return; }
    await api('/api/profiles/' + encodeURIComponent(name), { method: 'PUT', body: JSON.stringify({ content: document.getElementById('profileEditor').value }) });
    toast('Saved profile @' + name, 'ok'); loadProfiles();
  } catch (e) { toast(e.message, 'err'); }
}
async function deleteSelectedProfile() {
  const name = document.getElementById('profileSelect').value;
  if (!name || !(await prismaDialogConfirm(`ยืนยันการลบโปรไฟล์ @${name}?`, { danger: true, okText: 'ลบโปรไฟล์' }))) return;
  try {
    const r = await api('/api/profiles/' + name, { method: 'DELETE' });
    toast(r.message || 'Deleted profile', 'ok');
    await loadProfiles();
    await loadConfig();
    await refreshState();
    if (typeof syncAllPrismaSelects === 'function') syncAllPrismaSelects();
  } catch (e) { toast(e.message, 'err'); }
}

/* --- QUEUE / TODO / SKILLS / MCP / BOTS / CONFIG --- */
async function saveQueueItem(id) { await api('/api/queue/' + id, { method: 'PATCH', body: JSON.stringify({ text: document.getElementById('qtxt-' + id).value }) }); toast('Saved queue item', 'ok'); refreshState(); }
async function moveQueueItem(id, direction) { await api(`/api/queue/${id}/move`, { method: 'POST', body: JSON.stringify({ direction }) }); refreshState(); }
async function deleteQueueItem(id) { await api('/api/queue/' + id, { method: 'DELETE' }); refreshState(); }
async function togglePause() { await api('/api/queue/pause', { method: 'POST', body: JSON.stringify({ paused: !queuePaused }) }); refreshState(); }
async function runQueue() { await api('/api/queue/run', { method: 'POST', body: JSON.stringify({ background: true }) }); toast('Started queue execution in background', 'info'); setTimeout(refreshState, 800); }

async function createManualCheckpoint() {
  const label = (await prismaDialogPrompt('ตั้งชื่อ Checkpoint', 'Manual Snapshot')) || 'Manual Snapshot';
  const r = await api('/api/checkpoints', { method: 'POST', body: JSON.stringify({ label }) });
  toast(r.message, 'ok'); refreshState();
}
async function rollbackCkpt(id) {
  if (!(await prismaDialogConfirm('ยืนยันการย้อนไฟล์ทั้งหมดกลับไปยัง Checkpoint ' + id + '?', { danger: true, okText: 'ย้อนไฟล์' }))) return;
  const r = await api('/api/checkpoints/' + id + '/rollback', { method: 'POST', body: '{}' });
  toast(r.message, 'ok'); refreshState();
}
async function refreshMap() { const r = await api('/api/map/refresh', { method: 'POST' }); toast(`Updated repo_map.md (${r.lines} lines)`, 'ok'); }
async function compactContext() { await api('/api/compact', { method: 'POST' }); toast('Compacted L1 context', 'ok'); refreshState(); }
async function cleanupRam() { const r = await api('/api/system/gc', { method: 'POST', body: JSON.stringify({ compact: true }) }); toast(`RAM: ${r.rss_before_mb} → ${r.rss_after_mb} MB`, 'ok'); refreshState(); }
async function runPlan() {
  const goal = document.getElementById('planGoal').value.trim(); if (!goal) return;
  toast('Generating plan...', 'info');
  await api('/api/plan', { method: 'POST', body: JSON.stringify({ goal }) });
  toast('Plan generated', 'ok'); refreshState();
}
async function runTodoLoop(parallel = false) {
  await api('/api/run', { method: 'POST', body: JSON.stringify({ parallel, background: true }) });
  toast(parallel ? 'Started Parallel DAG in background' : 'Started Auto-Loop in background', 'ok');
  setTimeout(refreshState, 800);
}

function getSelectedSkillProfile() {
  return ((document.getElementById('skillProfileSelect') || {}).value || (lastStateCache && lastStateCache.active_profile) || 'orchestrator');
}
let skillsStudioCache = [];
let selectedSkillName = '';
let skillFilterMode = 'all';

function toggleSkillQuickPanel(which) {
  const c = document.getElementById('skillCreateDrawer');
  const p = document.getElementById('skillCopyDrawer');
  const im = document.getElementById('skillImportDrawer');
  if (c) c.style.display = (which === 'create' && c.style.display === 'none') ? 'block' : 'none';
  if (p) {
    const showCopy = (which === 'copy' && p.style.display === 'none');
    p.style.display = showCopy ? 'block' : 'none';
    if (showCopy && typeof loadCopySkillOptions === 'function') loadCopySkillOptions();
  }
  if (im) im.style.display = (which === 'import' && im.style.display === 'none') ? 'block' : 'none';
}

function setSkillFilter(mode) {
  skillFilterMode = mode || 'all';
  ['All', 'Base', 'Priv'].forEach(k => {
    const b = document.getElementById('skFilter' + k);
    if (b) b.className = 'btn btn-xs ' + ((k.toLowerCase() === skillFilterMode || (k === 'Priv' && skillFilterMode === 'private')) ? 'btn-primary' : 'btn-secondary');
  });
  renderSkillsStudio();
}

function selectSkillInStudio(name) {
  selectedSkillName = name;
  renderSkillsStudio();
}

function renderSkillsStudio() {
  const box = document.getElementById('skillsContainer');
  if (!box) return;
  const pid = getSelectedSkillProfile();
  const q = ((document.getElementById('skillSearchInput') || {}).value || '').trim().toLowerCase();
  const filtered = (skillsStudioCache || []).filter(s => {
    const isBase = (s.owner === 'base');
    if (skillFilterMode === 'base' && !isBase) return false;
    if (skillFilterMode === 'private' && isBase) return false;
    if (q && !(s.name || '').toLowerCase().includes(q) && !(s.description || '').toLowerCase().includes(q)) return false;
    return true;
  });

  if (!filtered.length) {
    box.innerHTML = `<div style="color:var(--text-3);font-size:12.5px;padding:24px 12px;text-align:center">ไม่พบสกิลในเงื่อนไขนี้</div>`;
  } else {
    if (!selectedSkillName || !filtered.some(s => s.name === selectedSkillName)) {
      selectedSkillName = filtered[0].name;
    }
    box.innerHTML = filtered.map(s => {
      const active = s.name === selectedSkillName ? 'active' : '';
      const ownerTag = s.owner === 'base' ? '<i class="ri-global-line"></i> Base' : ('<i class="ri-robot-2-line"></i> @' + escapeHtml(s.owner || pid));
      return `<button type="button" class="skill-nav-item ${active}" onclick="selectSkillInStudio('${escapeHtml(s.name)}')">
        <div class="skill-nav-meta">
          <div class="skill-nav-name">${escapeHtml(s.name)}</div>
          <div class="skill-nav-desc">${ownerTag} · ${escapeHtml(s.description || 'ไม่มีคำอธิบาย')}</div>
        </div>
        <span class="badge ${s.enabled ? 'enabled' : 'disabled'}">${s.enabled ? 'ON' : 'OFF'}</span>
      </button>`;
    }).join('');
  }

  const cur = (skillsStudioCache || []).find(s => s.name === selectedSkillName);
  const titleEl = document.getElementById('skEditTitle');
  const descEl = document.getElementById('skEditDesc');
  const actEl = document.getElementById('skEditActions');
  const ta = document.getElementById('skillEditorTextarea');
  if (!cur) {
    if (titleEl) titleEl.textContent = 'เลือกสกิลทางซ้ายเพื่อดูหรือแก้ไข';
    if (descEl) descEl.textContent = 'สร้างสกิลใหม่หรือคัดลอกจากโปรไฟล์อื่นได้จากปุ่มด้านบน';
    if (actEl) actEl.style.display = 'none';
    if (ta) { ta.value = ''; ta.disabled = true; }
    return;
  }
  const ownerBadge = cur.owner === 'base' ? '<i class="ri-global-line"></i> Base (พื้นฐาน)' : ('<i class="ri-robot-2-line"></i> สกิลส่วนตัวของ @' + (cur.owner || pid));
  if (titleEl) titleEl.innerHTML = `${escapeHtml(cur.name)} <span class="badge ${cur.enabled ? 'enabled' : 'disabled'}" style="margin-left:6px">${cur.enabled ? 'เปิดใช้งาน' : 'ปิดไว้'}</span>`;
  if (descEl) descEl.textContent = `${ownerBadge} — ${cur.description || 'ไม่มีคำอธิบาย'}`;
  if (actEl) actEl.style.display = 'flex';
  const btnTog = document.getElementById('skBtnToggle');
  if (btnTog) btnTog.textContent = cur.enabled ? 'ปิดใช้งาน' : 'เปิดใช้งาน';
  if (ta) { ta.disabled = false; ta.value = cur.raw_content || ''; }
}

