/* Modular part 3 extracted from views/profiles-skills-config-view.js */
async function saveTimezoneSetting() {
  try {
    const tzEl = document.getElementById('cfgTimezone');
    const timezone = (tzEl && tzEl.value) ? tzEl.value : 'Asia/Bangkok';
    const r = await api('/api/config/timezone', { method: 'POST', body: JSON.stringify({ timezone }) });
    toast(r.message || `Timezone set to ${timezone}`, 'ok');
    if (typeof refreshState === 'function') refreshState();
  } catch (e) { toast(e.message, 'err'); }
}

async function saveTokenSettings() {
  try {
    const max_request_tokens = parseInt(document.getElementById('cfgMaxReqTokens').value, 10) || 24000;
    const max_context_tokens = parseInt(document.getElementById('cfgMaxCtxTokens').value, 10) || 32000;
    const compact_threshold_pct = parseInt(document.getElementById('cfgCompressPct').value, 10) || 70;
    const keep_recent_turns = parseInt(document.getElementById('cfgKeepTurns').value, 10) || 4;
    const pid = getCfgScopeProfile();
    const r = pid
      ? await api('/api/profiles/' + encodeURIComponent(pid) + '/config', { method: 'PUT', body: JSON.stringify({ max_request_tokens, max_context_tokens, compact_threshold_pct, keep_recent_turns }) })
      : await api('/api/config/tokens', { method: 'POST', body: JSON.stringify({ max_request_tokens, max_context_tokens, compact_threshold_pct, keep_recent_turns }) });
    toast(r.message, 'ok'); await refreshState(); if (getCfgScopeProfile()) onCfgScopeChange();
  } catch (e) { toast(e.message, 'err'); }
}

function getCfgScopeProfile() {
  const v = ((document.getElementById('cfgScopeProfile') || {}).value || '__core__').trim();
  return v === '__core__' ? null : v;
}
let _savedModelsCacheByPid = {};
let _editingSavedModel = null;

function renderSavedModelsList(pid, list) {
  const box = document.getElementById('savedModelsList');
  if (!box) return;
  const items = list || [];
  _savedModelsCacheByPid[pid] = items;
  if (!items.length) {
    box.innerHTML = '<div style="color:var(--text-3);padding:12px 4px;text-align:center">ยังไม่มีโมเดลที่บันทึกไว้ — เลือกค่าย AI, ใส่ API Key แล้วกดปุ่ม "บันทึกการตั้งค่า" ด้านบนได้เลย</div>';
    return;
  }
  box.innerHTML = '<div style="display:flex;flex-direction:column;gap:8px">' + items.map((m, idx) => {
    const ep = (m.base_url || '').replace(/^https?:\/\//, '').slice(0, 38);
    const caps = Array.isArray(m.capabilities) ? m.capabilities : ['chat'];
    const capDefs = [
      ['chat', 'แชท'],
      ['voice_live', 'เสียงสด'],
      ['asr', 'ถอดเสียง'],
      ['summary', 'ระบบ'],
      ['image', 'สร้างภาพ'],
      ['video', 'วิดีโอ'],
    ];
    const capPills = capDefs.map(([ck, clbl]) => {
      const on = caps.includes(ck);
      return `<button type="button" onclick="event.stopPropagation();toggleSavedModelCapability('${escapeHtml(pid)}','${escapeHtml(m.id)}','${ck}')" title="คลิกเพื่อเปิด/ปิดหน้าที่นี้" style="font-size:10.5px;padding:2px 7px;border-radius:999px;border:1px solid ${on ? 'var(--accent)' : 'var(--border)'};background:${on ? 'rgba(99,102,241,0.14)' : 'transparent'};color:${on ? 'var(--accent)' : 'var(--text-3)'};cursor:pointer;font-weight:${on ? '700' : '500'}">${on ? '✓ ' : '+ '}${clbl}</button>`;
    }).join('');
    const dispLabel = (m.label && m.label !== m.model && m.label !== `${m.provider}:${m.model}`) ? m.label : m.model;
    const keyCount = Array.isArray(m.key_ids) ? m.key_ids.length : (m.api_key ? 1 : 0);
    const isEditing = !!(_editingSavedModel && _editingSavedModel.pid === pid && _editingSavedModel.item && String(_editingSavedModel.item.id) === String(m.id));
    return `<div class="sm-lib-card${isEditing ? ' is-editing' : ''}" style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:10px 12px;border-radius:12px;border:${isEditing ? '2px solid var(--accent)' : '1px solid var(--border)'};background:${isEditing ? 'rgba(99,102,241,0.08)' : 'var(--surface)'};box-shadow:${isEditing ? '0 0 0 3px rgba(99,102,241,0.16)' : 'none'};flex-wrap:wrap;cursor:pointer" onclick="editSavedModelInCfg('${escapeHtml(pid)}','${escapeHtml(m.id)}')" title="คลิกเพื่อโหลดค่าเดิมขึ้นมาแก้ไข">
      <div class="sm-lib-main" style="min-width:0;flex:1">
        <div class="sm-lib-head" style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
          <span class="sm-lib-title" style="font-weight:700;font-size:13px;color:var(--text)">${escapeHtml(dispLabel)}</span>
          ${dispLabel !== m.model ? `<span class="pill-subtle" style="font-size:10px;padding:1px 6px">${escapeHtml(m.model)}</span>` : ''}
          <span class="pill-subtle" style="font-size:10.5px;padding:2px 7px">${escapeHtml(m.provider)}</span>
          ${keyCount > 0 ? `<span class="pill-subtle" style="font-size:10.5px;padding:2px 7px"><i class="ri-key-2-line"></i> ${keyCount} คีย์</span>` : ''}
          ${isEditing ? '<span style="display:inline-flex;align-items:center;gap:4px;font-size:10.5px;font-weight:700;padding:1px 7px;border-radius:999px;background:rgba(99,102,241,0.16);color:var(--accent)"><i class="ri-edit-2-line"></i> กำลังแก้ไข</span>' : ''}
        </div>
        ${ep ? `<div class="sm-lib-ep" style="font-size:11px;color:var(--text-3);margin-top:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(ep)}</div>` : ''}
        <div class="sm-lib-caps" style="display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin-top:6px" onclick="event.stopPropagation()">${capPills}
          ${!caps.length ? '<span class="pill-subtle" style="font-size:10px;padding:2px 7px;color:var(--text-3)">พักไว้ในคลัง (ไม่เข้าลูป)</span>' : ''}
          <button type="button" class="sm-lib-add-key-btn" onclick="event.stopPropagation();addKeyToSavedModelPrompt('${escapeHtml(pid)}','${escapeHtml(m.id)}')" title="เพิ่ม API Key ใหม่ผูกเข้าลูปของโมเดลนี้โดยตรง" style="font-size:10.5px;padding:2px 7px;border-radius:999px;border:1px dashed var(--border-strong);background:transparent;color:var(--text-2);cursor:pointer"><i class="ri-key-2-line"></i> + เพิ่มคีย์เข้าลูป</button>
        </div>
      </div>
      <div class="sm-lib-actions" style="display:flex;align-items:center;gap:6px;flex-shrink:0" onclick="event.stopPropagation()">
        <button type="button" class="icon-btn-xs" title="เลื่อนขึ้น (เรียงลำดับการแสดงผลเท่านั้น)" ${idx === 0 ? 'disabled style="opacity:0.35;cursor:default"' : ''} onclick="moveSavedModelOrderInCfg('${escapeHtml(pid)}',${idx},-1)"><i class="ri-arrow-up-s-line"></i></button>
        <button type="button" class="icon-btn-xs" title="เลื่อนลง (เรียงลำดับการแสดงผลเท่านั้น)" ${idx === items.length - 1 ? 'disabled style="opacity:0.35;cursor:default"' : ''} onclick="moveSavedModelOrderInCfg('${escapeHtml(pid)}',${idx},1)"><i class="ri-arrow-down-s-line"></i></button>
        <button type="button" class="icon-btn-xs" title="ทำสำเนาโมเดลนี้เป็นใบใหม่" onclick="copySavedModelInCfg('${escapeHtml(pid)}','${escapeHtml(m.id)}')"><i class="ri-file-copy-line"></i></button>
        <button type="button" class="icon-btn-xs" title="แก้ไขการตั้งค่านี้" onclick="editSavedModelInCfg('${escapeHtml(pid)}','${escapeHtml(m.id)}')"><i class="ri-edit-line"></i></button>
        <button type="button" class="icon-btn-xs" style="color:#ef4444" title="ลบการตั้งค่านี้" onclick="deleteSavedModelInCfg('${escapeHtml(pid)}','${escapeHtml(m.id)}')"><i class="ri-delete-bin-6-line"></i></button>
      </div>
    </div>`;
  }).join('') + '</div>';
  if (typeof _renderCapabilityLoopsUI === 'function') _renderCapabilityLoopsUI();
}

function _syncQuickFormButtonsMode(mode) {
  const show = (id, yes) => { const el = document.getElementById(id); if (el) el.style.display = yes ? '' : 'none'; };
  const isEdit = mode === 'edit';
  const isCopy = mode === 'copy';
  show('btnQuickSaveActivate', !isEdit);
  show('btnQuickAddLib', !isEdit);
  show('btnQuickSaveEdit', isEdit);
  show('btnQuickSaveAsNew', isEdit);
  show('btnQuickCancel', isEdit || isCopy);
}

function _buildUniqueCopyLabel(pid, baseName) {
  const items = _savedModelsCacheByPid[pid] || [];
  const used = new Set(items.map(x => String(x.label || x.model || x.id || '').trim().toLowerCase()));
  const cleanBase = String(baseName || 'model').replace(/\s*\(Copy\s*\d+\)\s*$/i, '').trim() || 'model';
  let seq = 1;
  while (used.has(`${cleanBase} (Copy ${String(seq).padStart(2, '0')})`.toLowerCase())) seq += 1;
  return `${cleanBase} (Copy ${String(seq).padStart(2, '0')})`;
}

function _loadItemIntoQuickForm(item, labelOverride) {
  const sel = document.getElementById('quickProvider');
  if (sel && item.provider) {
    if (![...sel.options].some(o => o.value === item.provider)) {
      const opt = document.createElement('option'); opt.value = item.provider; opt.textContent = item.provider; sel.appendChild(opt);
    }
    sel.value = item.provider;
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel);
  }
  const pr = document.getElementById('quickProto');
  if (pr && item.protocol_type) { pr.value = item.protocol_type; if (typeof syncPrismaSelect === 'function') syncPrismaSelect(pr); }
  if (typeof renderModelDatalist === 'function') renderModelDatalist();
  const bu = document.getElementById('quickBaseUrl');
  if (bu) bu.value = item.base_url || '';
  const md = document.getElementById('quickModel');
  if (md) { md.value = item.model || ''; if (typeof onQuickModelInput === 'function') onQuickModelInput(item.model || ''); }
  const ml = document.getElementById('quickModelLabel');
  if (ml) ml.value = labelOverride !== undefined ? labelOverride : ((item.label && item.label !== `${item.provider}:${item.model}`) ? item.label : (item.model || ''));
  const caps = Array.isArray(item.capabilities) ? item.capabilities : ['chat'];
  const capMap = { chat: 'smCapChat', voice_live: 'smCapVoiceLive', asr: 'smCapAsr', summary: 'smCapSummary', image: 'smCapImage', video: 'smCapVideo' };
  Object.entries(capMap).forEach(([k, id]) => { const el = document.getElementById(id); if (el) el.checked = caps.includes(k); });
  if (typeof window.syncKeyVaultToCurrentProvider === 'function') window.syncKeyVaultToCurrentProvider(item.provider, item.model);
}

function toggleQuickApiKeyVisibility() {
  const ak = document.getElementById('quickApiKey');
  const btn = document.getElementById('btnToggleQuickApiKey');
  if (!ak) return;
  const show = ak.type === 'password';
  ak.type = show ? 'text' : 'password';
  if (btn) btn.innerHTML = show ? '<i class="ri-eye-off-line"></i>' : '<i class="ri-eye-line"></i>';
}

async function editSavedModelInCfg(pid, presetId) {
  const items = _savedModelsCacheByPid[pid] || [];
  const item = items.find(x => x.id === presetId);
  if (!item) return;
  _editingSavedModel = { pid, item };
  _loadItemIntoQuickForm(item);
  _syncQuickFormButtonsMode('edit');
  renderSavedModelsList(pid, items);
  const ak = document.getElementById('quickApiKey');
  const toggleBtn = document.getElementById('btnToggleQuickApiKey');
  if (ak) { ak.type = 'password'; ak.value = ''; }
  if (toggleBtn) toggleBtn.innerHTML = '<i class="ri-eye-line"></i>';
  const bn = document.getElementById('savedModelEditBanner');
  const mlEl = document.getElementById('quickModelLabel');
  if (mlEl) mlEl.dataset.userEdited = '1';
  const lbl = document.getElementById('savedModelEditLbl');
  if (lbl) lbl.textContent = `กำลังแก้ไข: ${item.label || item.model} (${item.provider})`;
  if (bn) { bn.style.display = 'flex'; bn.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
  toast(`Loaded ${item.label || item.model} into editor — edit and save`, 'info');
  try {
    const r = await api(`/api/profiles/${encodeURIComponent(pid)}/models/reveal-key`, {
      method: 'POST',
      body: JSON.stringify({ id: presetId }),
    });
    if (ak && _editingSavedModel && _editingSavedModel.item && _editingSavedModel.item.id === presetId) {
      ak.value = (r && r.api_key) ? r.api_key : '';
    }
  } catch (_) {}
}

function copySavedModelInCfg(pid, presetId) {
  const items = _savedModelsCacheByPid[pid] || [];
  const item = items.find(x => x.id === presetId);
  if (!item) return;
  _editingSavedModel = null;
  const nextLbl = _buildUniqueCopyLabel(pid, item.label || item.model);
  _loadItemIntoQuickForm(item, nextLbl);
  _syncQuickFormButtonsMode('copy');
  const bn = document.getElementById('savedModelEditBanner');
  const lbl = document.getElementById('savedModelEditLbl');
  if (lbl) lbl.textContent = `กำลังทำสำเนาเป็นใบใหม่: ${nextLbl}`;
  if (bn) { bn.style.display = 'flex'; bn.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
  toast(`Cloned ${item.label || item.model} — enter API Key (if needed) and click "+ Add to Library"`, 'info');
}

function cancelEditSavedModel() {
  const prevPid = _editingSavedModel && _editingSavedModel.pid;
  _editingSavedModel = null;
  _syncQuickFormButtonsMode('new');
  const toggleBtn = document.getElementById('btnToggleQuickApiKey');
  if (toggleBtn) toggleBtn.innerHTML = '<i class="ri-eye-line"></i>';
  const akReset = document.getElementById('quickApiKey');
  if (akReset) akReset.type = 'password';
  if (prevPid && _savedModelsCacheByPid[prevPid]) renderSavedModelsList(prevPid, _savedModelsCacheByPid[prevPid]);
  const bn = document.getElementById('savedModelEditBanner');
  if (bn) bn.style.display = 'none';
  const ml = document.getElementById('quickModelLabel');
  if (ml) { ml.value = ''; ml.dataset.userEdited = ''; }
  const ak = document.getElementById('quickApiKey');
  if (ak) ak.value = '';
  const kn = document.getElementById('quickKeyName');
  if (kn) { kn.value = ''; kn.dataset.userEdited = ''; }
  const defCaps = { smCapChat: true, smCapVoiceLive: false, smCapAsr: false, smCapSummary: true, smCapImage: false, smCapVideo: false };
  Object.entries(defCaps).forEach(([id, chk]) => { const el = document.getElementById(id); if (el) el.checked = chk; });
  if (typeof window.autoFillQuickModelLabel === 'function') window.autoFillQuickModelLabel(false);
}

async function addKeyToSavedModelPrompt(pid, presetId) {
  const items = _savedModelsCacheByPid[pid] || [];
  const item = items.find(x => x.id === presetId);
  if (!item) return;
  const dlg = window.PrismaDialog && typeof window.PrismaDialog.prompt === 'function' ? window.PrismaDialog.prompt : null;
  if (!dlg) return;
  const apiKey = await dlg(`เพิ่ม API Key เข้าลูปของโมเดล "${item.label || item.model}"`, 'วาง API Key ที่นี่ (เช่น AIza..., sk-...)');
  if (!apiKey || !String(apiKey).trim()) return;
  try {
    const r = await api(`/api/profiles/${encodeURIComponent(pid)}/models/add-key`, {
      method: 'POST',
      body: JSON.stringify({ id: presetId, api_key: String(apiKey).trim() }),
    });
    if (Array.isArray(r.saved_models)) renderSavedModelsList(pid, r.saved_models);
    if (typeof loadKeyVaultUI === 'function') loadKeyVaultUI();
    toast(`Added key to "${item.label || item.model}" rotation loop`, 'ok');
  } catch (e) { toast(e.message, 'err'); }
}
async function switchChatSavedModel(presetId) {
  const pid = (lastStateCache && lastStateCache.active_profile) || 'prisma';
  if (!presetId || presetId === '__current__') return;
  if (presetId === '__open_settings__') {
    if (typeof openSettingsModal === 'function') openSettingsModal('models');
    return;
  }
  if (presetId.startsWith('__cat__:')) {
    const parts = presetId.split(':');
    const provider = parts[1] || 'gemini_native';
    const model = parts.slice(2).join(':');
    try {
      const r = await api('/api/config/role-model', { method: 'POST', body: JSON.stringify({ role: pid, provider, model }) });
      toast(r.message || `Switched to ${model}`, 'ok');
      refreshState();
    } catch (e) { toast(e.message, 'err'); }
    return;
  }
  try {
    const r = await api(`/api/profiles/${encodeURIComponent(pid)}/models/activate`, { method: 'POST', body: JSON.stringify({ id: presetId }) });
    toast(r.message || 'Model switched', 'ok');
    refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
async function moveSavedModelOrderInCfg(pid, idx, delta) {
  const items = (_savedModelsCacheByPid[pid] || []).slice();
  const nextIdx = idx + delta;
  if (idx < 0 || idx >= items.length || nextIdx < 0 || nextIdx >= items.length) return;
  const tmp = items[idx];
  items[idx] = items[nextIdx];
  items[nextIdx] = tmp;
  _savedModelsCacheByPid[pid] = items;
  renderSavedModelsList(pid, items);
  try {
    const orderedIds = items.map(x => String(x.id || `${x.provider}:${x.model}`));
    const d = await api('/api/profiles/' + encodeURIComponent(pid) + '/models/reorder', {
      method: 'POST',
      body: JSON.stringify({ ordered_ids: orderedIds }),
    });
    if (d && Array.isArray(d.saved_models)) {
      renderSavedModelsList(pid, d.saved_models);
    }
  } catch (e) {
    if (typeof toast === 'function') toast(e.message || 'Failed to save order', 'err');
  }
}

async function activateSavedModelInCfg(pid, presetId) {
  try {
    const r = await api(`/api/profiles/${encodeURIComponent(pid)}/models/activate`, { method: 'POST', body: JSON.stringify({ id: presetId }) });
    toast(r.message || 'Model switched', 'ok');
    onCfgScopeChange(); refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
async function deleteSavedModelInCfg(pid, presetId) {
  const items = _savedModelsCacheByPid[pid] || [];
  const target = items.find(x => x.id === presetId);
  if (target) {
    const tCaps = Array.isArray(target.capabilities) ? target.capabilities : ['chat'];
    for (const [rc, rlbl] of [['chat', 'ข้อความ'], ['summary', 'ระบบ']]) {
      if (tCaps.includes(rc)) {
        const others = items.filter(x => x.id !== presetId && (Array.isArray(x.capabilities) ? x.capabilities : ['chat']).includes(rc));
        if (!others.length) {
          toast(`Cannot delete the last model in "${rlbl}" loop — add another replacement first`, 'warn');
          return;
        }
      }
    }
  }
  if (!(await prismaDialogConfirm(`ลบ Config โมเดล ${presetId} ออกจาก @${pid}?`, { danger: true, okText: 'ลบ Config' }))) return;
  try {
    await api(`/api/profiles/${encodeURIComponent(pid)}/models/${encodeURIComponent(presetId)}`, { method: 'DELETE' });
    toast('Removed model from library', 'ok');
    onCfgScopeChange(); refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
function _getEffectiveCloneTarget() {
  return getCfgScopeProfile() || (lastStateCache && lastStateCache.active_profile) || 'prisma';
}

function _populateCloneProfileSelects(effTgt) {
  const allProfs = (Array.isArray(profilesCache) && profilesCache.length)
    ? profilesCache
    : ((lastStateCache && Array.isArray(lastStateCache.profiles)) ? lastStateCache.profiles : []);
  const others = allProfs
    .map(p => (typeof p === 'string' ? p : p.name))
    .filter(n => n && n !== effTgt);
  const html = others.length
    ? others.map(n => `<option value="${escapeHtml(n)}">@${escapeHtml(n)}</option>`).join('')
    : '<option value="" disabled selected>(ยังไม่มีโปรไฟล์อื่นให้ดูดค่า)</option>';
  ['cloneSourceProfile', 'savedModelsCloneSrc'].forEach(id => {
    const sel = document.getElementById(id);
    if (!sel) return;
    const prev = sel.value;
    sel.innerHTML = html;
    if (prev && others.includes(prev)) sel.value = prev;
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel);
  });
  const b1 = document.getElementById('cloneTargetBadge');
  if (b1) b1.textContent = `เข้าสู่ @${effTgt}`;
  const b2 = document.getElementById('savedModelsCloneTargetLbl');
  if (b2) b2.textContent = `→ เข้าสู่ @${effTgt}`;
}

async function cloneModelsOnlyFromProfile() {
  const tgt = _getEffectiveCloneTarget();
  const src = ((document.getElementById('savedModelsCloneSrc') || {}).value || '').trim();
  if (!src) { toast('Please select a source profile first', 'err'); return; }
  if (src === tgt) { toast(`Cannot copy from @${src} into itself`, 'err'); return; }
  try {
    const r = await api(`/api/profiles/${encodeURIComponent(tgt)}/clone-from`, {
      method: 'POST',
      body: JSON.stringify({
        source_profile: src,
        include_config: true,
        include_base_skill_states: false,
        include_private_skills: false,
        append_saved_models: true,
      }),
    });
    toast(r.message || `Imported model library from @${src} to @${tgt}`, 'ok');
    await onCfgScopeChange();
    await refreshState();
  } catch (e) { toast(e.message, 'err'); }
}

async function runCloneProfileSettings() {
  const tgt = _getEffectiveCloneTarget();
  const src = ((document.getElementById('cloneSourceProfile') || {}).value || '').trim();
  if (!src) { toast('Please select a source profile first', 'err'); return; }
  if (src === tgt) { toast(`Cannot copy settings from @${src} into itself`, 'err'); return; }
  try {
    const r = await api(`/api/profiles/${encodeURIComponent(tgt)}/clone-from`, {
      method: 'POST',
      body: JSON.stringify({
        source_profile: src,
        include_config: !!document.getElementById('cloneIncCfg').checked,
        include_base_skill_states: !!document.getElementById('cloneIncBaseSk').checked,
        include_private_skills: !!document.getElementById('cloneIncPrivSk').checked,
      }),
    });
    toast(r.message || `Imported settings from @${src} to @${tgt} (Real-Time)`, 'ok');
    await onCfgScopeChange();
    await refreshState();
    if (typeof loadSkills === 'function') loadSkills();
  } catch (e) { toast(e.message, 'err'); }
}
async function loadCopySkillOptions() {
  const src = (document.getElementById('copySkillSrcProfile') || {}).value;
  const sel = document.getElementById('copySkillNameSelect');
  if (!src || !sel) return;
  try {
    const d = await api('/api/skills?profile=' + encodeURIComponent(src));
    sel.innerHTML = (d.skills || []).map(s => `<option value="${escapeHtml(s.name)}">${escapeHtml(s.name)} (${s.owner === 'base' ? 'Base' : '@' + s.owner})</option>`).join('') || '<option value="">ไม่มีสกิล</option>';
  } catch {}
}
async function copySkillFromOtherProfile() {
  const src = (document.getElementById('copySkillSrcProfile') || {}).value;
  const sk = (document.getElementById('copySkillNameSelect') || {}).value;
  const tgt = getSelectedSkillProfile();
  if (!src || !sk) { toast('Please select a profile and skill to copy', 'err'); return; }
  try {
    const r = await api('/api/skills/copy', { method: 'POST', body: JSON.stringify({ source_profile: src, skill_name: sk, target_profile: tgt }) });
    toast(r.message || 'Skill copied', 'ok');
    loadSkills();
  } catch (e) { toast(e.message, 'err'); }
}

async function onCfgScopeChange(fromUser) {
  _editingSavedModel = null;
  _syncQuickFormButtonsMode('new');
  const _ebn = document.getElementById('savedModelEditBanner');
  if (_ebn) _ebn.style.display = 'none';
  const _akInit = document.getElementById('quickApiKey');
  if (_akInit) { _akInit.value = ''; _akInit.type = 'password'; }
  const _akBtnInit = document.getElementById('btnToggleQuickApiKey');
  if (_akBtnInit) _akBtnInit.innerHTML = '<i class="ri-eye-line"></i>';
  const _scEl = document.getElementById('cfgScopeProfile');
  if (fromUser && _scEl) _scEl.dataset.userPicked = '1';
  const pid = getCfgScopeProfile();
  const hint = document.getElementById('cfgScopeHint');
  const resetBtn = document.getElementById('btnResetProfCfg');
  const cloneBar = document.getElementById('cloneProfileBar');
  const effTgt = _getEffectiveCloneTarget();
  _populateCloneProfileSelects(effTgt);
  if (cloneBar) cloneBar.style.display = 'block';
  if (!pid) {
    if (hint) hint.textContent = 'กำลังแก้ไขค่าระบบหลังบ้าน (ค่าเริ่มต้นเมื่อสร้างโปรไฟล์ใหม่)';
    if (resetBtn) resetBtn.style.display = 'none';
    const _rstAcc = document.getElementById('profResetDangerAcc');
    if (_rstAcc) { _rstAcc.style.display = 'none'; _rstAcc.open = false; }
    const actP = (lastStateCache && lastStateCache.active_profile) || 'prisma';
    renderSavedModelsList(actP, (lastStateCache && lastStateCache.saved_models) || []);
    loadConfig();
    if (typeof loadKeyVaultUI === 'function') loadKeyVaultUI();
    return;
  }
  try {
    const r = await api('/api/profiles/' + encodeURIComponent(pid) + '/config');
    if (hint) hint.textContent = r.has_override ? `ใช้ไฟล์แยก workspace_memory/${r.config_path}` : `พร้อมตั้งค่าให้ @${pid} (ใส่ API Key แล้วกดบันทึกได้เลย)`;
    if (resetBtn) resetBtn.style.display = r.has_override ? 'inline-flex' : 'none';
    const _rstAcc = document.getElementById('profResetDangerAcc');
    if (_rstAcc) { _rstAcc.style.display = r.has_override ? 'block' : 'none'; if (!r.has_override) _rstAcc.open = false; }
    const ef = r.effective || {};
    if (document.getElementById('quickProvider') && ef.provider) document.getElementById('quickProvider').value = ef.provider;
    if (document.getElementById('quickModel') && ef.model) document.getElementById('quickModel').value = ef.model;
    if (document.getElementById('quickBaseUrl') && ef.base_url !== undefined) document.getElementById('quickBaseUrl').value = ef.base_url;
    if (document.getElementById('quickProto') && ef.protocol_type) document.getElementById('quickProto').value = ef.protocol_type;
    if (document.getElementById('cfgMaxReqTokens') && ef.max_request_tokens) document.getElementById('cfgMaxReqTokens').value = ef.max_request_tokens;
    if (document.getElementById('cfgMaxCtxTokens') && ef.max_context_tokens) document.getElementById('cfgMaxCtxTokens').value = ef.max_context_tokens;
    if (document.getElementById('cfgCompressPct') && ef.compact_threshold_pct) {
      document.getElementById('cfgCompressPct').value = ef.compact_threshold_pct;
      const lbl = document.getElementById('cfgCompressPctLbl'); if (lbl) lbl.textContent = ef.compact_threshold_pct + '%';
    }
    if (document.getElementById('cfgKeepTurns') && ef.keep_recent_turns) document.getElementById('cfgKeepTurns').value = ef.keep_recent_turns;
    if (document.getElementById('secExtRead')) document.getElementById('secExtRead').checked = !!ef.allow_external_read;
    if (document.getElementById('secExtWrite')) document.getElementById('secExtWrite').checked = !!ef.allow_external_write;
    if (document.getElementById('secAutoShell')) document.getElementById('secAutoShell').checked = !!ef.auto_approve_shell;
    const _defYamlComment = (window.PrismaI18n && window.PrismaI18n.locale !== 'th')
      ? '# Profile-specific settings for @' + pid + ' (leave blank = use Global Core)\n'
      : '# ตั้งค่าเฉพาะโปรไฟล์ @' + pid + ' (เว้นว่าง = ใช้ค่ากลาง Core)\n';
    if (document.getElementById('configEditor')) document.getElementById('configEditor').value = r.override_yaml || _defYamlComment;
    renderSavedModelsList(pid, r.saved_models || []);
    if (typeof loadKeyVaultUI === 'function') loadKeyVaultUI();
  } catch (e) { toast(e.message, 'err'); }
}
async function resetSelectedProfileConfig() {
  const pid = getCfgScopeProfile();
  if (!pid || !(await prismaDialogConfirm(`รีเซ็ตการตั้งค่าของ @${pid} กลับไปใช้ค่ากลาง Core?`, { danger: true, okText: 'รีเซ็ต' }))) return;
  try {
    const r = await api('/api/profiles/' + encodeURIComponent(pid) + '/config', { method: 'DELETE' });
    toast(r.message || 'Reset complete', 'ok');
    onCfgScopeChange(); refreshState();
  } catch (e) { toast(e.message, 'err'); }
}

async function saveQuickConfig(opts) {
  try {
    const libraryOnly = !!(opts && opts.libraryOnly);
    const saveAsNew = !!(opts && opts.saveAsNew);
    const isEdit = !!(_editingSavedModel && !saveAsNew);
    const pid = getCfgScopeProfile() || 'prisma';
    const provider = document.getElementById('quickProvider').value;
    const protocol_type = document.getElementById('quickProto').value;
    const base_url = document.getElementById('quickBaseUrl').value.trim();
    const api_key = document.getElementById('quickApiKey').value.trim();
    const selMod = ((document.getElementById('quickModelSelect') || {}).value || '').trim();
    const inpMod = ((document.getElementById('quickModel') || {}).value || '').trim();
    const model = (selMod || inpMod).trim();
    if (!model) { toast('Please select an AI model before saving', 'err'); return; }
    const mlEl = document.getElementById('quickModelLabel');
    let label = (mlEl && mlEl.value ? mlEl.value : '').trim();
    const items = _savedModelsCacheByPid[pid] || [];
    const editId = isEdit && _editingSavedModel && _editingSavedModel.item ? _editingSavedModel.item.id : '';
    const usedLabels = new Set(
      items.filter(x => x.id !== editId).map(x => String(x.label || x.model || x.id || '').trim().toLowerCase())
    );
    if (saveAsNew) {
      if (!label || usedLabels.has(label.toLowerCase())) {
        label = _buildUniqueCopyLabel(pid, label || model);
      }
    } else {
      if (!label) {
        toast('Please enter a label for this saved model', 'err');
        if (mlEl) mlEl.focus();
        return;
      }
      if (usedLabels.has(label.toLowerCase())) {
        toast(`Model label "${label}" already exists — please choose another name`, 'err');
        if (mlEl) mlEl.focus();
        return;
      }
    }
    let capabilities = ['smCapChat', 'smCapVoiceLive', 'smCapAsr', 'smCapSummary', 'smCapImage', 'smCapVideo']
      .map(id => document.getElementById(id))
      .filter(el => el && el.checked)
      .map(el => el.value);
    // Capabilities can be empty [] (stored in library without entering any loop)
    const payload = { provider, protocol_type, base_url, api_key, model, label, capabilities, require_label: true };
    if (isEdit && _editingSavedModel.item && _editingSavedModel.item.id) {
      payload.id = _editingSavedModel.item.id;
    }
    const r = getCfgScopeProfile()
      ? await api('/api/profiles/' + encodeURIComponent(pid) + '/config', { method: 'PUT', body: JSON.stringify(payload) })
      : await api('/api/config/quick', { method: 'POST', body: JSON.stringify(payload) });
    if (Array.isArray(r.saved_models)) renderSavedModelsList(pid, r.saved_models);
    document.getElementById('quickApiKey').value = '';
    cancelEditSavedModel();
    if (typeof loadKeyVaultUI === 'function') await loadKeyVaultUI();
    if (typeof _renderCapabilityLoopsUI === 'function') _renderCapabilityLoopsUI();
    toast(r.message, 'ok'); loadConfig(); refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
async function testApiConn() {
  try {
    toast('Testing API connection...', 'info');
    const r = await api('/api/config/test', { method: 'POST', body: '{}' });
    toast('Connection successful! (' + r.model + ')', 'ok');
  } catch (e) { toast('Connection failed: ' + e.message, 'err'); }
}
function onSwapRoleOrProviderChange() {
  const prov = (document.getElementById('swapProvider') || {}).value || '';
  const mod = ((document.getElementById('swapModel') || {}).value || '').trim();
  if (typeof window.syncKeyVaultToCurrentProvider === 'function') {
    window.syncKeyVaultToCurrentProvider(prov, mod);
  }
}

async function swapRoleModel() {
  try {
    const role = document.getElementById('swapRole').value;
    const prov = document.getElementById('swapProvider').value;
    const mod = document.getElementById('swapModel').value.trim();
    if (!mod) { toast('Please select or enter a model name before switching', 'err'); return; }
    const r = await api('/api/model', { method: 'POST', body: JSON.stringify({ role, spec: `${prov}:${mod}` }) });
    toast(r.message, 'ok');
    loadConfig();
    refreshState();
    if (typeof window.syncKeyVaultToCurrentProvider === 'function') window.syncKeyVaultToCurrentProvider(prov, mod);
    if (typeof loadKeyVaultUI === 'function') loadKeyVaultUI();
  } catch (e) { toast(e.message, 'err'); }
}

/* === PRISMA v1.0.0-alpha.1-v305: UNIFIED STEP-2 KEY VAULT, PROVIDER-SYNC FILTER, 3-MODE ROTATION, COOLDOWN & FALLBACK === */
let _kvState = {
  profile_id: '__core__',
  keys: [],
  routing: {
    rotation_mode: 'priority',
    cooldown_429_s: 60,
    cooldown_5xx_s: 20,
    primary_key_ids: [],
    fallbacks: [],
    voice_key_ids: [],
    voice_fallbacks: [],
  },
  stats: null,
};
let _kvFilterByProvider = true;
let _kvActiveProviderOverride = '';
let _kvActiveModelOverride = '';

function _kvCurrentScope() {
  return getCfgScopeProfile() || '__core__';
}

function _kvCanonicalProvider(raw) {
  const p = String(raw || '').trim().toLowerCase();
  if (!p) return 'gemini_native';
  if (p.includes('gemini')) return 'gemini_native';
  if (p.includes('openai')) return 'openai_responses';
  if (p.includes('anthropic') || p.includes('claude')) return 'anthropic';
  if (p.includes('deepseek')) return 'deepseek';
  if (p.includes('xai') || p.includes('grok')) return 'xai';
  if (p.includes('qwen')) return 'qwen';
  if (p.includes('ollama')) return 'ollama';
  if (p.includes('proxy') || p.includes('local')) return 'local_proxy';
  return p;
}

function _kvProviderLabel(prov) {
  const c = _kvCanonicalProvider(prov);
  const map = {
    gemini_native: 'Google Gemini',
    openai_responses: 'OpenAI',
    anthropic: 'Anthropic Claude',
    deepseek: 'DeepSeek',
    xai: 'xAI Grok',
    qwen: 'Qwen',
    ollama: 'Ollama Local',
    local_proxy: 'Local Proxy',
  };
  return map[c] || prov || 'Google Gemini';
}

function _kvCurrentProviderAndModel() {
  const prov = _kvActiveProviderOverride
    || (document.getElementById('quickProvider') || {}).value
    || 'gemini_native';
  const model = _kvActiveModelOverride
    || ((document.getElementById('quickModel') || {}).value || '').trim();
  return { provider: prov, canonical: _kvCanonicalProvider(prov), model };
}

function _kvShortProviderName(prov) {
  const c = _kvCanonicalProvider(prov);
  const map = {
    gemini_native: 'Gemini',
    openai_responses: 'OpenAI',
    anthropic: 'Claude',
    deepseek: 'DeepSeek',
    xai: 'Grok',
    qwen: 'Qwen',
    ollama: 'Ollama',
    local_proxy: 'Local',
  };
  return map[c] || String(prov || 'AI');
}

window.buildAutoKeyName = function(provider, model, baseUrl) {
  const provRaw = String(provider || '').trim();
  const modRaw = String(model || '').trim();
  const urlRaw = String(baseUrl || '').trim().toLowerCase();
  const isProxy = provRaw.toLowerCase().includes('proxy')
    || urlRaw.includes('proxy')
    || urlRaw.includes('127.0.0.1')
    || urlRaw.includes('localhost')
    || urlRaw.includes(':8080');
  const parts = [_kvShortProviderName(provRaw)];
  if (modRaw) parts.push(modRaw);
  if (isProxy && !parts.some(p => p.toLowerCase() === 'proxy')) parts.push('Proxy');
  const baseName = parts.join(' ').trim() || 'API Key';
  const existing = new Set(((_kvState && _kvState.keys) || []).map(k => String(k.name || '').trim().toLowerCase()));
  if (!existing.has(baseName.toLowerCase())) return baseName;
  let seq = 2;
  while (existing.has(`${baseName} #${seq}`.toLowerCase())) seq += 1;
  return `${baseName} #${seq}`;
};

window.autoFillQuickKeyName = function(force) {
  const nameEl = document.getElementById('quickKeyName');
  if (!nameEl) return;
  if (!force && nameEl.dataset.userEdited === '1' && nameEl.value.trim()) return;
  const prov = _kvActiveProviderOverride || (document.getElementById('quickProvider') || {}).value || 'gemini_native';
  const mod = _kvActiveModelOverride || ((document.getElementById('quickModel') || {}).value || '').trim();
  const url = ((document.getElementById('quickBaseUrl') || {}).value || '').trim();
  nameEl.value = window.buildAutoKeyName(prov, mod, url);
  nameEl.dataset.userEdited = '';
};

window.autoFillQuickModelLabel = function(force) {
  const mlEl = document.getElementById('quickModelLabel');
  if (!mlEl) return;
  if (_editingSavedModel) return;
  if (!force && mlEl.dataset.userEdited === '1' && mlEl.value.trim()) return;
  const selMod = ((document.getElementById('quickModelSelect') || {}).value || '').trim();
  const inpMod = ((document.getElementById('quickModel') || {}).value || '').trim();
  const mod = _kvActiveModelOverride || selMod || inpMod;
  if (!mod) { mlEl.value = ''; return; }
  const pid = getCfgScopeProfile() || (lastStateCache && lastStateCache.active_profile) || 'prisma';
  const items = _savedModelsCacheByPid[pid] || [];
  const used = new Set(items.map(x => String(x.label || x.model || x.id || '').trim().toLowerCase()));
  mlEl.value = used.has(mod.toLowerCase()) ? _buildUniqueCopyLabel(pid, mod) : mod;
  mlEl.dataset.userEdited = '';
};

window.syncKeyVaultToCurrentProvider = function(prov, model) {
  _kvActiveProviderOverride = prov || '';
  _kvActiveModelOverride = model || '';
  if (_kvState && Array.isArray(_kvState.keys)) {
    _renderKeyVaultUI();
    api('/api/config').then(c => {
      const tzEl = document.getElementById('cfgTimezone');
      if (tzEl && c && c.timezone) { tzEl.value = c.timezone; if (typeof syncPrismaSelect === 'function') syncPrismaSelect(tzEl); }
    }).catch(() => {});
  }
  window.autoFillQuickKeyName(false);
  window.autoFillQuickModelLabel(false);
};

function setKvProviderFilter(onlyCurrent) {
  _kvFilterByProvider = !!onlyCurrent;
  _renderKeyVaultUI();
}

async function addCurrentKeyFromStep2() {
  const apiKeyEl = document.getElementById('quickApiKey');
  const api_key = (apiKeyEl && apiKeyEl.value ? apiKeyEl.value : '').trim();
  const provider = (document.getElementById('quickProvider') || {}).value || 'gemini_native';
  const base_url = ((document.getElementById('quickBaseUrl') || {}).value || '').trim();
  if (!api_key) {
    toast('Please enter an API Key above before adding to library', 'err');
    if (apiKeyEl) apiKeyEl.focus();
    return;
  }
  const model = ((document.getElementById('quickModel') || {}).value || '').trim();
  const defaultName = window.buildAutoKeyName(provider, model, base_url);
  const nameEl = document.getElementById('quickKeyName');
  const mlSyncEl = document.getElementById('quickModelLabel');
  const typedName = ((nameEl && nameEl.value ? nameEl.value : '') || (mlSyncEl && mlSyncEl.dataset.userEdited === '1' ? mlSyncEl.value : '')).trim();
  let name = typedName || defaultName;
  // If typedName collides with an existing key name verbatim, auto-increment sequence
  const existingNames = new Set(((_kvState && _kvState.keys) || []).map(k => String(k.name || '').trim().toLowerCase()));
  if (existingNames.has(name.toLowerCase())) {
    let seq = 2;
    while (existingNames.has(`${name} #${seq}`.toLowerCase())) seq += 1;
    name = `${name} #${seq}`;
  }
  if (!name || !String(name).trim()) return;
  try {
    const r = await api('/api/key-vault/keys', {
      method: 'POST',
      body: JSON.stringify({ name: String(name).trim(), provider, api_key, base_url }),
    });
    if (apiKeyEl) apiKeyEl.value = '';
    if (nameEl) { nameEl.value = ''; nameEl.dataset.userEdited = ''; }
    const newId = r && r.key && r.key.id;
    await loadKeyVaultUI();
    if (newId) {
      const curIds = new Set(_kvState.routing.primary_key_ids || []);
      curIds.add(newId);
      _kvState.routing.primary_key_ids = Array.from(curIds);
      await api('/api/key-vault/routing', {
        method: 'POST',
        body: JSON.stringify({
          profile_id: _kvCurrentScope(),
          rotation_mode: _kvState.routing.rotation_mode || 'priority',
          cooldown_429_s: _kvState.routing.cooldown_429_s ?? 60,
          cooldown_5xx_s: _kvState.routing.cooldown_5xx_s ?? 20,
          primary_key_ids: _kvState.routing.primary_key_ids,
          fallbacks: _kvState.routing.fallbacks || [],
          voice_key_ids: _kvState.routing.voice_key_ids || [],
          voice_fallbacks: _kvState.routing.voice_fallbacks || [],
        }),
      });
      await loadKeyVaultUI();
    }
    const acc = document.getElementById('kvVaultAcc');
    if (acc && !acc.open) acc.open = true;
    toast(`Added key "${String(name).trim()}" to library and enabled in loop`, 'ok');
  } catch (e) { toast(e.message, 'err'); }
}

async function loadKeyVaultUI() {
  const scope = _kvCurrentScope();
  try {
    const d = await api('/api/key-vault?profile=' + encodeURIComponent(scope));
    _kvState.profile_id = d.profile_id || scope;
    _kvState.keys = Array.isArray(d.keys) ? d.keys : [];
    _kvState.routing = d.routing || _kvState.routing;
    _kvState.stats = d.stats || null;
    _renderKeyVaultUI();
    window.autoFillQuickKeyName(false);
    if (typeof window.autoFillQuickModelLabel === 'function') window.autoFillQuickModelLabel(false);
  } catch (_) {}
}

function _renderKeyVaultUI() {
  const keys = _kvState.keys || [];
  const rt = _kvState.routing || {};
  const pSet = new Set(rt.primary_key_ids || []);
  const vSet = new Set(rt.voice_key_ids || []);
  const curCtx = _kvCurrentProviderAndModel();

  const ctxBadge = document.getElementById('kvProviderContextBadge');
  if (ctxBadge) {
    const modTxt = curCtx.model ? ` · ${curCtx.model}` : '';
    ctxBadge.textContent = `ค่ายที่เลือก: ${_kvProviderLabel(curCtx.provider)}${modTxt}`;
  }
  const bMatch = document.getElementById('btnKvFilterMatch');
  const bAll = document.getElementById('btnKvFilterAll');
  if (bMatch && bAll) {
    bMatch.classList.toggle('btn-primary', _kvFilterByProvider);
    bMatch.classList.toggle('btn-secondary', !_kvFilterByProvider);
    bAll.classList.toggle('btn-primary', !_kvFilterByProvider);
    bAll.classList.toggle('btn-secondary', _kvFilterByProvider);
  }

  const visibleKeys = _kvFilterByProvider
    ? keys.filter(k => _kvCanonicalProvider(k.provider) === curCtx.canonical)
    : keys;

  const kList = document.getElementById('kvKeysList');
  if (kList) {
    if (!visibleKeys.length) {
      const hintTxt = keys.length && _kvFilterByProvider
        ? `ยังไม่มีคีย์ของค่าย ${_kvProviderLabel(curCtx.provider)} — ใส่ API Key ด้านบนแล้วกด "+ เพิ่มคีย์เข้าคลัง" หรือกด "แสดงทุกค่าย"`
        : 'ยังไม่มีคีย์ในคลัง — ใส่ API Key ในช่องด้านบน (ข้อ 2) แล้วกดปุ่ม "+ เพิ่มคีย์เข้าคลัง" ได้เลย';
      kList.innerHTML = `<div style="font-size:12px;color:var(--text-3);padding:8px 4px;text-align:center">${escapeHtml(hintTxt)}</div>`;
    } else {
      kList.innerHTML = visibleKeys.map(k => {
        const isCd = (k.cooldown_remaining_s || 0) > 0;
        const badge = isCd
          ? `<span class="badge paused">คูลดาวน์ ${k.cooldown_remaining_s}s</span>`
          : `<span class="badge enabled">พร้อมใช้</span>`;
        return `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;border-radius:10px;border:1px solid var(--border);background:var(--surface);flex-wrap:wrap">
          <label style="display:inline-flex;align-items:center;gap:8px;cursor:pointer;flex:1;min-width:0;margin:0">
            <input type="checkbox" class="kv-primary-chk" value="${escapeHtml(k.id)}" ${pSet.has(k.id) ? 'checked' : ''} style="width:16px;height:16px;min-height:16px" />
            <span style="font-weight:600;font-size:12.5px;color:var(--text)">${escapeHtml(k.name)}</span>
            <span class="pill-subtle" style="font-size:10.5px;padding:1px 6px">${escapeHtml(k.provider)}</span>
            <span style="font-family:var(--font-mono);font-size:11px;color:var(--text-3)">${escapeHtml(k.key_preview || '')}</span>
          </label>
          <div style="display:flex;align-items:center;gap:6px;flex-shrink:0">
            ${badge}
            <button type="button" class="icon-btn-xs" style="color:#ef4444" title="ลบคีย์นี้" onclick="deleteNamedKeyFromVault('${escapeHtml(k.id)}')"><i class="ri-delete-bin-6-line"></i></button>
          </div>
        </div>`;
      }).join('');
    }
  }

  const vList = document.getElementById('kvVoiceKeysList');
  if (vList) {
    if (!keys.length) {
      vList.innerHTML = '<div style="font-size:12px;color:var(--text-3);padding:6px 4px">ยังไม่มีคีย์ในคลัง — ใส่ API Key ในแท็บ โมเดล AI &amp; API แล้วกด "+ เพิ่มคีย์เข้าคลัง" ได้เลย</div>';
    } else {
      vList.innerHTML = keys.map(k => `<label style="display:flex;align-items:center;gap:8px;padding:6px 10px;border-radius:9px;border:1px solid var(--border);background:var(--surface);cursor:pointer;margin:0">
        <input type="checkbox" class="kv-voice-chk" value="${escapeHtml(k.id)}" ${vSet.has(k.id) ? 'checked' : ''} style="width:16px;height:16px;min-height:16px" />
        <span style="font-weight:600;font-size:12.2px">${escapeHtml(k.name)}</span>
        <span class="pill-subtle" style="font-size:10.5px;padding:1px 6px">${escapeHtml(k.provider)}</span>
        <span style="font-family:var(--font-mono);font-size:11px;color:var(--text-3)">${escapeHtml(k.key_preview || '')}</span>
      </label>`).join('');
    }
  }

  if (typeof _renderCapabilityLoopsUI === 'function') _renderCapabilityLoopsUI();

  const fbKeySel = document.getElementById('kvFbKeyId');
  if (fbKeySel) {
    fbKeySel.innerHTML = '<option value="">ใช้คีย์หลักของค่ายนี้</option>' +
      keys.map(k => `<option value="${escapeHtml(k.id)}">${escapeHtml(k.name)} (${escapeHtml(k.provider)})</option>`).join('');
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(fbKeySel);
  }

  const fbBox = document.getElementById('kvFallbackList');
  const fbs = Array.isArray(rt.fallbacks) ? rt.fallbacks : [];
  if (fbBox) {
    if (!fbs.length) {
      fbBox.innerHTML = '<div style="font-size:12px;color:var(--text-3);padding:8px 4px;text-align:center">ยังไม่ได้ตั้งโมเดลสำรอง (Fallback)</div>';
    } else {
      const kMap = Object.fromEntries(keys.map(k => [k.id, k.name]));
      fbBox.innerHTML = fbs.map((fb, idx) => `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 10px;border-radius:10px;border:1px solid var(--border);background:var(--surface);flex-wrap:wrap">
        <div style="display:flex;align-items:center;gap:8px;min-width:0;flex:1;flex-wrap:wrap">
          <span class="badge in_review">#${idx + 1}</span>
          <strong style="font-size:12.5px">${escapeHtml(fb.model)}</strong>
          <span class="pill-subtle" style="font-size:10.5px;padding:1px 6px">${escapeHtml(fb.provider)}</span>
          ${fb.key_id ? `<span style="font-size:11px;color:var(--text-3)"><i class="ri-key-2-line"></i> ${escapeHtml(kMap[fb.key_id] || fb.key_id)}</span>` : ''}
        </div>
        <div style="display:flex;align-items:center;gap:4px;flex-shrink:0">
          ${idx > 0 ? `<button type="button" class="icon-btn-xs" title="เลื่อนขึ้น" onclick="moveFallbackRow(${idx}, -1)"><i class="ri-arrow-up-s-line"></i></button>` : ''}
          ${idx < fbs.length - 1 ? `<button type="button" class="icon-btn-xs" title="เลื่อนลง" onclick="moveFallbackRow(${idx}, 1)"><i class="ri-arrow-down-s-line"></i></button>` : ''}
          <button type="button" class="icon-btn-xs" style="color:#ef4444" title="ลบ Fallback" onclick="removeFallbackRow(${idx})"><i class="ri-delete-bin-6-line"></i></button>
        </div>
      </div>`).join('');
    }
  }

  const stSum = document.getElementById('kvStatsSummary');
  const stTbl = document.getElementById('kvStatsTable');
  const st = _kvState.stats || {};
  const sum = st.summary || {};
  if (stSum) {
    stSum.textContent = `คีย์ทั้งหมด ${sum.total_keys || 0} · ติดคูลดาวน์ ${sum.cooling_keys || 0} · สำเร็จ ${sum.total_ok || 0} · Error ${sum.total_errors || 0} · ใช้ Fallback ${sum.total_fallbacks || 0} ครั้ง`;
  }
  if (stTbl) {
    const mRows = (st.models || []);
    if (!keys.length && !mRows.length) {
      stTbl.innerHTML = '<div style="font-size:12px;color:var(--text-3);padding:8px 4px;text-align:center">ยังไม่มีสถิติการใช้งานในรอบนี้</div>';
    } else {
      let html = '';
      if (keys.length) {
        html += '<table><tr><th>ชื่อคีย์</th><th>สถานะ</th><th>สำเร็จ</th><th>429 / Err</th></tr>' +
          keys.map(k => {
            const stLbl = (k.cooldown_remaining_s || 0) > 0
              ? `<span class="badge paused">คูลดาวน์ ${k.cooldown_remaining_s}s</span>`
              : '<span class="badge enabled">พร้อมใช้</span>';
            return `<tr><td><b>${escapeHtml(k.name)}</b> <span style="font-size:11px;color:var(--text-3)">(${escapeHtml(k.provider)})</span></td><td>${stLbl}</td><td>${k.ok_count || 0}</td><td>${k.rate_limit_count || 0} / ${k.error_count || 0}</td></tr>`;
          }).join('') + '</table>';
      }
      if (mRows.length) {
        html += '<table style="margin-top:8px"><tr><th>โมเดล</th><th>สำเร็จ</th><th>Fallback</th><th>Error</th></tr>' +
          mRows.map(m => `<tr><td><code>${escapeHtml(m.model)}</code></td><td>${m.ok_count || 0}</td><td>${m.fallback_count || 0}</td><td>${m.error_count || 0}</td></tr>`).join('') + '</table>';
      }
      stTbl.innerHTML = html;
    }
  }
}

function setKvRotationMode(mode) {
  _kvState.routing.rotation_mode = mode;
  _renderKeyVaultUI();
}

async function deleteNamedKeyFromVault(kid) {
  if (!(await prismaDialogConfirm('ลบคีย์นี้ออกจากคลังใช่ไหม?', { danger: true, okText: 'ลบคีย์' }))) return;
  try {
    await api('/api/key-vault/keys/' + encodeURIComponent(kid), { method: 'DELETE' });
    toast('Removed key from library', 'ok');
    await loadKeyVaultUI();
  } catch (e) { toast(e.message, 'err'); }
}

function addFallbackRowToUI() {
  const provider = (document.getElementById('kvFbProvider') || {}).value || 'gemini_native';
  const model = (document.getElementById('kvFbModel') || {}).value?.trim() || '';
  const key_id = (document.getElementById('kvFbKeyId') || {}).value || '';
  if (!model) { toast('Please select or enter a fallback model first', 'err'); return; }
  _kvState.routing.fallbacks = Array.isArray(_kvState.routing.fallbacks) ? _kvState.routing.fallbacks : [];
  _kvState.routing.fallbacks.push({ provider, model, key_id });
  if (document.getElementById('kvFbModel')) document.getElementById('kvFbModel').value = '';
  _renderKeyVaultUI();
}

function moveFallbackRow(idx, dir) {
  const arr = _kvState.routing.fallbacks || [];
  const next = idx + dir;
  if (next < 0 || next >= arr.length) return;
  [arr[idx], arr[next]] = [arr[next], arr[idx]];
  _renderKeyVaultUI();
}

function removeFallbackRow(idx) {
  const arr = _kvState.routing.fallbacks || [];
  arr.splice(idx, 1);
  _renderKeyVaultUI();
}

const _CAP_LOOP_DEFS = [
  { key: 'chat', num: 1, title: 'ข้อความ / แชทหลัก', icon: 'ri-chat-3-line' },
  { key: 'voice_live', num: 2, title: 'เสียงสด', icon: 'ri-mic-line' },
  { key: 'asr', num: 3, title: 'ถอดเสียง (ASR)', icon: 'ri-voiceprint-line' },
  { key: 'summary', num: 4, title: 'ระบบ (สรุป/เบื้องหลัง)', icon: 'ri-cpu-line' },
  { key: 'image', num: 5, title: 'สร้างภาพ', icon: 'ri-image-line' },
  { key: 'video', num: 6, title: 'วิดีโอ', icon: 'ri-video-line' },
];
let _capChipDrag = null;
let _capQuickPickOpen = {};
let _capLoopExpanded = {};

function toggleCapLoopExpand(cap) {
  _capLoopExpanded[cap] = !_capLoopExpanded[cap];
  _renderCapabilityLoopsUI();
}

function _ensureCapLoopCfg(cap) {
  _kvState.routing = _kvState.routing || {};
  _kvState.routing.capability_loops = _kvState.routing.capability_loops || {};
  if (!_kvState.routing.capability_loops[cap]) {
    _kvState.routing.capability_loops[cap] = {
      rotation_mode: _kvState.routing.rotation_mode || 'priority',
      cooldown_429_s: _kvState.routing.cooldown_429_s ?? 60,
      cooldown_5xx_s: _kvState.routing.cooldown_5xx_s ?? 20,
      success_cooldown_enabled: false,
      success_cooldown_s: 61,
      model_order: [],
    };
  }
  return _kvState.routing.capability_loops[cap];
}

function _getOrderedModelsForCap(pid, cap) {
  const all = _savedModelsCacheByPid[pid] || [];
  const matched = all.filter(m => (Array.isArray(m.capabilities) ? m.capabilities : ['chat']).includes(cap));
  const loopCfg = _ensureCapLoopCfg(cap);
  const ord = Array.isArray(loopCfg.model_order) ? loopCfg.model_order : [];
  const idxMap = new Map(ord.map((id, i) => [id, i]));
  matched.sort((a, b) => {
    const ia = idxMap.has(a.id) ? idxMap.get(a.id) : 9999;
    const ib = idxMap.has(b.id) ? idxMap.get(b.id) : 9999;
    if (ia !== ib) return ia - ib;
    return (b.active ? 1 : 0) - (a.active ? 1 : 0);
  });
  loopCfg.model_order = matched.map(m => m.id);
  return { matched, all };
}

function _renderCapabilityLoopsUI() {
  const box = document.getElementById('kvCapabilityLoopsContainer');
  if (!box) return;
  const pid = getCfgScopeProfile() || (lastStateCache && lastStateCache.active_profile) || 'prisma';
  box.innerHTML = _CAP_LOOP_DEFS.map(def => {
    const cap = def.key;
    const loopCfg = _ensureCapLoopCfg(cap);
    const { matched, all } = _getOrderedModelsForCap(pid, cap);
    const matchedIds = new Set(matched.map(m => m.id));
    const availableToAdd = all.filter(m => !matchedIds.has(m.id));
    const chipsHtml = matched.length
      ? matched.map((m, idx) => {
          const dispLabel = (m.label && m.label !== m.model && m.label !== `${m.provider}:${m.model}`) ? m.label : m.model;
          return `<span class="sm-loop-chip${idx === 0 ? ' is-primary' : ''}" data-cap="${cap}" data-idx="${idx}" draggable="true" ondragstart="onCapChipDragStart(event,'${cap}',${idx})" ondragover="event.preventDefault()" ondrop="onCapChipDrop(event,'${cap}',${idx})" ontouchstart="onCapChipTouchStart(event,'${cap}',${idx})" ontouchmove="onCapChipTouchMove(event)" ontouchend="onCapChipTouchEnd(event)" style="display:inline-flex;align-items:center;gap:4px;padding:3px 7px;border-radius:999px;border:1px solid ${idx === 0 ? 'var(--accent)' : 'var(--border-strong, var(--border))'};background:${idx === 0 ? 'rgba(99,102,241,0.12)' : 'var(--surface)'};font-size:11.5px;cursor:grab;user-select:none">
            <i class="ri-draggable sm-loop-chip-grip" style="font-size:13px;color:var(--text-3);opacity:0.75"></i>
            <span class="sm-loop-chip-rank" style="font-size:10px;font-weight:700;color:${idx === 0 ? 'var(--accent)' : 'var(--text-3)'}">#${idx + 1}</span>
            <span class="sm-loop-chip-name" style="font-weight:600;color:var(--text)">${escapeHtml(dispLabel)}</span>
            <span class="sm-loop-chip-btns" style="display:inline-flex;align-items:center;gap:2px;margin-left:auto">
              ${matched.length > 1 ? `<button type="button" class="sm-loop-chip-mv" ${idx === 0 ? 'disabled' : ''} onclick="event.stopPropagation();moveCapLoopModel('${cap}',${idx},-1)" title="เลื่อนขึ้น / ลำดับก่อนหน้า" style="border:none;background:none;padding:0 2px;cursor:pointer;color:var(--text-3);font-size:12px"><i class="ri-arrow-up-s-line"></i></button>` : ''}
              ${matched.length > 1 ? `<button type="button" class="sm-loop-chip-mv" ${idx === matched.length - 1 ? 'disabled' : ''} onclick="event.stopPropagation();moveCapLoopModel('${cap}',${idx},1)" title="เลื่อนลง / ลำดับถัดไป" style="border:none;background:none;padding:0 2px;cursor:pointer;color:var(--text-3);font-size:12px"><i class="ri-arrow-down-s-line"></i></button>` : ''}
              <button type="button" class="sm-loop-chip-del" onclick="event.stopPropagation();toggleSavedModelCapability('${escapeHtml(pid)}','${escapeHtml(m.id)}','${cap}')" title="เอาโมเดลนี้ออกจากลูป ${escapeHtml(def.title)}" style="border:none;background:none;padding:0 2px;cursor:pointer;color:#ef4444;font-weight:700;font-size:13px;line-height:1"><i class="ri-close-line"></i></button>
            </span>
          </span>`;
        }).join('')
      : '<span style="font-size:11.5px;color:var(--text-3)">ยังไม่มีโมเดลในลูปนี้ (ติ๊กเลือกจากคลังด้านบนหรือกด + เลือก)</span>';

    const qpOpen = !!_capQuickPickOpen[cap];
    const qpHtml = qpOpen
      ? `<div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;padding:6px 8px;border-radius:8px;background:var(--surface-2, rgba(255,255,255,0.03));border:1px dashed var(--border)">
          <span style="font-size:11px;color:var(--text-3)">เลือกจากคลัง:</span>
          ${availableToAdd.length
            ? availableToAdd.map(m => {
                const lbl = (m.label && m.label !== m.model && m.label !== `${m.provider}:${m.model}`) ? m.label : m.model;
                return `<button type="button" onclick="toggleSavedModelCapability('${escapeHtml(pid)}','${escapeHtml(m.id)}','${cap}')" style="font-size:11px;padding:2px 8px;border-radius:999px;border:1px solid var(--border);background:var(--surface);color:var(--text);cursor:pointer">+ ${escapeHtml(lbl)}</button>`;
              }).join('')
            : '<span style="font-size:11px;color:var(--text-3)">โมเดลในคลังถูกเลือกเข้าลูปนี้ครบแล้ว</span>'}
        </div>`
      : '';

    const rotMode = loopCfg.rotation_mode || 'priority';
    const rotNameMap = { priority: 'เริ่มตัวที่ 1 เสมอ', round_robin: 'เรียงวนลูป (1→2→3)', random: 'สุ่ม', least_used: 'กระจายโหลด (น้อยสุด/วัน)' };
    const isExp = !!_capLoopExpanded[cap];
    const cd429Val = Number(loopCfg.cooldown_429_s ?? 60);
    const cd5xxVal = Number(loopCfg.cooldown_5xx_s ?? 20);
    const okCdOn = !!loopCfg.success_cooldown_enabled;
    const okCdSec = Number(loopCfg.success_cooldown_s ?? 61);
    const rotBtns = [
      ['priority', 'เริ่มตัวที่ 1 เสมอ'],
      ['round_robin', 'เรียงวนลูป (1→2→3)'],
      ['random', 'สุ่ม'],
      ['least_used', 'กระจายโหลด (น้อยสุด/วัน)'],
    ].map(([rk, rlbl]) => `<button type="button" class="btn ${rotMode === rk ? 'btn-primary' : 'btn-secondary'} btn-xs sm-loop-rot-btn" onclick="setCapLoopRotationMode('${cap}','${rk}')">${rlbl}</button>`).join('');

    return `<div class="sm-loop-card" style="padding:8px 11px;border-radius:11px;border:1px solid var(--border);background:var(--surface);display:flex;flex-direction:column;gap:7px">
      <div class="sm-loop-head" style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;cursor:pointer;user-select:none" onclick="toggleCapLoopExpand('${cap}')">
        <div class="sm-loop-title-row" style="display:flex;align-items:center;gap:6px;font-size:12.5px;font-weight:700;color:var(--text);flex-wrap:wrap">
          <i class="${isExp ? 'ri-arrow-down-s-line' : 'ri-arrow-right-s-line'}" style="color:var(--text-3);font-size:15px"></i>
          <i class="${def.icon}" style="color:var(--accent)"></i>
          <span>${def.num}. ${escapeHtml(def.title)}</span>
          <span class="pill-subtle" style="font-size:10px;padding:1px 6px">${matched.length} โมเดล</span>
          ${!isExp ? `<span style="font-size:11px;font-weight:500;color:var(--text-3)">· ${escapeHtml(rotNameMap[rotMode] || rotMode)} · 429:${cd429Val}s / 5xx:${cd5xxVal}s${okCdOn ? ` · พักหลังสำเร็จ:${okCdSec}s` : ''}</span>` : ''}
        </div>
        ${isExp ? `<button type="button" class="btn btn-secondary btn-xs sm-loop-pick-btn" onclick="event.stopPropagation();toggleCapQuickPick('${cap}')" title="เลือกโมเดลจากคลังเข้าลูปนี้"><i class="ri-add-line"></i> เลือกจากคลัง</button>` : ''}
      </div>
      ${isExp ? `
      <div class="sm-loop-chips" style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-height:32px;padding:5px 7px;border-radius:8px;border:1px solid var(--border);background:var(--bg, rgba(0,0,0,0.02))">${chipsHtml}</div>
      ${qpHtml}
      <div class="sm-loop-controls" style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
        <div class="row sm-loop-rot-row" style="gap:5px;flex-wrap:wrap">${rotBtns}</div>
        <div class="sm-loop-cd-row" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:11.5px;color:var(--text-2)">
          <label style="display:inline-flex;align-items:center;gap:4px;margin:0">429 (วิ): <input type="number" class="sm-loop-cd-input" min="0" max="3600" value="${cd429Val}" onchange="setCapLoopCooldown('${cap}','429',this.value)" style="width:62px;padding:3px 6px;font-size:11.5px;min-height:26px" /></label>
          <label style="display:inline-flex;align-items:center;gap:4px;margin:0">5xx (วิ): <input type="number" class="sm-loop-cd-input" min="0" max="600" value="${cd5xxVal}" onchange="setCapLoopCooldown('${cap}','5xx',this.value)" style="width:58px;padding:3px 6px;font-size:11.5px;min-height:26px" /></label>
          <label class="sm-loop-cd-check" style="display:inline-flex;align-items:center;gap:4px;margin:0;cursor:pointer" title="เมื่อคีย์ยิงสำเร็จ ให้พักคีย์นั้นชั่วคราวก่อนเรียกซ้ำ (กันชน Token/RPM Limit)"><input type="checkbox" ${okCdOn ? 'checked' : ''} onchange="setCapLoopSuccessCooldown('${cap}',this.checked,null)" style="width:14px;height:14px;min-height:14px" /> พักหลังสำเร็จ</label>
          <input type="number" class="sm-loop-cd-input" min="0" max="3600" value="${okCdSec}" ${okCdOn ? '' : 'disabled'} onchange="setCapLoopSuccessCooldown('${cap}',null,this.value)" style="width:58px;padding:3px 6px;font-size:11.5px;min-height:26px;opacity:${okCdOn ? '1' : '0.5'}" title="จำนวนวินาทีที่พักคีย์หลังยิงสำเร็จ (ค่าเริ่มต้น 61 วิ)" />
        </div>
      </div>` : ''}
    </div>`;
  }).join('');
}

function toggleCapQuickPick(cap) {
  _capQuickPickOpen[cap] = !_capQuickPickOpen[cap];
  _renderCapabilityLoopsUI();
}

function setCapLoopRotationMode(cap, mode) {
  const lc = _ensureCapLoopCfg(cap);
  lc.rotation_mode = mode;
  if (cap === 'chat') _kvState.routing.rotation_mode = mode;
  _renderCapabilityLoopsUI();
}

function setCapLoopSuccessCooldown(cap, enabled, sec) {
  const lc = _ensureCapLoopCfg(cap);
  if (enabled !== null && enabled !== undefined) lc.success_cooldown_enabled = !!enabled;
  if (sec !== null && sec !== undefined) {
    const num = parseInt(sec, 10);
    lc.success_cooldown_s = Number.isFinite(num) ? Math.max(0, Math.min(3600, num)) : 61;
  }
  _renderCapabilityLoopsUI();
}

function setCapLoopCooldown(cap, kind, val) {
  const lc = _ensureCapLoopCfg(cap);
  const num = parseInt(val, 10);
  if (kind === '429') {
    lc.cooldown_429_s = Number.isFinite(num) ? Math.max(0, Math.min(3600, num)) : 60;
    if (cap === 'chat') _kvState.routing.cooldown_429_s = lc.cooldown_429_s;
  } else {
    lc.cooldown_5xx_s = Number.isFinite(num) ? Math.max(0, Math.min(600, num)) : 20;
    if (cap === 'chat') _kvState.routing.cooldown_5xx_s = lc.cooldown_5xx_s;
  }
}

function onCapChipDragStart(ev, cap, idx) {
  _capChipDrag = { cap, idx };
  if (ev && ev.dataTransfer) ev.dataTransfer.effectAllowed = 'move';
}

let _capTouchDrag = null;

function onCapChipTouchStart(ev, cap, idx) {
  if (!ev || !ev.touches || ev.touches.length !== 1) return;
  if (ev.target && ev.target.closest('button')) return;
  const t = ev.touches[0];
  const el = ev.currentTarget;
  const fromGrip = !!(ev.target && ev.target.closest('.sm-loop-chip-grip'));
  _capTouchDrag = {
    cap,
    idx,
    el,
    startX: t.clientX,
    startY: t.clientY,
    active: fromGrip,
    targetIdx: idx,
  };
  if (fromGrip && el) el.classList.add('is-dragging');
}

function onCapChipTouchMove(ev) {
  if (!_capTouchDrag || !ev || !ev.touches || !ev.touches.length) return;
  const t = ev.touches[0];
  if (!_capTouchDrag.active) {
    const dist = Math.hypot(t.clientX - _capTouchDrag.startX, t.clientY - _capTouchDrag.startY);
    if (dist < 8) return;
    _capTouchDrag.active = true;
    if (_capTouchDrag.el) _capTouchDrag.el.classList.add('is-dragging');
  }
  ev.preventDefault();
  const box = document.getElementById('kvCapabilityLoopsContainer');
  if (box) {
    box.querySelectorAll('.sm-loop-chip.is-drop-target').forEach(n => n.classList.remove('is-drop-target'));
  }
  const hit = document.elementFromPoint(t.clientX, t.clientY);
  const chip = hit ? hit.closest('.sm-loop-chip') : null;
  if (chip && chip.dataset && chip.dataset.cap === _capTouchDrag.cap) {
    const tidx = parseInt(chip.dataset.idx, 10);
    if (Number.isFinite(tidx)) {
      _capTouchDrag.targetIdx = tidx;
      if (tidx !== _capTouchDrag.idx) chip.classList.add('is-drop-target');
    }
  }
}

function onCapChipTouchEnd() {
  if (!_capTouchDrag) return;
  const { cap, idx, targetIdx, active, el } = _capTouchDrag;
  _capTouchDrag = null;
  if (el) el.classList.remove('is-dragging');
  const box = document.getElementById('kvCapabilityLoopsContainer');
  if (box) {
    box.querySelectorAll('.sm-loop-chip.is-drop-target').forEach(n => n.classList.remove('is-drop-target'));
  }
  if (active && Number.isFinite(targetIdx) && targetIdx !== idx) {
    onCapChipDrop(null, cap, targetIdx, idx);
  }
}

function onCapChipDrop(ev, cap, targetIdx, overrideFromIdx) {
  if (ev) ev.preventDefault();
  const fromIdx = Number.isFinite(overrideFromIdx)
    ? overrideFromIdx
    : (_capChipDrag && _capChipDrag.cap === cap ? _capChipDrag.idx : null);
  _capChipDrag = null;
  if (fromIdx === null || fromIdx === undefined || fromIdx === targetIdx) return;
  const lc = _ensureCapLoopCfg(cap);
  const arr = (lc.model_order || []).slice();
  if (fromIdx < 0 || fromIdx >= arr.length || targetIdx < 0 || targetIdx >= arr.length) return;
  const [moved] = arr.splice(fromIdx, 1);
  arr.splice(targetIdx, 0, moved);
  lc.model_order = arr;
  _renderCapabilityLoopsUI();
  saveKeyRoutingSettings(true);
}

function moveCapLoopModel(cap, idx, dir) {
  const lc = _ensureCapLoopCfg(cap);
  const arr = (lc.model_order || []).slice();
  const next = idx + dir;
  if (next < 0 || next >= arr.length) return;
  [arr[idx], arr[next]] = [arr[next], arr[idx]];
  lc.model_order = arr;
  _renderCapabilityLoopsUI();
  saveKeyRoutingSettings(true);
}

async function saveKeyRoutingSettings(silent) {
  if (!silent) {
    const pid = getCfgScopeProfile() || (lastStateCache && lastStateCache.active_profile) || 'prisma';
    const items = _savedModelsCacheByPid[pid] || [];
    if (items.length > 0) {
      const chatCnt = items.filter(m => (Array.isArray(m.capabilities) ? m.capabilities : ['chat']).includes('chat')).length;
      const sumCnt = items.filter(m => (Array.isArray(m.capabilities) ? m.capabilities : ['chat']).includes('summary')).length;
      if (chatCnt < 1 || sumCnt < 1) {
        if (chatCnt < 1) _capLoopExpanded.chat = true;
        if (sumCnt < 1) _capLoopExpanded.summary = true;
        _renderCapabilityLoopsUI();
        toast('Both "Chat" and "System" loops require at least 1 model before saving', 'warn');
        return;
      }
    }
  }
  const visibleChks = Array.from(document.querySelectorAll('.kv-primary-chk'));
  const visibleIds = new Set(visibleChks.map(el => el.value));
  const keptHidden = (_kvState.routing.primary_key_ids || []).filter(id => !visibleIds.has(id));
  const checkedVisible = visibleChks.filter(el => el.checked).map(el => el.value);
  const primary_key_ids = Array.from(new Set([...keptHidden, ...checkedVisible]));

  const voiceChks = document.querySelectorAll('.kv-voice-chk');
  const voice_key_ids = voiceChks.length
    ? Array.from(document.querySelectorAll('.kv-voice-chk:checked')).map(el => el.value)
    : (_kvState.routing.voice_key_ids || []);
  const chatLoop = _ensureCapLoopCfg('chat');
  const payload = {
    profile_id: _kvCurrentScope(),
    rotation_mode: chatLoop.rotation_mode || _kvState.routing.rotation_mode || 'priority',
    cooldown_429_s: chatLoop.cooldown_429_s ?? 60,
    cooldown_5xx_s: chatLoop.cooldown_5xx_s ?? 20,
    primary_key_ids,
    fallbacks: _kvState.routing.fallbacks || [],
    voice_key_ids,
    voice_fallbacks: _kvState.routing.voice_fallbacks || [],
    capability_loops: _kvState.routing.capability_loops || {},
  };
  try {
    const r = await api('/api/key-vault/routing', { method: 'POST', body: JSON.stringify(payload) });
    if (!silent) toast(r.message || 'Saved all 6 rotation loops and fallbacks', 'ok');
    if (!silent) await loadKeyVaultUI();
  } catch (e) { toast(e.message, 'err'); }
}

async function resetAllKeyCooldowns() {
  try {
    const r = await api('/api/key-vault/reset-cooldown', { method: 'POST', body: '{}' });
    toast(r.message || 'Cooldowns reset', 'ok');
    await loadKeyVaultUI();
  } catch (e) { toast(e.message, 'err'); }
}

async function resetAllKeyStats() {
  try {
    const r = await api('/api/key-vault/reset-stats', { method: 'POST', body: '{}' });
    toast(r.message || 'Usage stats cleared', 'ok');
    await loadKeyVaultUI();
  } catch (e) { toast(e.message, 'err'); }
}


async function toggleSavedModelCapability(pid, presetId, cap) {
  const items = _savedModelsCacheByPid[pid] || [];
  const item = items.find(x => x.id === presetId);
  const cur = (item && Array.isArray(item.capabilities)) ? item.capabilities.slice() : ['chat'];
  const idx = cur.indexOf(cap);
  if (idx >= 0) {
    if (cap === 'chat' || cap === 'summary') {
      const others = items.filter(x => x.id !== presetId && (Array.isArray(x.capabilities) ? x.capabilities : ['chat']).includes(cap));
      if (!others.length) {
        toast(`The "${cap === 'chat' ? 'Chat' : 'System'}" loop must keep at least 1 model`, 'warn');
        return;
      }
    }
    cur.splice(idx, 1);
  } else {
    cur.push(cap);
  }
  try {
    const r = await api(`/api/profiles/${encodeURIComponent(pid)}/models/capabilities`, {
      method: 'PUT',
      body: JSON.stringify({ id: presetId, capabilities: cur }),
    });
    if (r && r.saved_models) renderSavedModelsList(pid, r.saved_models);
    toast('Updated model capabilities', 'ok');
    if (typeof refreshState === 'function') refreshState();
  } catch (e) { toast(e.message || 'Failed to update capabilities', 'err'); }
}
