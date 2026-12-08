/* Modular part 2 extracted from prisma-core.js */
function filterSessions() {
  const q = (document.getElementById('sessSearch').value || '').trim();
  const pf = document.getElementById('sessFilterProfile').value;
  const ch = document.getElementById('sessFilterChannel').value;
  const base = allSessionsCache.filter(s => {
    if (pf && (s.profile_id || 'orchestrator') !== pf) return false;
    if (ch) {
      const sCh = String(s.channel || 'web').toLowerCase();
      if (ch === 'background') {
        if (!(sCh === 'voice_job' || sCh === 'background' || sCh === 'ai_background' || /^\s*🎙️?/u.test(String(s.title || '')))) return false;
      } else if (sCh !== ch) {
        return false;
      }
    }
    return true;
  });
  if (!q) {
    renderSessionsList(base, lastStateCache ? lastStateCache.session_id : '');
    return;
  }
  const scored = base.map(s => {
    const titleSc = prismaFuzzyScore(q, s.title || '');
    const metaSc = prismaFuzzyScore(q, `${s.summary || ''} ${s.profile_id || ''} ${s.channel || ''} ${s.id || ''}`);
    const score = titleSc > 0 ? Math.round(titleSc * 1.45 + metaSc * 0.25) : metaSc;
    return { s, score };
  }).filter(x => x.score > 0).sort((a, b) => b.score - a.score).map(x => x.s);
  renderSessionsList(scored, lastStateCache ? lastStateCache.session_id : '', q);
}

let _refreshSeq = 0;
let _appliedRefreshSeq = 0;
let _refreshInFlight = null;
let _refreshQueued = false;
let lastMessagesSig = '';
let _lastPickerSig = '';
let _lastModelSwSig = '';
let _lastSessionsSig = '';
let _lastInspectorSig = '';
function _computeMessagesSig(st, visibleMessages, showRawTools) {
  const sid = (st && st.session_id) || '';
  const prof = (st && st.active_profile) || '';
  const running = !!(st && st.execution && st.execution.is_running);
  const parts = [sid, prof, showRawTools ? '1' : '0', running ? '1' : '0', String(visibleMessages.length)];
  for (let i = 0; i < visibleMessages.length; i++) {
    const m = visibleMessages[i] || {};
    const c = String(m.content || '');
    const tr = Array.isArray(m._tool_traces) ? m._tool_traces.length : 0;
    const at = Array.isArray(m.attachments) ? m.attachments.length : 0;
    parts.push(`${m.role || ''}:${c.length}:${c.slice(0, 24)}:${c.slice(-24)}:${tr}:${at}:${m.ts || m.timestamp || ''}`);
  }
  return parts.join('|');
}
async function refreshState() {
  if (_refreshInFlight) {
    _refreshQueued = true;
    return _refreshInFlight;
  }
  _refreshInFlight = _doRefreshState().finally(() => {
    _refreshInFlight = null;
    if (_refreshQueued) {
      _refreshQueued = false;
      refreshState();
    }
  });
  return _refreshInFlight;
}
async function _doRefreshState() {
  const mySeq = ++_refreshSeq;
  try {
    const _needFull = !!(document.getElementById('settingsModalOverlay')?.classList.contains('open') || document.getElementById('drawer')?.classList.contains('open'));
    const [st, sessData, profData] = await Promise.all([api(_needFull ? '/api/state' : '/api/state?lite=1'), api('/api/sessions'), api('/api/profiles')]);
    if (mySeq < _appliedRefreshSeq) return;
    _appliedRefreshSeq = mySeq;
    const _prevSidForDraft = (lastStateCache && lastStateCache.session_id) || '';
    lastStateCache = st;
    if (st && st.session_id && st.session_id !== _prevSidForDraft) {
      const _inpDraft = document.getElementById('chatInput');
      if (_inpDraft) {
        if (_prevSidForDraft) localStorage.setItem('prisma_draft_' + _prevSidForDraft, _inpDraft.value || '');
        const _savedDraft = localStorage.getItem('prisma_draft_' + st.session_id);
        if (_savedDraft !== null && _inpDraft.value !== _savedDraft) {
          _inpDraft.value = _savedDraft;
          _inpDraft.style.height = 'auto';
          _inpDraft.style.height = Math.min(_inpDraft.scrollHeight, 140) + 'px';
        }
      }
    }
    const staleEl = document.getElementById('staleServerBanner');
    const UI_EXPECTED_VERSION = 'v1.0.0-alpha';
    if (staleEl) {
      const srvV = String(st.server_version || '');
      const isStale = srvV !== UI_EXPECTED_VERSION;
      staleEl.classList.toggle('show', isStale);
      const stTxt = document.getElementById('staleServerText');
      if (isStale && stTxt) {
        stTxt.innerHTML = `<strong>ตรวจพบเซิร์ฟเวอร์เวอร์ชันไม่ตรงกับหน้าเว็บ</strong> (Server: <code>${escapeHtml(srvV || 'unknown')}</code> · UI: <code>${UI_EXPECTED_VERSION}</code>) — กรุณาปิดเซิร์ฟเวอร์เดิมที่ค้างอยู่แล้วรันใหม่`;
      }
    }
    allSessionsCache = sessData.sessions || [];
    profilesCache = profData.profiles || [];

    document.getElementById('wsPath').textContent = st.workspace.split(/[\\/]/).pop() + ' · ' + st.session_id.slice(-6);
    const activeProfName = st.active_profile || (profilesCache[0] && profilesCache[0].name) || 'prisma';
    document.getElementById('activeProfileBadge').textContent = '@' + activeProfName;
    document.getElementById('activeChannelBadge').textContent = st.active_channel || 'web';

    // Sync profile pickers (only rebuild DOM when signature changes to prevent flicker)
    const picker = document.getElementById('activeProfilePicker');
    const _pickerSig = activeProfName + '|' + profilesCache.map(p => p.name).join(',');
    if (picker && _pickerSig !== _lastPickerSig) {
      _lastPickerSig = _pickerSig;
      picker.innerHTML = profilesCache.map(p => `<option value="${escapeHtml(p.name)}" ${p.name === activeProfName ? 'selected' : ''}>@${escapeHtml(p.name)}</option>`).join('');
    }
    const mSw = document.getElementById('chatModelSwitcher');
    if (mSw) {
      const saved = Array.isArray(st.saved_models) ? st.saved_models : [];
      const curModelStr = (st.models && (st.models[activeProfName] || st.models.prisma || st.models.orchestrator || Object.values(st.models)[0])) || '';
      const _mSwSig = saved.length > 0
        ? ('S:' + saved.map(m => `${m.id}:${m.model}:${m.provider}:${m.active ? 1 : 0}`).join(','))
        : ('C:' + curModelStr + ':' + ((window.modelCatalogCache || []).length));
      if (_mSwSig !== _lastModelSwSig) {
        _lastModelSwSig = _mSwSig;
        if (saved.length > 0) {
          mSw.innerHTML = saved.map(m => `<option value="${escapeHtml(m.id)}" ${m.active ? 'selected' : ''}>${escapeHtml(m.model || m.id)} (${escapeHtml(m.provider || '')})</option>`).join('');
        } else {
          const cat = Array.isArray(window.modelCatalogCache) ? window.modelCatalogCache : [];
          const opts = [];
          if (curModelStr) {
            opts.push(`<option value="__current__" selected>● ${escapeHtml(curModelStr)}</option>`);
          }
          const seenCat = new Set([curModelStr.split(':').pop()]);
          for (const c of cat.slice(0, 24)) {
            if (c && c.model && !seenCat.has(c.model)) {
              seenCat.add(c.model);
              const prov = c.protocol || 'gemini';
              opts.push(`<option value="__cat__:${escapeHtml(prov)}:${escapeHtml(c.model)}">${escapeHtml(c.model)} (${escapeHtml(c.vendor || prov)})</option>`);
            }
          }
          if (!opts.length) {
            opts.push('<option value="__open_settings__">ตั้งค่าโมเดล AI...</option>');
          }
          mSw.innerHTML = opts.join('');
        }
        if (typeof syncPrismaSelect === 'function') syncPrismaSelect(mSw);
      }
    }
    if (window.PrismaMobileUX && typeof window.PrismaMobileUX.syncComposerSheetState === 'function') {
      window.PrismaMobileUX.syncComposerSheetState();
    }
    const cpSrc = document.getElementById('copySkillSrcProfile');
    if (cpSrc) {
      const prevCp = cpSrc.value;
      cpSrc.innerHTML = profilesCache.map(p => `<option value="${escapeHtml(p.name)}">@${escapeHtml(p.name)}</option>`).join('');
      if (profilesCache.some(p => p.name === prevCp)) cpSrc.value = prevCp;
    }
    const filterPf = document.getElementById('sessFilterProfile');
    const prevFilterPf = filterPf.value;
    filterPf.innerHTML = '<option value="">ทุกโปรไฟล์</option>' + profilesCache.map(p => `<option value="${escapeHtml(p.name)}">@${escapeHtml(p.name)}</option>`).join('');
    filterPf.value = prevFilterPf;
    const botRoleSel = document.getElementById('botDefaultRole');
    if (botRoleSel) {
      const prevBotRole = botRoleSel.value || 'prisma';
      botRoleSel.innerHTML = profilesCache.map(p => `<option value="${escapeHtml(p.name)}">@${escapeHtml(p.name)}</option>`).join('');
      if (profilesCache.some(p => p.name === prevBotRole)) botRoleSel.value = prevBotRole;
    }
    const skProfSel = document.getElementById('skillProfileSelect');
    if (skProfSel) {
      const prevSk = skProfSel.value || st.active_profile || 'prisma';
      skProfSel.innerHTML = profilesCache.map(p => `<option value="${escapeHtml(p.name)}">@${escapeHtml(p.name)} (${p.skill_count || 0} skills)</option>`).join('');
      if (profilesCache.some(p => p.name === prevSk)) skProfSel.value = prevSk;
    }
    const cfgScopeSel = document.getElementById('cfgScopeProfile');
    if (cfgScopeSel) {
      const actProf = st.active_profile || (profilesCache[0] && profilesCache[0].name) || 'prisma';
      const prevScope = cfgScopeSel.dataset.userPicked === '1' ? (cfgScopeSel.value || actProf) : actProf;
      const _isDevScope = !!(typeof devMode !== 'undefined' ? devMode : (localStorage.getItem('prisma_dev_mode') === '1'));
      cfgScopeSel.innerHTML =
        profilesCache.map(p => `<option value="${escapeHtml(p.name)}">@${escapeHtml(p.name)}${p.name === actProf ? ' (กำลังใช้งาน)' : ''}${p.has_custom_config ? ' ★' : ''}</option>`).join('') +
        (_isDevScope ? '<option value="__core__">ระบบหลังบ้าน (ค่าเริ่มต้นระบบ)</option>' : '');
      if (prevScope === '__core__' || profilesCache.some(p => p.name === prevScope)) {
        cfgScopeSel.value = prevScope;
      } else {
        cfgScopeSel.value = actProf;
      }
      if (typeof syncPrismaSelect === 'function') syncPrismaSelect(cfgScopeSel);
    }
    if (st.flow) {
      const cm = document.getElementById('chatModeSelect');
      const cd = document.getElementById('chatDepthSelect');
      const fm = document.getElementById('cfgFlowMode');
      const fd = document.getElementById('cfgFlowDepth');
      const ft = document.getElementById('cfgFlowTimeout');
      if (cm && document.activeElement !== cm) cm.value = st.flow.mode || 'code';
      if (cd && document.activeElement !== cd) cd.value = st.flow.depth || 'normal';
      if (fm && document.activeElement !== fm) fm.value = st.flow.mode || 'code';
      if (fd && document.activeElement !== fd) fd.value = st.flow.depth || 'normal';
      if (ft && document.activeElement !== ft) ft.value = st.flow.request_timeout_seconds || 180;
    }

    const u = st.token_usage;
    const pct = Math.min(100, Math.round((u.ratio || 0) * 100));
    const thrPct = u.threshold_pct || Math.round((u.threshold_ratio || 0.7) * 100);
    document.getElementById('tokenText').textContent = `${(u.current_tokens/1000).toFixed(1)}k / ${(u.max_tokens/1000).toFixed(0)}k (${pct}% · Auto ${thrPct}%)`;
    const fillEl = document.getElementById('tokenFill');
    fillEl.style.width = pct + '%';
    fillEl.style.background = pct >= thrPct ? 'linear-gradient(90deg, var(--amber), var(--red))' : 'linear-gradient(90deg, var(--green), var(--accent-2))';
    const cstats = u.compression_stats || {};
    const cBadge = document.getElementById('compressStatsBadge');
    if (cBadge) cBadge.textContent = cstats.total_compressions ? `บีบอัดแล้ว ${cstats.total_compressions} ครั้ง (ล่าสุดประหยัด ~${cstats.last_saved_tokens} tok)` : `Auto-Compress @ ${thrPct}%`;
    if (st.ram_stats) document.getElementById('ramText').textContent = `RAM ${st.ram_stats.rss_mb} MB`;
    // Always sync token & security inputs live whenever state refreshes
    if (u && document.getElementById('cfgMaxReqTokens')) {
      if (document.activeElement !== document.getElementById('cfgMaxReqTokens') && u.max_request_tokens) document.getElementById('cfgMaxReqTokens').value = u.max_request_tokens;
      if (document.activeElement !== document.getElementById('cfgMaxCtxTokens') && u.max_context_tokens) document.getElementById('cfgMaxCtxTokens').value = u.max_context_tokens;
      if (document.activeElement !== document.getElementById('cfgCompressPct') && thrPct) {
        document.getElementById('cfgCompressPct').value = thrPct;
        const lbl = document.getElementById('cfgCompressPctLbl');
        if (lbl) lbl.textContent = thrPct + '%';
      }
      if (document.activeElement !== document.getElementById('cfgKeepTurns') && u.keep_recent_turns) document.getElementById('cfgKeepTurns').value = u.keep_recent_turns;
    }
    if (st.security) {
      const er = document.getElementById('secExtRead');
      const ew = document.getElementById('secExtWrite');
      const as = document.getElementById('secAutoShell');
      if (er) er.checked = !!st.security.allow_external_read;
      if (ew) ew.checked = !!st.security.allow_external_write;
      if (as) as.checked = !!st.security.auto_approve_shell;
    }
    if (typeof st.config_version === 'number' && !lastConfigVersion) lastConfigVersion = st.config_version;
    if (typeof st.ui_version === 'number' && !lastUiVersion) lastUiVersion = st.ui_version;

    const _sessSig = String(st.session_id || '') + '|' + allSessionsCache.map(s => `${s.id}:${s.title}:${s.updated_at || ''}:${s.msg_count || 0}`).join(',');
    if (_sessSig !== _lastSessionsSig) {
      _lastSessionsSig = _sessSig;
      filterSessions();
    }
    if (st.execution) renderExecutionStatus(st.execution);

    // Sync AI-controlled Left Stage Board state
    if (st.stage && typeof syncStageFromServer === 'function') syncStageFromServer(st.stage);
    // Do NOT wipe Group Room messages during solo refreshState polling
    if (typeof prismaGroupState !== 'undefined' && prismaGroupState.activeRoom) return;

    const showRawTools = document.getElementById('showRawTools').checked;
    const box = document.getElementById('messages');
    const scrollWrap = document.getElementById('messagesScroll');
    const _rawVisible = (st.messages || []).filter(m => {
      if (m.role === 'tool' && !showRawTools) return false;
      if (m.role === 'assistant' && m.tool_calls && !String(m.content || '').trim() && !showRawTools) return false;
      if (m.role === 'assistant' && !String(m.content || '').trim() && (!m._tool_traces || !m._tool_traces.length) && !showRawTools) return false;
      return true;
    });
    // CRITICAL BUG #1 GUARD: While sending/running, NEVER wipe optimistic user message + thinking bubble back to blank Hero!
    if (!_rawVisible.length && (isSending || (st.execution && st.execution.is_running))) {
      return;
    }
    const visibleMessages = _rawVisible;
    const _nextMsgSig = _computeMessagesSig(st, visibleMessages, showRawTools);
    const _hasOptimistic = !!box.querySelector('[data-optimistic-user="1"]');
    const _shouldRebuildMsgs = (_nextMsgSig !== lastMessagesSig) || (_hasOptimistic && visibleMessages.length > 0) || !box.childElementCount;
    if (_shouldRebuildMsgs) {
    lastMessagesSig = _nextMsgSig;
    box.innerHTML = '';

    if (!visibleMessages.length) {
      box.innerHTML = `
        <div class="hero">
          <div class="hero-icon">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
          </div>
          <div class="hero-badge"><span class="live-dot"></span>Prisma Studio ${escapeHtml(st.server_version || "v1.0.0-alpha")} · Live Hot-Reload</div>
          <h1>สวัสดีครับ พร้อมช่วยงานกับ <span style="color:var(--accent-2)">@${escapeHtml(st.active_profile || 'prisma')}</span></h1>
          <p>พิมพ์คำสั่ง วางภาพด้วย <b>Ctrl+V</b> หรือลากไฟล์มาวางได้เลย — เห็นทุกขั้นตอนแบบเรียลไทม์ แก้ตั้งค่าแล้วอัปเดตสดทันที</p>
          <div class="starter-grid">
            <button class="starter-card" onclick="useStarter('ช่วยแสดงโครงสร้างไฟล์และโฟลเดอร์ในโปรเจกต์นี้ให้หน่อย')">
              <span class="sc-icon"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg></span>
              <div><strong>สำรวจไฟล์ & โฟลเดอร์</strong><span>ดูโครงสร้างโปรเจกต์และ Mind-Map</span></div>
            </button>
            <button class="starter-card" onclick="useStarter('ช่วยเช็กสถานะระบบ โมเดล โควตา Token และ RAM ให้หน่อย')">
              <span class="sc-icon"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg></span>
              <div><strong>เช็กสถานะระบบ & โมเดล</strong><span>ดูโมเดล สกิล โควตา และ RAM</span></div>
            </button>
            <button class="starter-card" onclick="useStarter('ช่วยค้นหาจุดที่น่าจะมีบัคหรือควรปรับปรุงในโค้ดนี้ให้หน่อย')">
              <span class="sc-icon"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg></span>
              <div><strong>ตรวจหาบัคในโค้ด</strong><span>วิเคราะห์เชิงลึกพร้อมแนะนำจุดแก้</span></div>
            </button>
            <button class="starter-card" onclick="useStarter('ช่วยวางแผนงานและแตก Todo เพื่อเพิ่มฟีเจอร์ใหม่ให้หน่อย')">
              <span class="sc-icon"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg></span>
              <div><strong>วางแผนงาน & Todo</strong><span>แตกงานเป็นขั้นตอนพร้อมรันอัตโนมัติ</span></div>
            </button>
          </div>
          <button type="button" class="prisma-hero-onboard-btn" onclick="window.PrismaUX && window.PrismaUX.openOnboardingWizard(true)"><i class="ri-sparkling-2-line"></i> ตั้งค่าด่วน 3 ขั้น</button>
        </div>`;
    } else {
      const lastAssistantMsg = [...visibleMessages].reverse().find(x => x && x.role === 'assistant' && x.content);
      for (const m of visibleMessages) {
        const role = m.role || 'assistant';
        const row = document.createElement('div'); row.className = 'msg-row ' + role;
        const av = document.createElement('div'); av.className = 'msg-av';
        av.textContent = role === 'user' ? 'U' : (role === 'tool' ? 'T' : '◈');
        row.appendChild(av);

        const card = document.createElement('div'); card.className = 'msg-card';
        const mHead = document.createElement('div'); mHead.className = 'msg-head';
        const botPid = st.active_profile || 'prisma';
        const activeSess = (typeof allSessionsCache !== 'undefined' && Array.isArray(allSessionsCache))
          ? (allSessionsCache.find(x => x && x.id === st.session_id) || {}) : {};
        const actCh = String(activeSess.channel || '').toLowerCase();
        const isAiBgRoom = (actCh === 'voice_job' || actCh === 'background' || actCh === 'ai_background' || /^\s*🎙️?/u.test(String(activeSess.title || '')));
        const senderLabel = role === 'user'
          ? (isAiBgRoom ? (botPid + ' voice') : 'คุณ')
          : (role === 'tool' ? ('Tool: ' + (m.name || 'output')) : (isAiBgRoom ? ('@' + botPid + ' backend') : ('@' + botPid)));
        const rawTs = m.ts || m.timestamp || m.created_at || '';
        const tsStr = formatMsgTime(rawTs);
        const fullTs = rawTs ? new Date(rawTs).toLocaleString((window.PrismaI18n && window.PrismaI18n.locale) || 'en-US', { dateStyle: 'medium', timeStyle: 'medium' }) : '';
        const timeHtml = tsStr ? `<span class="msg-time" title="${escapeHtml(fullTs)}">${escapeHtml(tsStr)}</span>` : '';
        if (role === 'user') {
          mHead.className = 'msg-head msg-head-user';
          const uIcon = isAiBgRoom ? '<i class="ri-robot-2-line"></i>' : '<i class="ri-user-3-fill"></i>';
          mHead.innerHTML = timeHtml + `<span class="msg-sender-wrap"><span class="msg-sender">${escapeHtml(senderLabel)}</span><span class="msg-head-av msg-head-av-user">${uIcon}</span></span>`;
        } else if (role === 'tool') {
          mHead.innerHTML = `<span class="msg-sender-wrap"><span class="msg-head-av msg-head-av-tool"><i class="ri-tools-line"></i></span><span class="msg-sender">${escapeHtml(senderLabel)}</span></span>` + timeHtml;
        } else {
          const avInner = typeof renderProfileAvatarInner === 'function' ? renderProfileAvatarInner(botPid) : escapeHtml(botPid.slice(0,2).toUpperCase());
          const avBg = typeof getProfileAvatarBg === 'function' ? getProfileAvatarBg(botPid) : '';
          const avStyle = avBg ? ` style="background:${escapeHtml(avBg)}"` : '';
          mHead.innerHTML = `<span class="msg-sender-wrap"><span class="msg-head-av msg-head-av-bot"${avStyle}>${avInner}</span><span class="msg-sender">${escapeHtml(senderLabel)}</span></span>` + timeHtml;
        }
        card.appendChild(mHead);
        {
          const _resolveAttUrl = (x) => {
            if (!x) return '';
            const rawUrl = String(x.preview_url || x.url || '').trim();
            if (rawUrl) {
              const mUp = rawUrl.match(/workspace_memory\/uploads\/(.+)$/i);
              return mUp ? ('/api/uploads/' + mUp[1]) : rawUrl;
            }
            const pStr = String(x.path || '').trim();
            if (pStr) {
              const mUp = pStr.match(/workspace_memory\/uploads\/(.+)$/i);
              if (mUp) return '/api/uploads/' + mUp[1];
            }
            if (x.content_base64) {
              const b = String(x.content_base64);
              return b.startsWith('data:') ? b : `data:${x.mime_type || 'image/png'};base64,${b}`;
            }
            if (x.data) {
              const d = String(x.data);
              return d.startsWith('data:') ? d : `data:${x.mime_type || 'image/png'};base64,${d}`;
            }
            return '';
          };
          const isImgAtt = (x) => !!(x && (x.is_image || /^image\//i.test(x.mime_type || '') || /\.(png|jpe?g|webp|gif|bmp)$/i.test(x.name || x.preview_url || x.url || x.path || '')));
          const attList = Array.isArray(m.attachments) ? m.attachments.map(a => ({ ...a, preview_url: _resolveAttUrl(a) })) : [];
          // Fallback-harvest inline m.images if attachments list has no images (e.g. restored history)
          if (Array.isArray(m.images) && m.images.length && !attList.some(isImgAtt)) {
            m.images.forEach((im, idx) => {
              const u = _resolveAttUrl(im);
              if (u) attList.push({ name: im.name || `image_${idx + 1}.png`, preview_url: u, is_image: true, mime_type: im.mime_type || 'image/png' });
            });
          }
          // Auto-detect uploaded/Telegram image paths embedded in text if m.attachments wasn't attached
          const seenUrls = new Set(attList.map(x => x.preview_url || ''));
          const rawTxt = String(m.content || '');
          const upRe = /workspace_memory\/uploads\/([^\s)\]]+\.(?:png|jpe?g|webp|gif))/gi;
          let um;
          while ((um = upRe.exec(rawTxt)) !== null) {
            const pUrl = '/api/uploads/' + um[1];
            if (!seenUrls.has(pUrl)) {
              seenUrls.add(pUrl);
              attList.push({ name: um[1].split('/').pop(), preview_url: pUrl, is_image: true, mime_type: 'image/jpeg' });
            }
          }
          if (attList.length) {
            const thumbs = document.createElement('div'); thumbs.className = 'msg-thumbs';
            const msgImgs = attList.filter(x => isImgAtt(x) && x.preview_url).map(x => ({ name: x.name, url: x.preview_url, mime: x.mime_type || 'image/png' }));
            for (const att of attList) {
              if (isImgAtt(att) && att.preview_url) {
                const img = document.createElement('img');
                img.className = 'msg-thumb';
                img.style.cursor = 'zoom-in';
                img.src = att.preview_url;
                img.alt = att.name || 'image';
                img.loading = 'lazy';
                const imgIdx = msgImgs.findIndex(x => x.url === att.preview_url);
                img.onclick = () => openImageGallery(msgImgs, Math.max(0, imgIdx), false);
                thumbs.appendChild(img);
              } else if (att.preview_url) {
                const chip = document.createElement('button'); chip.className = 'file-chip'; chip.textContent = att.name;
                chip.onclick = () => openPreview(att.name, att.preview_url, att.mime_type, att.text_excerpt);
                thumbs.appendChild(chip);
              }
            }
            card.appendChild(thumbs);
          }
        }

        // Inline collapsible Tool Call Cards!
        if (role === 'assistant' && Array.isArray(m._tool_traces) && m._tool_traces.length) {
          const traceBox = document.createElement('div');
          traceBox.innerHTML = renderToolTracesHtml(m._tool_traces);
          card.appendChild(traceBox);
        }

        const body = document.createElement('div'); body.className = 'msg-body';
        body.innerHTML = role === 'tool' ? escapeHtml(m.content || '') : renderMarkdown(m.content || JSON.stringify(m.tool_calls || ''));
        if (role === 'assistant' && window.PrismaUX && typeof window.PrismaUX.enhanceCodeBlocks === 'function') window.PrismaUX.enhanceCodeBlocks(body);
        card.appendChild(body);

        if (m.content && role !== 'tool') {
          const foot = document.createElement('div'); foot.className = 'msg-foot';
          const cp = document.createElement('button'); cp.className = 'btn btn-ghost btn-xs'; cp.innerHTML = '<i class="ri-file-copy-line"></i> คัดลอก';
          cp.onclick = () => copyText(m.content, 'คัดลอกข้อความแล้ว');
          foot.appendChild(cp);
          const tts = document.createElement('button'); tts.className = 'btn btn-ghost btn-xs'; tts.innerHTML = _TTS_PLAY_HTML;
          tts.onclick = () => speakText(m.content, tts);
          foot.appendChild(tts);
          if (role === 'user') {
            const ed = document.createElement('button');
            ed.className = 'btn btn-ghost btn-xs';
            ed.setAttribute('aria-label', 'แก้ไขและส่งใหม่');
            ed.innerHTML = '<i class="ri-edit-line"></i> แก้ไข';
            ed.onclick = () => window.PrismaUX && window.PrismaUX.editMessageInComposer(m.content);
            foot.appendChild(ed);
          }
          if (role === 'assistant') {
            const rawIdx = (st.messages || []).indexOf(m);
            card.setAttribute('data-msg-idx', String(rawIdx));
            if (m === lastAssistantMsg) {
              const rg = document.createElement('button');
              rg.className = 'btn btn-ghost btn-xs';
              rg.setAttribute('aria-label', 'สร้างคำตอบใหม่');
              rg.innerHTML = '<i class="ri-refresh-line"></i> ตอบใหม่';
              rg.onclick = () => window.PrismaUX && window.PrismaUX.regenerateLastAssistantReply();
              foot.appendChild(rg);
            }
          }
          card.appendChild(foot);
          if (role === 'assistant' && m === lastAssistantMsg && !(st.execution && st.execution.is_running) && window.PrismaUX && typeof window.PrismaUX.renderFollowUpChips === 'function') {
            window.PrismaUX.renderFollowUpChips(card);
          }
        }
        row.appendChild(card);
        box.appendChild(row);
      }
      scrollChatToBottom(true);
    }
    }
    if (typeof updateRunningSessionsUI === 'function') updateRunningSessionsUI(st.running_sessions || []);
    if (typeof updatePrismaTabTitle === 'function') updatePrismaTabTitle();
    if (typeof window.maybeShowPrismaOnboarding === 'function') window.maybeShowPrismaOnboarding(st);
    if (st.execution && (st.execution.is_running || st.execution.is_paused || st.execution.pending_approval)) {
      renderPrismaThinkingBubble(st.execution);
    }

    renderQueue(st.queue);

    const ckpts = st.checkpoints || [];
    document.getElementById('checkpointsFeed').innerHTML = ckpts.length
      ? ckpts.map(c => `
          <div class="q-item">
            <div class="row" style="justify-content:space-between;font-size:11.5px">
              <b>${escapeHtml(c.label)}</b>
              <span class="mini-tag">${c.file_count} files</span>
            </div>
            <div style="font-size:10.5px;color:var(--text-3);font-family:var(--font-mono)">${escapeHtml(c.id)} · ${escapeHtml((c.created_at||'').slice(11,19))}</div>
            <button class="btn btn-danger btn-xs" onclick="rollbackCkpt('${c.id}')"><i class="ri-history-line"></i> Rollback กลับจุดนี้</button>
          </div>`).join('')
      : '<div style="color:var(--text-3);font-size:12px;text-align:center;padding:18px">ยังไม่มี Checkpoint — ระบบจะสร้างอัตโนมัติก่อนแก้โค้ด หรือกดสร้างเองด้านบน</div>';

    document.getElementById('eventsFeed').innerHTML = (st.events || []).slice(-16).map(e =>
      `<div style="padding:7px 10px;background:var(--surface-solid);border:1px solid var(--border);border-radius:9px"><span class="badge in_review">${escapeHtml(e.type)}</span> <span style="color:var(--text-2)">${escapeHtml(e.message)}</span></div>`
    ).join('') || '<div style="color:var(--text-3);text-align:center;padding:16px">ยังไม่มี Log</div>';

    const kg = st.knowledge_graph || [];
    document.getElementById('kgFeed').innerHTML = kg.length
      ? '<div style="font-size:11px;font-weight:700;color:var(--accent-2);margin-top:4px">L3 Knowledge Graph (' + kg.length + ' nodes)</div>' +
        kg.slice(0, 6).map(n => `<div style="padding:7px 9px;background:var(--surface-solid);border:1px solid var(--border);border-radius:9px"><span class="badge ok">${escapeHtml(n.kind)}</span> <b>${escapeHtml(n.entity)}</b><div style="color:var(--text-2);font-size:11.5px;margin-top:2px">${escapeHtml(n.content)}</div></div>`).join('')
      : '';

    document.getElementById('diffsFeed').innerHTML = (st.diffs || []).slice(-6).map(d =>
      renderUnifiedDiffHtml(d.diff, 'Diff: ' + d.path)
    ).join('');

    document.getElementById('roadmapPre').textContent = st.roadmap || '(ยังไม่มี roadmap.md)';
    const tasks = (st.todo && st.todo.tasks) || [];
    const doneCnt = tasks.filter(t => t.status === 'done').length;
    document.getElementById('todoProgress').textContent = `${doneCnt}/${tasks.length} done`;
    document.getElementById('todoTable').innerHTML = tasks.length
      ? `<table><tr><th>ID</th><th>Title</th><th>Status</th><th>Deps</th><th>Retries</th><th>Notes</th></tr>` +
        tasks.map(t => `<tr><td><b>${t.id}</b></td><td>${escapeHtml(t.title)}</td><td><span class="badge ${t.status}">${t.status}</span></td><td>${(t.depends_on||[]).join(', ')||'-'}</td><td>${t.retry_count}</td><td style="color:var(--text-2)">${escapeHtml(t.notes||'')}</td></tr>`).join('') + `</table>`
      : '<div style="color:var(--text-3)">ยังไม่มีรายการงาน — พิมพ์โจทย์ด้านบนแล้วกด สร้างแผน (/plan)</div>';
  } catch (err) {
    toast(err.message, 'err');
  }
}

/* --- LIVE EXECUTION STEPPER + PAUSE / RESUME / BREAK + MID-RUN STEERING --- */

let execBarExpanded = false;
let lastExecSnapshot = null;

