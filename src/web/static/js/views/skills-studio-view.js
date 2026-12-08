/* Modular part 2 extracted from views/profiles-skills-config-view.js */
async function loadSkills() {
  try {
    const pid = getSelectedSkillProfile();
    const data = await api('/api/skills?profile=' + encodeURIComponent(pid));
    skillsStudioCache = data.skills || [];
    renderSkillsStudio();
  } catch (e) { toast(e.message, 'err'); }
}
async function importExternalSkill() {
  const source = (document.getElementById('importSkillSource')?.value || '').trim();
  if (!source) { toast('Please enter a GitHub URL, folder path, or SKILL.md content', 'err'); return; }
  const name = (document.getElementById('importSkillName')?.value || '').trim();
  const adapt_tools = !!document.getElementById('importSkillAdapt')?.checked;
  const scope = document.getElementById('importSkillScope')?.value || 'profile';
  try {
    const r = await api('/api/skills/import', {
      method: 'POST',
      body: JSON.stringify({ source, name, adapt_tools, scope, profile_id: getSelectedSkillProfile() }),
    });
    document.getElementById('importSkillSource').value = '';
    document.getElementById('importSkillName').value = '';
    selectedSkillName = r.name || name;
    toggleSkillQuickPanel('none');
    const ad = (r.adapted_tools || []).length ? ` (แปลงเครื่องมือ: ${r.adapted_tools.join(', ')})` : '';
    toast(`Imported skill ${r.name}${ad}`, 'ok');
    loadSkills();
  } catch (e) { toast(e.message, 'err'); }
}
async function createSkill() {
  const name = document.getElementById('newSkillName').value.trim(); if (!name) return;
  await api('/api/skills', { method: 'POST', body: JSON.stringify({ name, description: document.getElementById('newSkillDesc').value.trim(), profile_id: getSelectedSkillProfile() }) });
  document.getElementById('newSkillName').value = ''; document.getElementById('newSkillDesc').value = '';
  selectedSkillName = name;
  toggleSkillQuickPanel('none');
  toast('Created new skill', 'ok'); loadSkills();
}
async function toggleSkill(name, enabled) { await api(`/api/skills/${encodeURIComponent(name)}/toggle`, { method: 'POST', body: JSON.stringify({ enabled, profile_id: getSelectedSkillProfile() }) }); loadSkills(); }
async function useSkill(name) { const r = await api(`/api/skills/${encodeURIComponent(name)}/use`, { method: 'POST' }); toast(r.message, 'ok'); refreshState(); }
async function saveSkill(name, rawContent) {
  try {
    const body = { raw_content: rawContent, profile_id: getSelectedSkillProfile() };
    await api('/api/skills/' + encodeURIComponent(name), { method: 'PUT', body: JSON.stringify(body) });
    toast('Saved skill ' + name, 'ok');
    loadSkills();
  } catch (e) { toast(e.message, 'err'); }
}
function toggleSelectedSkill() {
  const cur = (skillsStudioCache || []).find(s => s.name === selectedSkillName);
  if (cur) toggleSkill(cur.name, !cur.enabled);
}
function useSelectedSkill() {
  if (selectedSkillName) useSkill(selectedSkillName);
}
function saveSelectedSkill() {
  const ta = document.getElementById('skillEditorTextarea');
  if (selectedSkillName && ta) saveSkill(selectedSkillName, ta.value);
}

async function loadMcp() {
  try {
    const data = await api('/api/mcp');
    document.getElementById('mcpList').innerHTML = '<div class="card-head">MCP Servers</div>' +
      `<table><tr><th>Name</th><th>Transport</th><th>Target</th><th>Status</th><th>Tools</th><th>Action</th></tr>` +
      data.servers.map(s => `<tr><td><b>${escapeHtml(s.name)}</b> </td><td>${s.transport}</td><td><code>${escapeHtml(s.url || s.command)}</code></td><td><span class="badge ${s.enabled ? 'enabled' : 'disabled'}">${s.enabled ? 'enabled' : 'disabled'}</span></td><td>${s.discovered_tools}</td><td><button class="btn btn-secondary btn-sm" onclick="toggleMcp('${s.name}', ${!s.enabled})">${s.enabled ? 'ปิด' : 'เปิด'}</button></td></tr>`).join('') + `</table>`;
  } catch (e) { toast(e.message, 'err'); }
}
async function addMcpServer() {
  const name = document.getElementById('mcpName').value.trim();
  const transport = document.getElementById('mcpTransport').value;
  const target = document.getElementById('mcpTarget').value.trim();
  if (!name || !target) return;
  await api('/api/mcp', { method: 'POST', body: JSON.stringify(transport === 'http' ? { name, transport, url: target, enabled: true } : { name, transport, command: target, enabled: true }) });
  document.getElementById('mcpName').value = ''; document.getElementById('mcpTarget').value = '';
  toast('Added MCP Server', 'ok'); loadMcp();
}
async function toggleMcp(name, enabled) { await api(`/api/mcp/${name}/toggle`, { method: 'POST', body: JSON.stringify({ enabled }) }); loadMcp(); }
async function syncMcpTools() { const r = await api('/api/mcp/sync', { method: 'POST' }); toast(`Synced ${r.synced_tools.length} MCP tool(s)`, 'ok'); loadMcp(); }

async function loadBots() {
  try {
    const data = await api('/api/channels');
    const channels = Array.isArray(data.channels) ? data.channels : [];
    const listEl = document.getElementById('botsList');
    if (!listEl) return;
    const platMeta = (t) => {
      const k = String(t || '').toLowerCase();
      if (k === 'telegram') return { icon: 'ri-telegram-2-fill', bg: 'rgba(14,165,233,.12)', fg: '#0284c7', label: 'Telegram' };
      if (k === 'line') return { icon: 'ri-chat-3-fill', bg: 'rgba(34,197,94,.12)', fg: '#16a34a', label: 'LINE' };
      if (k === 'facebook') return { icon: 'ri-messenger-fill', bg: 'rgba(59,130,246,.12)', fg: '#2563eb', label: 'Facebook' };
      return { icon: 'ri-robot-2-line', bg: 'var(--accent-soft)', fg: 'var(--accent)', label: k || 'Custom' };
    };
    const cardsHtml = channels.map(c => {
      const pm = platMeta(c.type);
      const pOpts = (profilesCache.length ? profilesCache.map(p => p.name) : ['prisma']);
      const optsHtml = pOpts.map(pn => `<option value="${escapeHtml(pn)}" ${pn === c.default_role ? 'selected' : ''}>@${escapeHtml(pn)}</option>`).join('');
      const errTxt = c.last_error || c.webhook_last_error || ((c.token_conflicts && c.token_conflicts.length) ? ('Token ซ้ำกับ: ' + c.token_conflicts.map(x => x.channel).join(', ')) : '');
      const statusPill = c.type === 'telegram'
        ? (errTxt
            ? `<span class="badge" style="background:rgba(239,68,68,.12);color:#dc2626;border:1px solid rgba(239,68,68,.28);white-space:nowrap">● มีปัญหา</span>`
            : (c.polling_active
                ? `<span class="badge ok" style="white-space:nowrap">● เชื่อมต่อแล้ว</span>`
                : `<span class="badge ${c.enabled ? 'enabled' : 'disabled'}" style="white-space:nowrap">${c.enabled ? '● พร้อมใช้' : '● ปิดใช้งาน'}</span>`))
        : `<span class="badge ${c.enabled ? 'enabled' : 'disabled'}" style="white-space:nowrap">${c.enabled ? '● เปิดใช้งาน' : '● ปิดใช้งาน'}</span>`;

      const subParts = [pm.label];
      if (c.bot_username) subParts.push(c.bot_username);
      if (c.token_preview && c.token_preview !== '(empty)') subParts.push('Token ' + c.token_preview);
      else subParts.push('ยังไม่ใส่ Token');
      if (c.last_poll_ok_at && !errTxt) subParts.push('OK ' + c.last_poll_ok_at);

      const ep = c.webhook_full_url || c.webhook_path || '';
      const tgBtns = c.type === 'telegram'
        ? `<button type="button" class="btn btn-secondary btn-xs" style="white-space:nowrap" onclick="diagnoseBotChannel('${escapeHtml(c.name)}')"><i class="ri-pulse-line"></i> ทดสอบ</button>`
          + `<button type="button" class="btn btn-secondary btn-xs" style="white-space:nowrap" onclick="restartTelegramBot('${escapeHtml(c.name)}')"><i class="ri-refresh-line"></i> รีสตาร์ท</button>`
          + `<button type="button" class="btn btn-secondary btn-xs" style="white-space:nowrap" onclick="toggleTelegramPolling('${escapeHtml(c.name)}', ${c.polling_active ? 'false' : 'true'})">${c.polling_active ? 'หยุด Polling' : 'เริ่ม Polling'}</button>`
          + `<button type="button" class="btn btn-secondary btn-xs" style="white-space:nowrap" onclick="bindTelegramWebhook('${escapeHtml(c.name)}', '${escapeHtml(c.public_base_url || '')}')">Webhook</button>`
        : '';

      return `<div class="bot-channel-card" style="padding:14px 16px;border-radius:14px;border:1px solid var(--border);background:var(--surface);display:flex;flex-direction:column;gap:12px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:12px;min-width:0;flex:1">
            <span style="width:38px;height:38px;border-radius:11px;background:${pm.bg};color:${pm.fg};display:inline-flex;align-items:center;justify-content:center;font-size:19px;flex-shrink:0"><i class="${pm.icon}"></i></span>
            <div style="min-width:0;flex:1;display:flex;flex-direction:column;gap:3px">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <strong style="font-size:14px;color:var(--text);white-space:nowrap">${escapeHtml(c.name)}</strong>
                ${statusPill}
              </div>
              <div style="font-size:12px;color:var(--text-3);overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${escapeHtml(subParts.join(' · '))}">${escapeHtml(subParts.join(' · '))}</div>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-shrink:0">
            <span style="font-size:11.5px;color:var(--text-3);white-space:nowrap">โปรไฟล์:</span>
            <select class="flow-pill-select" style="min-width:115px" onchange="rebindBotProfile('${escapeHtml(c.name)}', '${escapeHtml(c.type)}', ${c.enabled ? 'true' : 'false'}, this.value)">${optsHtml}</select>
          </div>
        </div>
        ${errTxt ? `<div style="font-size:12px;color:#dc2626;background:rgba(239,68,68,.07);border:1px solid rgba(239,68,68,.2);border-radius:9px;padding:7px 10px;line-height:1.4"><i class="ri-alert-line"></i> ${escapeHtml(errTxt)}</div>` : ''}
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;padding-top:10px;border-top:1px solid var(--border)">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
            ${tgBtns || '<span style="font-size:11.5px;color:var(--text-3)">พร้อมรับ Webhook</span>'}
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-shrink:0">
            <button type="button" class="btn btn-ghost btn-xs" style="white-space:nowrap" title="${escapeHtml(ep)}" onclick="copyText('${escapeHtml(ep)}')"><i class="ri-link"></i> คัดลอก URL</button>
            <button type="button" class="icon-btn-xs" style="color:#ef4444" title="ลบช่องทางนี้" onclick="deleteBotChannel('${escapeHtml(c.name)}')"><i class="ri-delete-bin-6-line"></i></button>
          </div>
        </div>
      </div>`;
    }).join('');

    listEl.innerHTML = `<div class="card-head" style="margin-bottom:10px"><h3 class="card-title">ช่องทางบอททั้งหมด</h3><span style="font-size:11.5px;color:var(--text-3)">${channels.length} ช่องทาง</span></div>`
      + (cardsHtml ? `<div style="display:flex;flex-direction:column;gap:10px">${cardsHtml}</div>` : '<div style="font-size:12.5px;color:var(--text-3);padding:12px 4px;text-align:center">ยังไม่มีช่องทางบอท</div>');
    if (typeof enhanceAllPrismaSelects === 'function') enhanceAllPrismaSelects(listEl);
    loadTunnelHub();
    loadAutostartConfig();
  } catch (e) { toast(e.message, 'err'); }
}
async function diagnoseBotChannel(name) {
  try {
    toast('Testing Telegram connection (' + name + ')...', 'info');
    const r = await api('/api/channels/' + encodeURIComponent(name) + '/diagnose', { method: 'POST', body: '{}' });
    const rep = r.report || {};
    if (rep.ok) {
      toast(`${name} (${rep.bot_username || 'OK'}) connected -> @${rep.default_role}`, 'ok');
    } else {
      const msg = rep.error || (rep.recommendations && rep.recommendations[0]) || 'พบปัญหาการเชื่อมต่อ';
      toast(`⚠ ${name}: ${msg}`, 'err');
    }
    loadBots();
  } catch (e) { toast(e.message, 'err'); }
}
async function deleteBotChannel(name) {
  if (!(await prismaDialogConfirm('ลบช่องทางบอท "' + name + '" ใช่ไหม?', { danger: true, okText: 'ลบช่องทาง' }))) return;
  try {
    await api('/api/channels/' + encodeURIComponent(name), { method: 'DELETE' });
    toast('Deleted channel ' + name, 'ok');
    loadBots();
  } catch (e) { toast(e.message, 'err'); }
}
// [v200] Tunnel/Auto-Start/Smart-Updater moved to /static/js/engine/tunnel-autostart-engine.js
let _activePresetKey = '';
let _prePresetSnap = null;

function _captureQuickFormSnap() {
  return {
    provider: (document.getElementById('quickProvider') || {}).value || '',
    proto: (document.getElementById('quickProto') || {}).value || '',
    baseUrl: (document.getElementById('quickBaseUrl') || {}).value || '',
    model: (document.getElementById('quickModel') || {}).value || '',
  };
}

function _restoreQuickFormSnap(snap) {
  if (!snap) return;
  const sel = document.getElementById('quickProvider');
  if (sel && snap.provider) { sel.value = snap.provider; if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel); }
  const pr = document.getElementById('quickProto');
  if (pr && snap.proto) { pr.value = snap.proto; if (typeof syncPrismaSelect === 'function') syncPrismaSelect(pr); }
  const bu = document.getElementById('quickBaseUrl');
  if (bu) bu.value = snap.baseUrl;
  const md = document.getElementById('quickModel');
  if (md) md.value = snap.model;
  const ms = document.getElementById('quickModelSelect');
  if (ms && Array.from(ms.options).some(o => o.value === snap.model)) {
    ms.value = snap.model;
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(ms);
  }
}

window.cancelActivePreset = function () {
  _activePresetKey = '';
  document.querySelectorAll('#advPresetBtns button[data-preset]').forEach(b => {
    b.classList.remove('btn-primary');
    b.classList.add('btn-secondary');
  });
  document.querySelectorAll('#easyProviderCards .provider-card').forEach(el => el.classList.remove('selected'));
  if (_prePresetSnap) {
    _restoreQuickFormSnap(_prePresetSnap);
    _prePresetSnap = null;
  }
  toast('Cleared provider selection — restored previous values', 'info');
};

function applyPreset(prov, protoOrBtn, url, model) {
  const isBtn = protoOrBtn && typeof protoOrBtn === 'object' && protoOrBtn.nodeType === 1;
  const proto = isBtn ? undefined : protoOrBtn;
  if (isBtn && _activePresetKey === prov) {
    window.cancelActivePreset();
    return;
  }
  if (!_activePresetKey) {
    _prePresetSnap = _captureQuickFormSnap();
  }
  _activePresetKey = prov;
  document.querySelectorAll('#advPresetBtns button[data-preset]').forEach(b => {
    const on = b.getAttribute('data-preset') === prov;
    b.classList.toggle('btn-primary', on);
    b.classList.toggle('btn-secondary', !on);
  });
  const PRESETS = {
    gemini:      ['gemini_native', 'gemini',            'https://generativelanguage.googleapis.com/v1beta', 'gemini-3.5-flash-lite'],
    openai:      ['openai',        'openai_compatible', 'https://api.openai.com/v1',                        'gpt-4.1-mini'],
    anthropic:   ['anthropic',     'anthropic',         'https://api.anthropic.com/v1',                     'claude-sonnet-4-5'],
    deepseek:    ['deepseek',      'deepseek',          'https://api.deepseek.com/v1',                      'deepseek-chat'],
    xai:         ['xai',           'xai_grok',          'https://api.x.ai/v1',                              'grok-3'],
    qwen:        ['qwen',          'qwen',              'https://dashscope-intl.aliyuncs.com/compatible-mode/v1', 'qwen-plus'],
    kimi:        ['moonshot',      'moonshot_kimi',     'https://api.moonshot.cn/v1',                       'moonshot-v1-8k'],
    glm:         ['zhipu',         'zhipu_glm',         'https://open.bigmodel.cn/api/paas/v4',             'glm-4-plus'],
    ollama:      ['ollama',        'ollama',            'http://127.0.0.1:11434',                           'qwen2.5-coder:7b'],
    local_proxy: ['local_proxy',   'openai_compatible', 'http://127.0.0.1:8080/v1',                         'gemini-3.5-flash-lite'],
  };
  let p = prov, pr = proto, u = url, m = model;
  if (!pr && PRESETS[prov]) {
    [p, pr, u, m] = PRESETS[prov];
  }
  const sel = document.getElementById('quickProvider');
  if (sel) {
    if (![...sel.options].some(o => o.value === p)) {
      const opt = document.createElement('option'); opt.value = p; opt.textContent = p; sel.appendChild(opt);
    }
    sel.value = p;
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel);
  }
  if (document.getElementById('quickProto') && pr) {
    document.getElementById('quickProto').value = pr;
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect('quickProto');
  }
  if (document.getElementById('quickBaseUrl') && u !== undefined) document.getElementById('quickBaseUrl').value = u;
  if (typeof renderModelDatalist === 'function') renderModelDatalist();
  if (document.getElementById('quickModel') && m !== undefined) {
    document.getElementById('quickModel').value = m;
    if (typeof onQuickModelInput === 'function') onQuickModelInput(m);
  }
  toast(`Loaded preset (${p}) — enter API Key and save`, 'info');
}
function onQuickProviderChange() {
  if (typeof window.syncKeyVaultToCurrentProvider === 'function') window.syncKeyVaultToCurrentProvider();
  const p = document.getElementById('quickProvider').value;
  const det = providerDetailsCache[p];
  if (det) {
    document.getElementById('quickBaseUrl').value = det.base_url || '';
    document.getElementById('quickProto').value = det.type || 'openai_compatible';
  }
  if (typeof renderModelDatalist === 'function') renderModelDatalist();
}
let modelCatalogCache = [];
window.modelCatalogCache = modelCatalogCache;
let liveEndpointModelsCache = [];
async function loadModelCatalog() {
  try {
    const data = await api('/api/models/catalog');
    modelCatalogCache = data.models || [];
    window.modelCatalogCache = modelCatalogCache;
    renderModelDatalist(liveEndpointModelsCache);
    if (window.PrismaMobileUX && typeof window.PrismaMobileUX.syncComposerSheetState === 'function') {
      window.PrismaMobileUX.syncComposerSheetState();
    }
  } catch {}
}
function renderModelDatalist(liveModels) {
  if (Array.isArray(liveModels) && liveModels.length) {
    liveEndpointModelsCache = liveModels.slice();
  }
  const _curProv = ((document.getElementById('quickProvider') || {}).value || '').trim().toLowerCase();
  const _curProto = ((document.getElementById('quickProto') || {}).value || '').trim().toLowerCase();
  const _matchesQuickProvider = (c) => {
    if (!_curProv && !_curProto) return true;
    if (_curProv === 'local_proxy' || _curProv === 'custom' || _curProto === 'openai_compatible') return true;
    const cp = String(c.protocol || '').toLowerCase();
    const cv = String(c.vendor || '').toLowerCase();
    if (_curProv.includes('gemini') || _curProto === 'gemini' || _curProto === 'gemini_live') return cp === 'gemini' || cp === 'gemini_live' || cv.includes('gemini');
    if (_curProv.includes('openai') || _curProto === 'openai_responses' || _curProto === 'openai_realtime') return cp.startsWith('openai') || cv.includes('openai');
    if (_curProv.includes('anthropic') || _curProv.includes('claude') || _curProto === 'anthropic') return cp === 'anthropic' || cv.includes('anthropic');
    if (_curProv.includes('grok') || _curProto === 'xai_grok') return cp === 'xai_grok' || cv.includes('xai');
    if (_curProv.includes('deepseek') || _curProto === 'deepseek') return cp === 'deepseek' || cv.includes('deepseek');
    if (_curProv.includes('qwen') || _curProto === 'qwen') return cp === 'qwen' || cv.includes('qwen');
    if (_curProv.includes('kimi') || _curProto === 'moonshot_kimi') return cp === 'moonshot_kimi' || cv.includes('kimi');
    if (_curProv.includes('glm') || _curProto === 'zhipu_glm') return cp === 'zhipu_glm' || cv.includes('glm');
    if (_curProv.includes('ollama') || _curProto === 'ollama') return cp === 'ollama' || cv.includes('ollama');
    if (_curProv.includes('mistral') || _curProto === 'mistral') return cp === 'mistral' || cv.includes('mistral');
    if (_curProv.includes('cohere') || _curProto === 'cohere') return cp === 'cohere' || cv.includes('cohere');
    return cp === _curProto;
  };
  const seen = new Set();
  const dlOpts = [];
  const allSelOpts = ['<option value="">-- เลือกรุ่นโมเดลจากรายการ --</option>'];
  const quickSelOpts = ['<option value="">-- เลือกรุ่นโมเดลจากรายการ --</option>'];
  for (const m of (liveModels || liveEndpointModelsCache || [])) {
    if (!seen.has(m)) {
      seen.add(m);
      dlOpts.push(`<option value="${escapeHtml(m)}">[Live] ${escapeHtml(m)}</option>`);
      allSelOpts.push(`<option value="${escapeHtml(m)}">[Live] ${escapeHtml(m)}</option>`);
      quickSelOpts.push(`<option value="${escapeHtml(m)}">[Live] ${escapeHtml(m)}</option>`);
    }
  }
  for (const c of modelCatalogCache) {
    if (!seen.has(c.model)) {
      seen.add(c.model);
      const lbl = `${c.model} · ${c.vendor || ''} (${c.tier || c.protocol || ''})`;
      dlOpts.push(`<option value="${escapeHtml(c.model)}">${escapeHtml(lbl)}</option>`);
      allSelOpts.push(`<option value="${escapeHtml(c.model)}">${escapeHtml(lbl)}</option>`);
      if (_matchesQuickProvider(c)) {
        quickSelOpts.push(`<option value="${escapeHtml(c.model)}">${escapeHtml(lbl)}</option>`);
      }
    }
  }
  const dl = document.getElementById('modelCatalogList');
  if (dl) dl.innerHTML = dlOpts.join('');
  ['quickModelSelect', 'swapModelSelect'].forEach(id => {
    const sel = document.getElementById(id);
    if (!sel) return;
    const curVal = sel.value || (id === 'quickModelSelect' ? (document.getElementById('quickModel') || {}).value : (document.getElementById('swapModel') || {}).value) || '';
    sel.innerHTML = (id === 'quickModelSelect' ? quickSelOpts : allSelOpts).join('');
    if (curVal && Array.from(sel.options).some(o => o.value === curVal)) {
      sel.value = curVal;
    }
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel);
  });
}
function onQuickModelSelectChange(val) {
  if (typeof window.syncKeyVaultToCurrentProvider === 'function') setTimeout(() => window.syncKeyVaultToCurrentProvider(), 0);
  const v = (val || '').trim();
  if (!v) return;
  const inp = document.getElementById('quickModel');
  if (inp) inp.value = v;
  onQuickModelInput(v);
  if (window.PrismaUX && typeof window.PrismaUX.markSettingsDirty === 'function') window.PrismaUX.markSettingsDirty(true);
}
function onSwapModelSelectChange(val) {
  const v = (val || '').trim();
  if (!v) return;
  const inp = document.getElementById('swapModel');
  if (inp) inp.value = v;
}
function onQuickModelInput(val) {
  if (typeof window.autoFillQuickKeyName === 'function') window.autoFillQuickKeyName(false);
  if (typeof window.autoFillQuickModelLabel === 'function') window.autoFillQuickModelLabel(false);
  const _lv = (val || '').trim().toLowerCase();
  const _capVl = document.getElementById('smCapVoiceLive');
  if (_capVl && (_lv.includes('live') || _lv.includes('realtime') || _lv.includes('omni'))) {
    _capVl.checked = true;
  }
  const v = (val || '').trim();
  const sel = document.getElementById('quickModelSelect');
  if (sel && Array.from(sel.options).some(o => o.value === v)) {
    sel.value = v;
    if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel);
  }
  const found = modelCatalogCache.find(c => c.model === v);
  if (found) {
    document.getElementById('quickProto').value = found.protocol;
    const urlEl = document.getElementById('quickBaseUrl');
    if (!urlEl.value.trim()) urlEl.value = found.default_url;
  }
}
async function fetchModelsFromEndpoint() {
  try {
    toast('Fetching live models from endpoint...', 'info');
    const r = await api('/api/models/fetch', {
      method: 'POST',
      body: JSON.stringify({
        provider: document.getElementById('quickProvider').value,
        protocol_type: document.getElementById('quickProto').value,
        base_url: document.getElementById('quickBaseUrl').value.trim(),
        api_key: document.getElementById('quickApiKey').value.trim(),
      }),
    });
    renderModelDatalist(r.models || []);
    toast(`Found ${r.count} model(s) from endpoint! Click the model field to select`, 'ok');
  } catch (e) { toast('Failed to fetch models: ' + e.message, 'err'); }
}
async function loadConfig() {
  if (!modelCatalogCache.length) loadModelCatalog();
  try {
    const data = await api('/api/config');
    providerDetailsCache = data.provider_details || {};
    document.getElementById('configEditor').value = data.config_yaml;
    const _spEl = document.getElementById('swapProvider');
    if (_spEl) _spEl.innerHTML = data.providers.map(p => `<option value="${p}">${p}</option>`).join('');
    try {
      const pData = await api('/api/profiles');
      if (pData && Array.isArray(pData.profiles)) profilesCache = pData.profiles;
    } catch (_) {}
    const realProfs = (profilesCache || []).map(p => p.name).filter(Boolean);
    const activeRoleList = realProfs.length ? realProfs : ['prisma'];
    const allRoleOpts = activeRoleList.map(r => ({ v: r, l: `@${r}` }));
    const swapRoleEl = document.getElementById('swapRole');
    if (swapRoleEl) {
      swapRoleEl.innerHTML = allRoleOpts.map(o => `<option value="${escapeHtml(o.v)}">${escapeHtml(o.l)}</option>`).join('');
      if (typeof syncPrismaSelect === 'function') syncPrismaSelect(swapRoleEl);
    }
    const cloneSrcEl = document.getElementById('cloneSourceProfile');
    if (cloneSrcEl) {
      const curScope = (document.getElementById('cfgScopeProfile') || {}).value || '__core__';
      const others = activeRoleList.filter(r => curScope === '__core__' || r !== curScope);
      cloneSrcEl.innerHTML = others.length
        ? others.map(r => `<option value="${escapeHtml(r)}">@${escapeHtml(r)}</option>`).join('')
        : '<option value="" disabled selected>(ยังไม่มีโปรไฟล์อื่นให้ดูดค่า)</option>';
      if (typeof syncPrismaSelect === 'function') syncPrismaSelect(cloneSrcEl);
    }
    const legacyInternalKeys = new Set(['orchestrator', 'architect', 'qa_reviewer', 'compressor']);
    const modelEntries = Object.entries(data.models || {}).filter(([k]) => activeRoleList.includes(k) || !legacyInternalKeys.has(k));
    const shownEntries = modelEntries.length ? modelEntries : Object.entries(data.models || {}).slice(0, 1);
    const _msEl = document.getElementById('modelsSummary');
    if (_msEl) _msEl.textContent = shownEntries.map(([k, v]) => `@${k}: ${v}`).join('  ·  ');
    const trs = data.translators || [];
    document.getElementById('translatorsTable').innerHTML =
      `<table><tr><th>Protocol</th><th>Translator Class</th><th>Capabilities</th></tr>` +
      trs.map(t => `<tr><td><code>${escapeHtml(t.protocol)}</code></td><td><b>${escapeHtml(t.class)}</b></td><td style="color:var(--text-2)">${escapeHtml(t.description)}</td></tr>`).join('') + `</table>`;
    if (lastStateCache && lastStateCache.token_usage) {
      const tu = lastStateCache.token_usage;
      if (tu.max_request_tokens) document.getElementById('cfgMaxReqTokens').value = tu.max_request_tokens;
      if (tu.max_context_tokens) document.getElementById('cfgMaxCtxTokens').value = tu.max_context_tokens;
      if (tu.threshold_pct) {
        document.getElementById('cfgCompressPct').value = tu.threshold_pct;
        document.getElementById('cfgCompressPctLbl').textContent = tu.threshold_pct + '%';
      }
      if (tu.keep_recent_turns) document.getElementById('cfgKeepTurns').value = tu.keep_recent_turns;
    }
    if (data.default_provider) {
      document.getElementById('quickProvider').value = data.default_provider;
      onQuickProviderChange();
    }
  } catch (e) { toast(e.message, 'err'); }
}
