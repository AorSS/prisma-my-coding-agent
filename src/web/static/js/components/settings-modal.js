/**
 * Prisma Unified Settings Modal, Cloud Auto-Updater & Notification Settings Component
 */
function openSettingsModal(pane = 'models') {
  if (typeof syncPrismaVoiceVizControls === 'function') syncPrismaVoiceVizControls();
  if (typeof startPrismaVoiceCanvas === 'function') startPrismaVoiceCanvas();
  initSettingsModalLayout();
  const _scSel = document.getElementById('cfgScopeProfile');
  if (_scSel && _scSel.dataset.userPicked !== '1') {
    const _act = (typeof lastStateCache !== 'undefined' && lastStateCache && lastStateCache.active_profile) || 'prisma';
    if ([..._scSel.options].some(o => o.value === _act)) {
      _scSel.value = _act;
      if (typeof syncPrismaSelect === 'function') syncPrismaSelect(_scSel);
    }
  }
  if (typeof clearSettingsSearchFocus === 'function') clearSettingsSearchFocus();
  const ov = document.getElementById('settingsModalOverlay');
  if (ov) ov.classList.add('open');
  if (window.innerWidth <= 860 && typeof closeAllOverlays === 'function') closeAllOverlays();
  const resolvedPane = (pane === 'voice') ? 'profiles' : pane;
  const btn = document.querySelector(`#smSidebarNav .sm-nav-btn[data-sm-pane="${resolvedPane}"]`);
  switchSettingsPane(pane, btn, arguments.length === 0);
  if (arguments.length === 0 && window.PrismaMobileUX && window.PrismaMobileUX.isMobile()) {
    window.PrismaMobileUX.showMobileSettingsList();
  }
}

async function closeSettingsModal(force) {
  if (!force && window.PrismaUX && typeof window.PrismaUX.isSettingsDirty === 'function' && window.PrismaUX.isSettingsDirty()) {
    if (typeof prismaDialogConfirm === 'function') {
      const ok = await prismaDialogConfirm('คุณมีการแก้ไขที่ยังไม่ได้บันทึก ต้องการปิดหน้าต่างตั้งค่าหรือไม่?', { danger: true, okText: 'ปิดโดยไม่บันทึก', cancelText: 'กลับไปบันทึก' });
      if (!ok) return;
    }
    window.PrismaUX.markSettingsDirty(false);
  }
  const ov = document.getElementById('settingsModalOverlay');
  if (ov) ov.classList.remove('open');
}

function switchSettingsPane(pane, btn, stayOnMobileList) {
  initSettingsModalLayout();
  const focusVoiceSection = (pane === 'voice');
  if (pane === 'voice') pane = 'profiles';
  document.querySelectorAll('#smContentArea .sm-pane').forEach(p => p.classList.remove('active'));
  let target = document.getElementById('sm-pane-' + pane);
  if (!target) {
    pane = 'models';
    target = document.getElementById('sm-pane-models');
  }
  if (target) target.classList.add('active');
  document.querySelectorAll('#smSidebarNav .sm-nav-btn').forEach(b => b.classList.remove('active'));
  if (btn) {
    btn.classList.add('active');
  } else {
    const fallbackBtn = document.querySelector(`#smSidebarNav .sm-nav-btn[data-sm-pane="${pane}"]`);
    if (fallbackBtn) fallbackBtn.classList.add('active');
  }
  // Show profile scope selector only on profile-scoped panes
  const scopeMount = document.getElementById('smScopeMount');
  if (scopeMount) {
    const showScope = (pane === 'models' || pane === 'voice');
    scopeMount.style.display = showScope ? 'flex' : 'none';
  }
  if (typeof cancelEditSavedModel === 'function') cancelEditSavedModel();
  if (pane === 'models' || pane === 'security' || pane === 'update') {
    if (typeof loadConfig === 'function') loadConfig();
    if (typeof onCfgScopeChange === 'function') onCfgScopeChange();
  }
  if (pane === 'update') {
    if (typeof loadCloudAutoUpdateStatus === 'function') loadCloudAutoUpdateStatus();
    if (window.PrismaUI && window.PrismaUI.LanguageSwitcher) window.PrismaUI.LanguageSwitcher.mount('prismaLocaleMount');
    if (window.PrismaUI && window.PrismaUI.BackupPanel) window.PrismaUI.BackupPanel.refresh('prismaBackupList');
  }
  if (pane === 'profiles') {
    if (typeof loadProfiles === 'function') loadProfiles();
    if (typeof loadProfileVoiceSettings === 'function') loadProfileVoiceSettings();
  }
  if (pane === 'bots' && typeof loadBots === 'function') loadBots();
  if (pane === 'mcp' && typeof loadMcp === 'function') loadMcp();
  if (pane === 'tunnel' && typeof loadTunnelHub === 'function') loadTunnelHub();
  if (pane === 'autostart') {
    if (typeof loadAutostartConfig === 'function') loadAutostartConfig();
    if (typeof loadAllCronJobsList === 'function') loadAllCronJobsList();
  }
  if (pane === 'about' && typeof loadSystemDocs === 'function') {
    loadSystemDocs(window._smActiveDocId || 'README.md');
  }
  if (!stayOnMobileList && window.PrismaMobileUX && window.PrismaMobileUX.isMobile()) {
    window.PrismaMobileUX.enterMobileSettingsDetail(pane, btn);
  }
  const ca = document.getElementById('smContentArea');
  if (ca) ca.scrollTop = 0;
  if (focusVoiceSection) {
    setTimeout(() => {
      const voiceMount = document.getElementById('smMountVoice');
      const det = voiceMount && voiceMount.closest('details.st-acc');
      if (det) {
        det.open = true;
        det.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }, 60);
  }
}

function openGlobalSystemUpdateTab() {
  openSettingsModal('update');
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const ov = document.getElementById('settingsModalOverlay');
    if (ov && ov.classList.contains('open')) closeSettingsModal();
  }
});


function exportStage3DSnapshot() {
  try {
    const cv = document.getElementById('model3dCanvas');
    if (!cv) { toast('3D canvas area not found', 'err'); return; }
    const title = (document.getElementById('model3dTitle') && document.getElementById('model3dTitle').textContent) || 'prisma_3d';
    const safeName = String(title).replace(/[^a-zA-Z0-9_-]+/g, '_').replace(/^_|_$/g, '') || 'prisma_3d';
    const a = document.createElement('a');
    a.href = cv.toDataURL('image/png');
    a.download = safeName + '_render.png';
    document.body.appendChild(a);
    a.click();
    a.remove();
    toast('Saved 3D render (' + a.download + ')', 'ok');
  } catch (e) { toast('Failed to save PNG: ' + e.message, 'err'); }
}

/* PrismaSelect & PrismaTooltip extracted to js/components/ui/ui-select.js and ui-tooltip.js (v207) */




/* === PRISMA v1.0.0-alpha.1: FIRST-RUN STEP-BY-STEP ONBOARDING WIZARD (12 PROVIDERS + FULL MODEL SELECTOR) === */
const _OB_PRESETS = {
  gemini: {
    label: 'Google Gemini', provider: 'gemini_native', proto: 'gemini',
    url: 'https://generativelanguage.googleapis.com/v1beta', model: 'gemini-3.5-flash-lite',
    needsKey: true, needsUrl: false,
    models: ['gemini-3.5-flash-lite', 'gemini-3.5-flash', 'gemini-3.5-pro', 'gemini-3.1-flash-lite-preview', 'gemini-3.1-pro-preview', 'gemini-3-flash-preview', 'gemini-2.0-flash'],
  },
  anthropic: {
    label: 'Anthropic Claude', provider: 'anthropic', proto: 'anthropic',
    url: 'https://api.anthropic.com/v1', model: 'claude-sonnet-4-6',
    needsKey: true, needsUrl: false,
    models: ['claude-sonnet-4-6', 'claude-opus-4-6', 'claude-haiku-4-5', 'claude-sonnet-4-5', 'claude-3-7-sonnet-latest'],
  },
  openai: {
    label: 'OpenAI GPT', provider: 'openai_responses', proto: 'openai_responses',
    url: 'https://api.openai.com/v1', model: 'gpt-4.1-mini',
    needsKey: true, needsUrl: false,
    models: ['gpt-4.1-mini', 'gpt-4.1', 'gpt-5.4', 'gpt-5-mini', 'gpt-4o', 'gpt-4o-mini', 'o4-mini', 'o3'],
  },
  deepseek: {
    label: 'DeepSeek', provider: 'deepseek', proto: 'deepseek',
    url: 'https://api.deepseek.com/v1', model: 'deepseek-chat',
    needsKey: true, needsUrl: false,
    models: ['deepseek-chat', 'deepseek-reasoner', 'deepseek-v3.2', 'deepseek-r1'],
  },
  qwen: {
    label: 'Alibaba Qwen', provider: 'qwen', proto: 'qwen',
    url: 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1', model: 'qwen3.5-plus',
    needsKey: true, needsUrl: false,
    models: ['qwen3.5-plus', 'qwen3-coder-plus', 'qwen-max', 'qwen-plus', 'qwen-turbo', 'qwq-plus', 'qwen3-235b-a22b'],
  },
  kimi: {
    label: 'Moonshot Kimi', provider: 'kimi', proto: 'moonshot_kimi',
    url: 'https://api.moonshot.cn/v1', model: 'kimi-k2.5',
    needsKey: true, needsUrl: false,
    models: ['kimi-k2.5', 'kimi-k2-0711-preview', 'kimi-k2-turbo-preview', 'moonshot-v1-128k', 'moonshot-v1-32k'],
  },
  glm: {
    label: 'Zhipu GLM', provider: 'glm', proto: 'zhipu_glm',
    url: 'https://open.bigmodel.cn/api/paas/v4', model: 'glm-5',
    needsKey: true, needsUrl: false,
    models: ['glm-5', 'glm-4.7', 'glm-4.5', 'glm-4-plus', 'glm-4-air', 'glm-4-flash'],
  },
  minimax: {
    label: 'MiniMax', provider: 'local_proxy', proto: 'openai_compatible',
    url: 'https://api.minimax.io/v1', model: 'MiniMax-M2.5',
    needsKey: true, needsUrl: false,
    models: ['MiniMax-M2.5', 'MiniMax-M2.5-highspeed', 'MiniMax-Text-01', 'abab6.5s-chat'],
  },
  xai: {
    label: 'xAI Grok', provider: 'xai', proto: 'xai_grok',
    url: 'https://api.x.ai/v1', model: 'grok-4',
    needsKey: true, needsUrl: false,
    models: ['grok-4', 'grok-4-fast', 'grok-3', 'grok-3-mini'],
  },
  openrouter: {
    label: 'OpenRouter', provider: 'local_proxy', proto: 'openai_compatible',
    url: 'https://openrouter.ai/api/v1', model: 'google/gemini-3.5-flash-lite',
    needsKey: true, needsUrl: false,
    models: [
      'google/gemini-3.5-flash-lite',
      'anthropic/claude-sonnet-4-6',
      'openai/gpt-4.1-mini',
      'deepseek/deepseek-chat-v3',
      'deepseek/deepseek-r1',
      'qwen/qwen3-coder',
      'moonshotai/kimi-k2',
      'z-ai/glm-4.5',
    ],
  },
  ollama: {
    label: 'Ollama ในเครื่อง', provider: 'ollama', proto: 'ollama',
    url: 'http://127.0.0.1:11434', model: 'qwen2.5-coder:7b',
    needsKey: false, needsUrl: true,
    models: ['qwen2.5-coder:7b', 'qwen3:8b', 'deepseek-r1:8b', 'llama3.3:latest', 'gemma3:12b', 'codellama:7b'],
  },
  local_proxy: {
    label: 'Local Proxy / อื่นๆ', provider: 'local_proxy', proto: 'openai_compatible',
    url: 'http://127.0.0.1:8080/v1', model: 'gemini-3.5-flash-lite',
    needsKey: true, needsUrl: true,
    models: ['gemini-3.5-flash-lite', 'gemini-3.5-pro', 'claude-sonnet-4-6', 'gpt-4.1-mini', 'deepseek-chat', 'qwen3.5-plus'],
  },
};
let _obStep = 1;
let _obPreset = 'gemini';
let _obAutoChecked = false;

function _obPopulateModelSelect(key) {
  const cfg = _OB_PRESETS[key] || _OB_PRESETS.gemini;
  const sel = document.getElementById('obModelSelect');
  if (!sel) return;
  const list = [...(cfg.models || [])];
  const seen = new Set(list.map(x => x.toLowerCase()));
  const cat = Array.isArray(window.modelCatalogCache) ? window.modelCatalogCache : [];
  for (const c of cat) {
    if (!c || !c.model) continue;
    const cp = String(c.protocol || '').toLowerCase();
    const cv = String(c.vendor || '').toLowerCase();
    const match = key === 'local_proxy' || key === 'openrouter'
      || cp === String(cfg.proto).toLowerCase()
      || cv.includes(key)
      || (key === 'gemini' && cp === 'gemini')
      || (key === 'openai' && cp.includes('openai'))
      || (key === 'kimi' && cp.includes('kimi'))
      || (key === 'glm' && cp.includes('glm'));
    if (match && !seen.has(c.model.toLowerCase())) {
      seen.add(c.model.toLowerCase());
      list.push(c.model);
    }
  }
  sel.innerHTML = list.map((m, i) => `<option value="${escapeHtml(m)}"${i === 0 ? ' selected' : ''}>${escapeHtml(m)}${i === 0 ? ' (แนะนำ)' : ''}</option>`).join('');
  sel.value = cfg.model;
  if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel);
}

function obOnModelSelectChange(val) {
  const mInp = document.getElementById('obModelInput');
  if (mInp && val) mInp.value = val;
}

function obSelectProvider(key, btn) {
  _obPreset = _OB_PRESETS[key] ? key : 'gemini';
  const cfg = _OB_PRESETS[_obPreset];
  document.querySelectorAll('#obProviderGrid .prisma-ob-prov').forEach(b => b.classList.toggle('selected', b.getAttribute('data-ob-prov') === _obPreset));
  const mInp = document.getElementById('obModelInput');
  if (mInp) mInp.value = cfg.model;
  const uInp = document.getElementById('obBaseUrlInput');
  if (uInp) uInp.value = cfg.url;
  const kFld = document.getElementById('obApiKeyField');
  if (kFld) kFld.style.display = cfg.needsKey ? 'flex' : 'none';
  const uFld = document.getElementById('obBaseUrlField');
  if (uFld) uFld.style.display = cfg.needsUrl ? 'flex' : 'none';
  _obPopulateModelSelect(_obPreset);
}

function _obRenderStep() {
  for (let i = 1; i <= 3; i++) {
    const s = document.getElementById('obStep' + i);
    if (s) s.style.display = (i === _obStep) ? 'flex' : 'none';
    const d = document.getElementById('obDot' + i);
    if (d) {
      d.classList.toggle('done', i < _obStep);
      d.classList.toggle('active', i === _obStep);
    }
  }
  const cnt = document.getElementById('obStepCounter');
  if (cnt) cnt.textContent = `ขั้นตอน ${_obStep} / 3`;
  const bBack = document.getElementById('obBtnBack');
  const bNext = document.getElementById('obBtnNext');
  const bFin = document.getElementById('obBtnFinish');
  if (bBack) bBack.style.display = _obStep > 1 ? 'inline-flex' : 'none';
  if (bNext) bNext.style.display = _obStep < 3 ? 'inline-flex' : 'none';
  if (bFin) bFin.style.display = _obStep === 3 ? 'inline-flex' : 'none';
  if (_obStep === 2) {
    _obPopulateModelSelect(_obPreset);
  }
  if (_obStep === 3) {
    const cfg = _OB_PRESETS[_obPreset] || _OB_PRESETS.gemini;
    const sp = document.getElementById('obSummaryProvider');
    const sm = document.getElementById('obSummaryModel');
    if (sp) sp.textContent = cfg.label;
    if (sm) sm.textContent = ((document.getElementById('obModelInput') || {}).value || cfg.model).trim();
  }
}

function obGoStep(delta) {
  const next = Math.max(1, Math.min(3, _obStep + delta));
  if (_obStep === 2 && delta > 0) {
    const cfg = _OB_PRESETS[_obPreset] || _OB_PRESETS.gemini;
    const kVal = ((document.getElementById('obApiKeyInput') || {}).value || '').trim();
    if (cfg.needsKey && !kVal) {
      toast('Please paste an API key before continuing (or skip for now)', 'err');
      const inp = document.getElementById('obApiKeyInput');
      if (inp) inp.focus();
      return;
    }
  }
  _obStep = next;
  _obRenderStep();
}

function openPrismaOnboardingWizard() {
  if (typeof closeSettingsModal === 'function') closeSettingsModal(true);
  _obStep = 1;
  obSelectProvider(_obPreset);
  _obRenderStep();
  const ov = document.getElementById('prismaOnboardingOverlay');
  if (ov) {
    ov.classList.add('open');
    if (typeof enhanceAllPrismaSelects === 'function') enhanceAllPrismaSelects(ov);
  }
}

function closePrismaOnboardingWizard(markDone) {
  if (markDone) {
    try { localStorage.setItem('prisma_onboarding_done', '1'); } catch (_) {}
  }
  const ov = document.getElementById('prismaOnboardingOverlay');
  if (ov) ov.classList.remove('open');
}

async function obFinishSetup() {
  const cfg = _OB_PRESETS[_obPreset] || _OB_PRESETS.gemini;
  const api_key = ((document.getElementById('obApiKeyInput') || {}).value || '').trim();
  const base_url = ((document.getElementById('obBaseUrlInput') || {}).value || cfg.url).trim();
  const model = ((document.getElementById('obModelInput') || {}).value || cfg.model).trim();
  const pid = (typeof lastStateCache !== 'undefined' && lastStateCache && lastStateCache.active_profile) || 'prisma';
  try {
    await api('/api/profiles/' + encodeURIComponent(pid) + '/config', {
      method: 'PUT',
      body: JSON.stringify({ provider: cfg.provider, protocol_type: cfg.proto, base_url, api_key, model }),
    });
    closePrismaOnboardingWizard(true);
    toast('Setup complete! Ready to chat with @' + pid, 'ok');
    if (typeof loadConfig === 'function') loadConfig();
    if (typeof refreshState === 'function') refreshState();
  } catch (e) { toast(e.message, 'err'); }
}

window.maybeShowPrismaOnboarding = function(st) {
  if (_obAutoChecked) return;
  _obAutoChecked = true;
  try {
    if (localStorage.getItem('prisma_onboarding_done') === '1') return;
  } catch (_) {}
  const hasSaved = Array.isArray(st && st.saved_models) && st.saved_models.length > 0;
  const hasMsgs = Array.isArray(st && st.messages) && st.messages.length > 0;
  const hasSessions = Array.isArray(st && st.sessions) && st.sessions.length > 1;
  if (hasSaved || hasMsgs || hasSessions) {
    try { localStorage.setItem('prisma_onboarding_done', '1'); } catch (_) {}
    return;
  }
  openPrismaOnboardingWizard();
};

let _smActiveDocId = 'README.md';
async function loadSystemDocs(docId) {
  const targetId = docId || _smActiveDocId || 'README.md';
  _smActiveDocId = targetId;
  window._smActiveDocId = targetId;
  const tabsEl = document.getElementById('smAboutDocTabs');
  const viewEl = document.getElementById('smAboutDocViewer');
  if (viewEl) viewEl.innerHTML = '<div style="color:var(--text-3);font-size:12.5px">Loading ' + escapeHtml(targetId) + '...</div>';
  try {
    const res = await api('/api/system/docs?name=' + encodeURIComponent(targetId));
    if (tabsEl && Array.isArray(res.docs)) {
      tabsEl.innerHTML = res.docs.filter(d => d.exists).map(d => {
        const active = d.id === res.selected ? ' btn-primary' : ' btn-secondary';
        return `<button type="button" class="btn btn-xs${active}" onclick="loadSystemDocs('${escapeHtml(d.id)}')">${escapeHtml(d.title)}</button>`;
      }).join('');
    }
    if (viewEl) {
      const md = String(res.content || '');
      if (typeof renderMarkdown === 'function') {
        viewEl.innerHTML = renderMarkdown(md);
      } else {
        viewEl.innerHTML = '<pre style="white-space:pre-wrap;margin:0;font-family:inherit">' + escapeHtml(md) + '</pre>';
      }
      viewEl.scrollTop = 0;
    }
  } catch (e) {
    if (viewEl) viewEl.innerHTML = '<div style="color:#ef4444;font-size:12.5px">' + escapeHtml(e.message || 'Failed to load document') + '</div>';
  }
}
