
window._lastUiCmdSeq = window._lastUiCmdSeq || 0;
function _isForbiddenUiFieldKey(key) {
  const s = String(key || '').toLowerCase().replace(/[-\s#\.]/g, '_');
  return (
    s.includes('btnresetprofcfg') ||
    s.includes('resetprofiledefaults') ||
    (s.includes('factory') && s.includes('reset')) ||
    (s.includes('restore') && (s.includes('default') || s.includes('factory'))) ||
    s.includes('delete_') ||
    s.includes('wipe_') ||
    s.includes('purge_')
  );
}
function _findUiElement(key) {
  const k = String(key || '').trim();
  if (!k) return null;
  if (k.startsWith('#') || k.startsWith('.') || k.startsWith('[')) {
    try { return document.querySelector(k); } catch (_) { return null; }
  }
  return document.getElementById(k) || document.querySelector(`[name="${k}"],[data-field="${k}"]`);
}
function _revealElementContainer(el, profileId) {
  if (!el) return;
  let cur = el;
  while (cur) {
    if (cur.tagName === 'DETAILS') cur.open = true;
    cur = cur.parentElement;
  }
  const smPane = el.closest('[id^="sm-pane-"]');
  if (smPane && typeof openSettingsModal === 'function') {
    const paneName = smPane.id.replace('sm-pane-', '');
    openSettingsModal(paneName);
  }
  if (el.closest('#prismaVoiceModal') && typeof openPrismaVoiceMode === 'function') {
    openPrismaVoiceMode();
    if (el.closest('#voiceQuickSettings')) {
      const qs = document.getElementById('voiceQuickSettings');
      if (qs) qs.classList.add('open');
    }
    if (el.closest('#voiceVisualPanel') && typeof switchVoiceStageMode === 'function') {
      switchVoiceStageMode('present');
    }
  }
  if (el.closest('#chatWallpaperModal') && typeof openChatWallpaperModal === 'function') openChatWallpaperModal();
  if (el.closest('#prismaAvatarModal') && typeof openAvatarModal === 'function') openAvatarModal(profileId || 'prisma');
  if (el.closest('#prismaRoomsModal') && typeof openGroupRoomsModal === 'function') openGroupRoomsModal();
  if (el.closest('#topGlobalSearchModal') && typeof openTopGlobalSearch === 'function') openTopGlobalSearch();
  if (el.closest('#prismaCmdPalette') && typeof openCmdPalette === 'function') openCmdPalette();
  if (el.closest('#prismaOnboardingOverlay') && typeof openPrismaOnboardingWizard === 'function') openPrismaOnboardingWizard(true);
  const stagePane = el.closest('#prismaStageBoard');
  if (stagePane) {
    if (!stagePane.classList.contains('open') && typeof togglePrisma3DMap === 'function') togglePrisma3DMap();
    let tabKey = 'map';
    if (el.closest('#prismaModel3DPane')) tabKey = 'model3d';
    else if (el.closest('#prismaPresentPane')) tabKey = 'present';
    else if (el.closest('#prismaActivityPane')) tabKey = 'activity';
    const tabBtn = document.querySelector(`.stage-mode-tab[data-stage="${tabKey}"]`);
    if (tabBtn) tabBtn.click();
  }
  const drawerPane = el.closest('#rightDrawer .drawer-pane, [id^="drawer-"]');
  if (drawerPane) {
    const d = document.getElementById('rightDrawer');
    if (d && !d.classList.contains('open') && typeof toggleDrawer === 'function') toggleDrawer();
    const dKey = drawerPane.id.replace('drawer-', '');
    if (typeof switchDrawer === 'function') switchDrawer(dKey);
  }
  if (el.closest('#moreMenuPop')) {
    const mm = document.getElementById('moreMenuPop');
    if (mm && !mm.classList.contains('open')) mm.classList.add('open');
  }
  if (el.closest('#prismaNotifyPop') && typeof togglePrismaNotifyPop === 'function') togglePrismaNotifyPop(null, true);
  if (el.closest('#runningJobsPop') && typeof toggleRunningJobsPop === 'function') toggleRunningJobsPop(null, true);
  const mainTab = el.closest('#tab-skills, #tab-plan, #tab-logs');
  if (mainTab && typeof switchTab === 'function') {
    switchTab(mainTab.id.replace('tab-', ''));
    const skDrawer = el.closest('#skillCreateDrawer, #skillImportDrawer, #skillCopyDrawer');
    if (skDrawer) skDrawer.style.display = 'block';
  }
}
function _selectSmartOption(sel, rawVal) {
  const target = String(rawVal ?? '').trim();
  const low = target.toLowerCase();
  const opts = Array.from(sel.options || []);
  let match = opts.find(o => o.value === target);
  if (!match) match = opts.find(o => o.value.toLowerCase() === low);
  if (!match) match = opts.find(o => (o.textContent || '').trim().toLowerCase() === low);
  if (!match && low) match = opts.find(o => (o.textContent || '').toLowerCase().includes(low) || o.value.toLowerCase().includes(low));
  if (match) sel.value = match.value;
  else sel.value = target;
  if (typeof syncPrismaSelect === 'function') syncPrismaSelect(sel);
}
function _applyUiFormFields(fields, profileId) {
  if (!fields || typeof fields !== 'object') return;
  let revealed = false;
  Object.entries(fields).forEach(([k, val]) => {
    if (_isForbiddenUiFieldKey(k)) return;
    const el = _findUiElement(k);
    if (!el) return;
    if (!revealed) {
      _revealElementContainer(el, profileId);
      revealed = true;
    } else {
      let cur = el;
      while (cur) {
        if (cur.tagName === 'DETAILS') cur.open = true;
        cur = cur.parentElement;
      }
    }
    if (el.tagName === 'INPUT' && el.type === 'checkbox') {
      el.checked = (val === true || String(val).toLowerCase() === 'true' || val === 1 || val === '1');
    } else if (el.tagName === 'INPUT' && el.type === 'radio') {
      const name = el.name;
      const targetRadio = name ? document.querySelector(`input[type="radio"][name="${name}"][value="${String(val)}"]`) : el;
      if (targetRadio) {
        targetRadio.checked = true;
        try { targetRadio.dispatchEvent(new Event('change', { bubbles: true })); } catch (_) {}
      }
    } else if (el.tagName === 'INPUT' && el.type === 'range') {
      let num = Number(val);
      if (!Number.isNaN(num)) {
        if (el.min !== '' && num < Number(el.min)) num = Number(el.min);
        if (el.max !== '' && num > Number(el.max)) num = Number(el.max);
        el.value = String(num);
      }
    } else if (el.tagName === 'SELECT') {
      _selectSmartOption(el, val);
    } else if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
      el.value = String(val ?? '');
    } else if (el.id === 'voiceVizStylePicker' && typeof setPrismaVoiceVizStyle === 'function') {
      setPrismaVoiceVizStyle(String(val ?? 'classic'));
    } else if ((el.tagName === 'BUTTON' || el.getAttribute('role') === 'button') && !_isForbiddenUiFieldKey(el.id || '')) {
      if (val === true || String(val).toLowerCase() === 'true' || val === 'click') {
        try { el.click(); } catch (_) {}
      }
    }
    try { el.dispatchEvent(new Event('input', { bubbles: true })); } catch (_) {}
    try { el.dispatchEvent(new Event('change', { bubbles: true })); } catch (_) {}
    try { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (_) {}
    el.classList.remove('prisma-ai-highlight');
    void el.offsetWidth;
    el.classList.add('prisma-ai-highlight');
    setTimeout(() => el.classList.remove('prisma-ai-highlight'), 3400);
  });
}
function _highlightUiSelector(selector) {
  if (!selector) return;
  setTimeout(() => {
    const el = document.querySelector(selector);
    if (!el) return;
    let cur = el;
    while (cur) {
      if (cur.tagName === 'DETAILS') cur.open = true;
      cur = cur.parentElement;
    }
    try { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (_) {}
    el.classList.remove('prisma-ai-highlight');
    void el.offsetWidth;
    el.classList.add('prisma-ai-highlight');
    setTimeout(() => el.classList.remove('prisma-ai-highlight'), 3400);
  }, 160);
}
function handlePrismaUiCommand(cmd) {
  if (!cmd || typeof cmd !== 'object') return;
  const type = String(cmd.type || '').trim();
  if (type === 'click_ui') {
    const sel = String(cmd.selector || '').trim();
    if (!sel || _isForbiddenUiFieldKey(sel)) return;
    const el = _findUiElement(sel);
    if (!el) return;
    _revealElementContainer(el, cmd.profile_id);
    setTimeout(() => {
      try { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (_) {}
      el.classList.remove('prisma-ai-highlight');
      void el.offsetWidth;
      el.classList.add('prisma-ai-highlight');
      setTimeout(() => el.classList.remove('prisma-ai-highlight'), 3400);
      try { el.click(); } catch (_) {}
    }, 180);
    return;
  }
  if (type === 'fill_ui') {
    if (cmd.pane) {
      handlePrismaUiCommand({ ...cmd, type: 'open_ui' });
      return;
    }
    _applyUiFormFields(cmd.fields, cmd.profile_id);
    return;
  }
  if (type === 'open_ui') {
    const target = String(cmd.target || '').toLowerCase();
    const pane = String(cmd.pane || 'models');
    if (pane === 'auto' && cmd.selector) {
      const el = document.querySelector(cmd.selector);
      if (el) _revealElementContainer(el, cmd.profile_id);
    } else if (pane === 'wallpaper' || target === 'wallpaper') {
      if (typeof openChatWallpaperModal === 'function') openChatWallpaperModal();
    } else if (pane === 'voice_quick_settings' || target === 'voice_quick_settings') {
      if (typeof openPrismaVoiceMode === 'function') openPrismaVoiceMode();
      setTimeout(() => {
        const qs = document.getElementById('voiceQuickSettings');
        if (qs) qs.classList.add('open');
      }, 120);
    } else if (pane === 'app_chat') {
      if (typeof closeSettingsModal === 'function') closeSettingsModal(true);
      if (typeof switchTab === 'function') switchTab('chat', document.getElementById('navBtnChat'));
    } else if (pane === 'app_voice_mode') {
      if (typeof openPrismaVoiceMode === 'function') openPrismaVoiceMode();
    } else if (pane === 'app_voice_present') {
      if (typeof openPrismaVoiceMode === 'function') openPrismaVoiceMode();
      setTimeout(() => { if (typeof switchVoiceStageMode === 'function') switchVoiceStageMode('present'); }, 120);
    } else if (pane === 'app_avatar_modal') {
      if (typeof openAvatarModal === 'function') openAvatarModal(cmd.profile_id || 'prisma');
    } else if (pane === 'app_rooms') {
      if (typeof openGroupRoomsModal === 'function') openGroupRoomsModal();
    } else if (pane === 'app_global_search') {
      if (typeof openTopGlobalSearch === 'function') openTopGlobalSearch();
    } else if (pane === 'app_cmd_palette') {
      if (typeof openCmdPalette === 'function') openCmdPalette();
    } else if (pane === 'app_onboarding') {
      if (typeof openPrismaOnboardingWizard === 'function') openPrismaOnboardingWizard(true);
    } else if (pane === 'app_cron_creator') {
      if (typeof openSettingsModal === 'function') openSettingsModal('notifications');
      setTimeout(() => { if (typeof openCronCreatorInProfiles === 'function') openCronCreatorInProfiles(); }, 160);
    } else if (pane === 'app_live_exec') {
      const bar = document.getElementById('liveExecBar');
      if (bar) bar.classList.remove('collapsed');
    } else if (pane.startsWith('app_stage_')) {
      const sb = document.getElementById('prismaStageBoard');
      if (sb && !sb.classList.contains('open') && typeof togglePrisma3DMap === 'function') togglePrisma3DMap();
      let tabKey = 'map';
      if (pane === 'app_stage_3d_model') tabKey = 'model3d';
      else if (pane === 'app_stage_present') tabKey = 'present';
      else if (pane === 'app_stage_activity') tabKey = 'activity';
      const tabBtn = document.querySelector(`.stage-mode-tab[data-stage="${tabKey}"]`);
      if (tabBtn) tabBtn.click();
    } else if (pane.startsWith('app_drawer_')) {
      const d = document.getElementById('rightDrawer');
      if (d && !d.classList.contains('open') && typeof toggleDrawer === 'function') toggleDrawer();
      const dKey = pane.replace('app_drawer_', '');
      if (typeof switchDrawer === 'function') switchDrawer(dKey);
    } else if (pane === 'app_noti_pop') {
      if (typeof togglePrismaNotifyPop === 'function') togglePrismaNotifyPop(null, true);
    } else if (pane === 'app_running_jobs') {
      if (typeof toggleRunningJobsPop === 'function') toggleRunningJobsPop(null, true);
    } else if (pane === 'app_more_menu') {
      const mm = document.getElementById('moreMenuPop');
      if (mm) mm.classList.add('open');
    } else if (pane === 'app_voice_new_menu') {
      if (typeof openPrismaVoiceMode === 'function') openPrismaVoiceMode();
      setTimeout(() => {
        const vm = document.getElementById('voiceNewMenuPop');
        if (vm) vm.classList.add('open');
      }, 140);
    } else if (pane === 'app_model3d_more') {
      const sb = document.getElementById('prismaStageBoard');
      if (sb && !sb.classList.contains('open') && typeof togglePrisma3DMap === 'function') togglePrisma3DMap();
      const tabBtn = document.querySelector('.stage-mode-tab[data-stage="model3d"]');
      if (tabBtn) tabBtn.click();
      setTimeout(() => {
        const m3 = document.getElementById('model3dMorePop');
        if (m3) m3.classList.add('open');
      }, 140);
    } else if (pane === 'app_skill_create' || pane === 'app_skill_import' || pane === 'app_skill_copy') {
      if (typeof switchTab === 'function') switchTab('skills');
      const dId = pane === 'app_skill_create' ? 'skillCreateDrawer' : (pane === 'app_skill_import' ? 'skillImportDrawer' : 'skillCopyDrawer');
      setTimeout(() => {
        const sd = document.getElementById(dId);
        if (sd) sd.style.display = 'block';
      }, 120);
    } else if (pane === 'app_skills' || pane === 'app_plan' || pane === 'app_logs') {
      const tName = pane.replace('app_', '');
      if (typeof switchTab === 'function') switchTab(tName);
    } else if (typeof openSettingsModal === 'function') {
      openSettingsModal(pane);
      if (cmd.profile_id) {
        const scSel = document.getElementById('cfgScopeProfile');
        if (scSel && [...scSel.options].some(o => o.value === cmd.profile_id)) {
          scSel.value = cmd.profile_id;
          scSel.dataset.userPicked = '1';
          if (typeof syncPrismaSelect === 'function') syncPrismaSelect(scSel);
          if (typeof onCfgScopeChange === 'function') onCfgScopeChange();
        }
      }
    }
    _highlightUiSelector(cmd.selector);
    if (cmd.fields && typeof cmd.fields === 'object') {
      setTimeout(() => _applyUiFormFields(cmd.fields, cmd.profile_id), 240);
    }
    return;
  }
  if (type === 'set_wallpaper' && cmd.config) {
    const pid = cmd.profile_id || (lastStateCache && lastStateCache.active_profile) || 'prisma';
    try { localStorage.setItem('prisma_chat_bg_' + pid, JSON.stringify(cmd.config)); } catch (_) {}
    if (typeof applyProfileChatWallpaper === 'function') applyProfileChatWallpaper(pid);
    return;
  }
  if (type === 'set_ui') {
    if (cmd.theme === 'dark' || cmd.theme === 'light') {
      document.documentElement.setAttribute('data-theme', cmd.theme);
      try { localStorage.setItem('prisma_theme', cmd.theme); } catch (_) {}
      if (typeof syncThemeButton === 'function') syncThemeButton();
    }
    if (cmd.lang && typeof setPrismaLang === 'function') {
      setPrismaLang(cmd.lang);
    }
    if (typeof cmd.dev_mode === 'boolean') {
      try { localStorage.setItem('prisma_settings_adv', cmd.dev_mode ? '1' : '0'); } catch (_) {}
      const t1 = document.getElementById('smAdvModeToggle');
      const t2 = document.getElementById('chkUpdateDevMode');
      if (t1) t1.checked = cmd.dev_mode;
      if (t2) t2.checked = cmd.dev_mode;
      if (typeof toggleSettingsAdvMode === 'function') toggleSettingsAdvMode(cmd.dev_mode);
    }
    if (cmd.visualizer_style && typeof setPrismaVoiceVizStyle === 'function') {
      setPrismaVoiceVizStyle(cmd.visualizer_style);
    }
    if (typeof cmd.speaker_boost === 'boolean') {
      try { localStorage.setItem('prisma_voice_speaker_boost', cmd.speaker_boost ? '1' : '0'); } catch (_) {}
    }
    if (typeof cmd.raw_mic === 'boolean') {
      try { localStorage.setItem('prisma_voice_raw_mic', cmd.raw_mic ? '1' : '0'); } catch (_) {}
    }
    if (typeof cmd.webrtc_aec3 === 'boolean') {
      try { localStorage.setItem('prisma_voice_webrtc_aec3', cmd.webrtc_aec3 ? '1' : '0'); } catch (_) {}
    }
    return;
  }
  if (type === 'refresh_profiles') {
    if (typeof refreshState === 'function') refreshState();
    if (typeof loadProfiles === 'function') loadProfiles();
  }
}

/**
 * Prisma Chat Execution, Thinking Bubble, Composer & Session Actions View
 */
function _execTr(text) {
  const s = String(text || '');
  if (!s) return s;
  return (window.PrismaI18n && typeof window.PrismaI18n.tr === 'function') ? window.PrismaI18n.tr(s) : s;
}

function _setTextIfChanged(el, val) {
  if (el && el.textContent !== val) el.textContent = val;
}

function toggleExecBarExpand() {
  execBarExpanded = !execBarExpanded;
  const bar = document.getElementById('liveExecBar');
  const btn = document.getElementById('execToggleExpandBtn');
  if (bar) bar.classList.toggle('collapsed', !execBarExpanded);
  if (btn) {
    const iconHtml = execBarExpanded ? '<i class="ri-arrow-up-s-line"></i>' : '<i class="ri-arrow-down-s-line"></i>';
    if (btn.innerHTML !== iconHtml) btn.innerHTML = iconHtml;
    const tip = _execTr(execBarExpanded ? 'ย่อรายละเอียด' : 'ขยายรายละเอียด');
    if (btn.title !== tip) btn.title = tip;
  }
}

function describePrismaTool(toolName, argsPreview) {
  const n = (toolName || '').trim().toLowerCase();
  const map = {
    web_search: 'กำลังค้นหาข้อมูลล่าสุดจากอินเทอร์เน็ต',
    web_fetch: 'กำลังเปิดอ่านเนื้อหาหน้าเว็บ',
    list_directory: 'กำลังสำรวจรายชื่อไฟล์และโฟลเดอร์',
    find_files: 'กำลังค้นหาไฟล์ที่เกี่ยวข้อง',
    search_code: 'กำลังค้นหาและตรวจสอบโค้ดในโปรเจกต์',
    get_repo_map: 'กำลังวิเคราะห์โครงสร้างไฟล์ทั้งหมด',
    read_file_range: 'กำลังเปิดอ่านโค้ดในไฟล์',
    patch_file: 'กำลังแก้ไขไฟล์โค้ดอย่างระมัดระวัง',
    create_file: 'กำลังสร้างไฟล์ใหม่',
    import_file: 'กำลังนำเข้าไฟล์จากเครื่อง',
    move_or_copy_path: 'กำลังย้าย/คัดลอกไฟล์',
    delete_path: 'กำลังลบไฟล์ที่ระบุ',
    run_shell: 'กำลังรันคำสั่ง Terminal / ตรวจสอบผล',
    talk_to_agent: 'กำลังประสานงานพูดคุยกับอีกโปรไฟล์หนึ่ง',
    list_agents: 'กำลังตรวจสอบรายชื่อโปรไฟล์ทั้งหมด',
    manage_cron: 'กำลังจัดการตารางเวลา AI Cron Job',
    manage_skill: 'กำลังจัดการสกิลของโปรไฟล์',
    load_skill: 'กำลังเปิดอ่านคู่มือสกิลเฉพาะทาง',
    manage_memory: 'กำลังค้นหาและอัปเดตความจำ',
    query_knowledge_graph: 'กำลังค้นหาข้อมูลใน Knowledge Graph',
    manage_config: 'กำลังอ่าน/ปรับปรุงการตั้งค่าระบบ',
    switch_model: 'กำลังสลับโมเดล AI',
    manage_profile: 'กำลังจัดการข้อมูลโปรไฟล์',
    read_system_logs: 'กำลังตรวจสอบบันทึกการทำงานของระบบ',
    create_checkpoint: 'กำลังสร้างจุดสำรองไฟล์ (Checkpoint)',
    rollback_checkpoint: 'กำลังย้อนกลับไฟล์จาก Checkpoint',
  };
  let base = _execTr(map[n] || (n ? `กำลังใช้เครื่องมือ ${n}` : 'กำลังประมวลผล'));
  if (argsPreview) {
    try {
      const obj = JSON.parse(argsPreview);
      const hint = obj.path || obj.file_path || obj.query || obj.q || obj.command || obj.target_agent || obj.name || obj.url || '';
      if (hint) base += `: ${String(hint).slice(0, 52)}`;
    } catch {}
  }
  return base;
}

function describePrismaPhase(ex) {
  if (!ex) return 'Prisma กำลังคิดวิเคราะห์...';
  if (ex.pending_approval) return 'กำลังรอคุณกดอนุมัติสิทธิ์เพื่อดำเนินการต่อ...';
  if (ex.is_paused) return 'พักการทำงานชั่วคราว (กด ทำต่อ ได้ทุกเมื่อ)';
  const actTools = Array.isArray(ex.active_tools) ? ex.active_tools : [];
  const runningTool = [...actTools].reverse().find(t => t.status === 'running') || actTools[actTools.length - 1];
  if (runningTool) return describePrismaTool(runningTool.name, runningTool.args_preview) + '...';
  const phaseMap = {
    thinking: 'Prisma กำลังคิดวิเคราะห์และวางลำดับคำตอบ...',
    calling_tools: 'กำลังเตรียมเรียกใช้เครื่องมือที่เกี่ยวข้อง...',
    observing: 'ได้รับผลลัพธ์แล้ว กำลังวิเคราะห์ข้อมูลต่อ...',
    processing_steer: 'กำลังอ่านข้อความเพิ่มเติมและประมวลผลรวม...',
    synthesizing: 'กำลังเรียบเรียงและสรุปคำตอบให้คุณ...',
  };
  return phaseMap[ex.state] || 'Prisma กำลังประมวลผล...';
}

function renderPrismaThinkingBubble(ex) {
  const box = document.getElementById('messages');
  if (!box) return;
  const active = !!(ex && (ex.is_running || ex.is_paused || ex.pending_approval));
  const sameRoom = !ex || !ex.session_id || !lastStateCache || !lastStateCache.session_id || ex.session_id === lastStateCache.session_id;
  let row = document.getElementById('thinkingRow');
  if (!active || !sameRoom) {
    if (row && !isSending) row.remove();
    return;
  }
  const hero = box.querySelector('.hero'); if (hero) hero.remove();
  const roleLabel = '@' + ((lastStateCache && lastStateCache.active_profile) || (ex && ex.profile_id) || 'prisma');
  const headline = _execTr(describePrismaPhase(ex));
  const elapsedSec = ex.elapsed_ms ? _execTr((ex.elapsed_ms / 1000).toFixed(1) + ' วิ') : '';

  // Build rich live activity lines from timeline & active_tools (ZERO '1/20' numbers!)
  const feedItems = [];
  const tl = Array.isArray(ex.timeline) ? ex.timeline : [];
  for (const ev of tl.slice(-8)) {
    if (ev.phase === 'running_tool' && ev.tool_name) {
      feedItems.push({ kind: 'run', text: _execTr(describePrismaTool(ev.tool_name, ev.detail)) });
    } else if (ev.phase === 'tool_done' && ev.tool_name) {
      const lbl = _execTr(describePrismaTool(ev.tool_name, '').replace(/^กำลัง/, ''));
      const ms = ev.elapsed_ms ? ` (${ev.elapsed_ms}ms)` : '';
      // Replace matching running item if last one was same tool
      if (feedItems.length && feedItems[feedItems.length - 1].kind === 'run') {
        feedItems[feedItems.length - 1] = { kind: ev.status === 'ok' ? 'ok' : 'err', text: `${lbl}${ms}` };
      } else {
        feedItems.push({ kind: ev.status === 'ok' ? 'ok' : 'err', text: `${lbl}${ms}` });
      }
    }
  }
  const recentFeed = feedItems.slice(-4);
  const feedHtml = recentFeed.length
    ? '<div class="prisma-think-feed">' + recentFeed.map(it => {
        if (it.kind === 'run') return `<div class="prisma-step-item active"><span class="prisma-step-dot"></span><span>${escapeHtml(it.text)}...</span></div>`;
        if (it.kind === 'ok') return `<div class="prisma-step-item"><span class="prisma-step-ok"><i class="ri-check-line"></i></span><span>${escapeHtml(it.text)}</span></div>`;
        return `<div class="prisma-step-item"><span class="prisma-step-err">!</span><span>${escapeHtml(it.text)}</span></div>`;
      }).join('') + '</div>'
    : '';

  const innerHtml = `
    <div class="msg-av">◈</div>
    <div class="msg-card prisma-think-card">
      <div class="msg-head">
        <span class="msg-sender">${escapeHtml(roleLabel)} · Prisma</span>
        <span class="msg-time">${escapeHtml(elapsedSec || _execTr('กำลังทำงาน'))}</span>
      </div>
      <div class="prisma-think-head">
        <span class="prisma-eq" aria-hidden="true"><span></span><span></span><span></span><span></span></span>
        <span class="prisma-shimmer">${escapeHtml(headline)}</span>
      </div>
      ${feedHtml}
    </div>`;

  const structSig = roleLabel + '|' + headline + '|' + feedHtml;
  if (!row) {
    row = document.createElement('div');
    row.id = 'thinkingRow';
    row.className = 'msg-row assistant';
    row._structSig = structSig;
    row.innerHTML = innerHtml;
    box.appendChild(row);
    scrollChatToBottom(false);
  } else {
    if (row._structSig !== structSig) {
      row._structSig = structSig;
      row.innerHTML = innerHtml;
      scrollChatToBottom(false);
    } else {
      const tEl = row.querySelector('.msg-time');
      const nextTime = elapsedSec || _execTr('กำลังทำงาน');
      if (tEl && tEl.textContent !== nextTime) tEl.textContent = nextTime;
    }
    // Keep thinking bubble pinned at the very bottom of chat messages without re-creating DOM
    if (box.lastElementChild !== row) box.appendChild(row);
  }
}

function _maybeAutoSpeakAfterChat() {
  if (typeof prismaLiveEngine !== 'undefined' && prismaLiveEngine.connected) return;
  if (!lastStateCache || !Array.isArray(lastStateCache.messages)) return;
  const msgs = lastStateCache.messages;
  let lastAsst = null;
  let lastIdx = -1;
  for (let i = msgs.length - 1; i >= 0; i--) {
    if (msgs[i] && msgs[i].role === 'assistant' && msgs[i].content) {
      lastAsst = msgs[i];
      lastIdx = i;
      break;
    }
  }
  const inHybridVoice = (typeof prismaVoice !== 'undefined' && prismaVoice.open)
    && (typeof prismaLiveEngine === 'undefined' || !prismaLiveEngine.connected);
  if (inHybridVoice && typeof renderVoiceOverlayMessages === 'function') {
    renderVoiceOverlayMessages(true);
  }
  if (!lastAsst) {
    if (inHybridVoice) {
      window._hybridWaitingReply = false;
      prismaVoice.mode = prismaVoice.micOn ? 'listening' : 'idle';
      if (prismaVoice.micOn && typeof startHandsFreeListening === 'function') startHandsFreeListening();
    }
    return;
  }
  const msgKey = (lastStateCache.session_id || '') + '|' + lastIdx + '|' + String(lastAsst.content).slice(0, 80);
  if (inHybridVoice) {
    const shouldSpeak = (typeof activeVoiceCfg === 'undefined' || activeVoiceCfg.auto_speak !== false);
    if (shouldSpeak && typeof speakHybridVoiceReply === 'function') {
      speakHybridVoiceReply(lastAsst.content, msgKey);
    } else {
      window._hybridWaitingReply = false;
      prismaVoice.mode = prismaVoice.micOn ? 'listening' : 'idle';
      if (prismaVoice.micOn && typeof startHandsFreeListening === 'function') startHandsFreeListening();
    }
    return;
  }
  const autoSpeakEl = document.getElementById('autoSpeak');
  if (autoSpeakEl && autoSpeakEl.checked && window._lastHybridSpokenKey !== msgKey) {
    window._lastHybridSpokenKey = msgKey;
    if (typeof speakText === 'function') speakText(lastAsst.content);
    return;
  }
  // v267+: Speak/chime notification ONLY when user is away from this tab/desktop (never interrupt active chat)
  const _lookingHere = !document.hidden && (typeof document.hasFocus !== 'function' || document.hasFocus());
  const _notiMode = (typeof getPrismaNotiMode === 'function') ? getPrismaNotiMode() : ((typeof _isPrismaNotiVoiceEnabled === 'function' && _isPrismaNotiVoiceEnabled()) ? 'ai' : 'chime');
  if (!_lookingHere && _notiMode !== 'off' && window._lastNotiSpokenKey !== msgKey) {
    window._lastNotiSpokenKey = msgKey;
    const roomTitle = (lastStateCache && lastStateCache.session_title) || 'Chat Room';
    const fullClean = (typeof cleanTextForTTS === 'function' ? cleanTextForTTS(lastAsst.content) : String(lastAsst.content || '')).replace(/\s+/g, ' ').trim();
    if (fullClean && typeof firePrismaNotification === 'function') {
      firePrismaNotification({
        title: `Prisma · ${roomTitle}`,
        body: fullClean.slice(0, 280),
        spokenBody: fullClean.slice(0, 1200),
        sessionId: (lastStateCache && lastStateCache.session_id) || '',
        kind: 'chat_done',
      });
    }
  }
}

function renderExecutionStatus(ex) {
  const bar = document.getElementById('liveExecBar');
  const shell = document.getElementById('composerShell');
  const sendBtn = document.getElementById('sendBtn');
  const input = document.getElementById('chatInput');
  const hdrDot = document.getElementById('hdrDot');

  // Handle Nuxt/Next-style Live Hot-Reload pushed via SSE
  if (typeof ex.ui_version === 'number' && lastUiVersion && ex.ui_version > lastUiVersion) {
    lastUiVersion = ex.ui_version;
    toast('Hot-Reload: Frontend updated — refreshing...', 'info');
    setTimeout(() => window.location.reload(), 450);
    return;
  }
  if (typeof ex.config_version === 'number' && lastConfigVersion && ex.config_version > lastConfigVersion) {
    lastConfigVersion = ex.config_version;
    if (ex.reload_event === 'backend_restarting') {
      if (!window._prismaBackendReloading) {
        window._prismaBackendReloading = true;
        toast('Hot-Reload: Backend updated — reloading server...', 'info');
        const _started = Date.now();
        const _pollReady = () => {
          if (Date.now() - _started > 18000) {
            window._prismaBackendReloading = false;
            window.location.reload();
            return;
          }
          fetch('/api/health', { cache: 'no-store' })
            .then(r => {
              if (r.ok && Date.now() - _started > 900) {
                window.location.reload();
              } else {
                setTimeout(_pollReady, 500);
              }
            })
            .catch(() => setTimeout(_pollReady, 500));
        };
        setTimeout(_pollReady, 700);
      }
      return;
    }
    if (ex.reload_event === 'chat_done' || ex.reload_event === 'sessions_updated' || ex.reload_event === 'voice_synced') {
      if (ex.reload_event === 'chat_done') {
        isSending = false;
        wasBackendRunning = false;
      }
      refreshState().then(() => {
        if (ex.reload_event === 'chat_done') {
          _maybeAutoSpeakAfterChat();
        } else if (ex.reload_event === 'voice_synced' && typeof prismaVoice !== 'undefined' && prismaVoice.open && typeof renderVoiceOverlayMessages === 'function') {
          renderVoiceOverlayMessages(false);
        }
      });
    } else if (ex.reload_event === 'state_updated' || ex.reload_event === 'stage_updated' || ex.reload_event === 'profiles_reloaded' || ex.reload_event === 'skills_reloaded' || ex.reload_event === 'cloud_update_available') {
      refreshState();
    } else if (ex.reload_event === 'ui_command') {
      refreshState();
      loadConfig();
    } else {
      toast('Hot-Reload: Configuration reloaded', 'ok');
      refreshState();
      loadConfig();
    }
  }
  if (ex.is_running) {
    if (!ex._synthetic) wasBackendRunning = true;
    isSending = true;
  } else if (wasBackendRunning && !ex.is_running && !ex.is_paused && !ex.pending_approval && (!sendStartedAt || Date.now() - sendStartedAt > 1200)) {
    wasBackendRunning = false;
    isSending = false;
    refreshState().then(() => {
      try {
        const msgs = (lastStateCache && lastStateCache.messages) || [];
        if (msgs.length && msgs[msgs.length - 1].role === 'user') {
          setTimeout(() => refreshState().then(() => _maybeAutoSpeakAfterChat()), 450);
        } else {
          _maybeAutoSpeakAfterChat();
        }
      } catch (_) {}
    });
  }
  if (typeof ex.config_version === 'number' && !lastConfigVersion) lastConfigVersion = ex.config_version;
  if (typeof ex.ui_version === 'number' && !lastUiVersion) lastUiVersion = ex.ui_version;

  if (ex.ui_command && typeof ex.ui_command.seq === 'number' && ex.ui_command.seq > (window._lastUiCmdSeq || 0)) {
    window._lastUiCmdSeq = ex.ui_command.seq;
    handlePrismaUiCommand(ex.ui_command);
  }
  // Always show/hide the prominent Approval Modal regardless of banner visibility
  syncApprovalModal(ex.pending_approval || null);

  lastExecSnapshot = ex;
  const active = isSending || ex.is_running || ex.is_paused || !!ex.pending_approval;
  const goChatBtn = document.getElementById('execGoChatBtn');
  if (goChatBtn) {
    const chatActive = document.getElementById('tab-chat') && document.getElementById('tab-chat').classList.contains('active');
    goChatBtn.style.display = (active && !chatActive) ? 'inline-flex' : 'none';
  }
  renderPrismaThinkingBubble(ex);
  execPaused = !!ex.is_paused;
  hdrDot.classList.toggle('busy', active);
  const _pDot = document.getElementById('profOnlineDot'); if (_pDot) _pDot.classList.toggle('busy', active);

  if (!active) {
    bar.classList.remove('show', 'paused');
    shell.classList.remove('steering-mode');
    sendBtn.className = 'btn btn-primary';
    if (typeof syncComposerActionBtn === 'function') {
      syncComposerActionBtn(true);
    } else {
      sendBtn.innerHTML = '<i class="ri-mic-line"></i>';
      sendBtn.title = 'เปิดโหมดคุยเสียง Prisma Voice';
    }
    const idlePh = _execTr((window.innerWidth <= 900) ? 'พิมพ์ข้อความ...' : 'สั่งงาน Agent... (Enter ส่งทันที · ระหว่าง AI ทำงานพิมพ์แทรกกลางคันได้ทันที · Ctrl+V วางรูปภาพ)');
    if (input.placeholder !== idlePh) input.placeholder = idlePh;
    return;
  }

  bar.classList.add('show');
  bar.classList.toggle('paused', execPaused);
  shell.classList.add('steering-mode');
  if (sendBtn.className !== 'btn btn-amber') sendBtn.className = 'btn btn-amber';
  const steerIcon = '<i class="ri-corner-down-right-line"></i>';
  if (sendBtn.innerHTML !== steerIcon) sendBtn.innerHTML = steerIcon;
  const steerTitle = _execTr((window.innerWidth <= 560) ? 'แทรกคำสั่ง (Enter)' : 'แทรกคำสั่งกลางคัน (กด Enter)');
  if (sendBtn.title !== steerTitle) sendBtn.title = steerTitle;
  const busyPh = _execTr((window.innerWidth <= 900) ? 'พิมพ์คำสั่งแทรกกลางคันได้เลย...' : 'AI กำลังทำงานอยู่ — พิมพ์ข้อมูล/คำสั่งแทรกที่นี่ แล้วกด Enter เพื่อให้ AI นำมาประมวลผลรวมก่อนตอบ Final!');
  if (input.placeholder !== busyPh) input.placeholder = busyPh;

  const stateLabels = {
    thinking: 'กำลังคิดและวางแผน',
    calling_tools: 'กำลังเรียกใช้เครื่องมือ',
    running_tool: 'กำลังรันเครื่องมือ',
    observing: 'กำลังวิเคราะห์ผลลัพธ์',
    processing_steer: 'กำลังนำคำสั่งแทรกมาประมวลผลรวม',
    awaiting_approval: 'รอผู้ใช้อนุมัติสิทธิ์ (Allow / Deny)',
    synthesizing: 'กำลังประกอบคำตอบสุดท้าย',
    paused: 'พักการทำงานชั่วคราว (Paused)',
    stopped: 'หยุดการทำงานแล้ว',
  };
  _setTextIfChanged(document.getElementById('execTitle'), _execTr(stateLabels[ex.state] || ('กำลังทำงาน (' + ex.state + ')')));
  const sb = document.getElementById('execStepBadge');
  const nextBadgeTxt = _execTr(ex.max_steps ? `ขั้นตอน ${ex.step || 1}/${ex.max_steps}` : `ขั้นตอน ${ex.step || 1} (ไม่จำกัดรอบ)`);
  _setTextIfChanged(sb, nextBadgeTxt);
  const nextBadgeCls = 'badge ' + (execPaused ? 'paused' : 'running');
  if (sb && sb.className !== nextBadgeCls) sb.className = nextBadgeCls;
  _setTextIfChanged(document.getElementById('execDetail'), _execTr(ex.detail || 'กำลังประมวลผล...'));

  const pauseBtn = document.getElementById('execPauseBtn');
  if (pauseBtn) {
    _setTextIfChanged(pauseBtn, _execTr(execPaused ? 'ทำต่อ (Resume)' : 'พัก (Pause)'));
    const nextPauseCls = execPaused ? 'btn btn-success btn-sm' : 'btn btn-secondary btn-sm';
    if (pauseBtn.className !== nextPauseCls) pauseBtn.className = nextPauseCls;
  }

  const apprBox = document.getElementById('execApprovalBox');
  if (ex.pending_approval && (ex.pending_approval.command || ex.pending_approval.target)) {
    apprBox.style.display = 'flex';
    const lblEl = document.getElementById('execApprovalLabel');
    _setTextIfChanged(lblEl, _execTr('' + (ex.pending_approval.detail || ('AI ขออนุมัติ' + (ex.pending_approval.kind_label || 'คำสั่ง Shell'))) + ':'));
    _setTextIfChanged(document.getElementById('execApprovalCmd'), ex.pending_approval.target || ex.pending_approval.command);
  } else {
    apprBox.style.display = 'none';
  }
  if (typeof ex.auto_approve_shell === 'boolean') {
    document.getElementById('autoApproveShell').checked = ex.auto_approve_shell;
  }

  // Natural friend-like follow-ups: keep UI clean with zero intrusive steering banners
  const pills = document.getElementById('execSteerPills');
  if (pills && pills.innerHTML) pills.innerHTML = '';

  // Render live timeline (only update DOM when content changes)
  const tl = document.getElementById('execTimeline');
  const items = (ex.timeline || []).slice(-12);
  const nextTlHtml = items.map(it =>
    `<div><span style="color:var(--accent-2)">[Step ${it.step}]</span> <b>${escapeHtml(_execTr(it.label))}</b> ${it.detail ? '<span style="color:var(--text-3)">· ' + escapeHtml(_execTr(it.detail)) + '</span>' : ''}</div>`
  ).join('') || `<div>${escapeHtml(_execTr('กำลังเริ่มต้น...'))}</div>`;
  if (tl && tl.innerHTML !== nextTlHtml) {
    tl.innerHTML = nextTlHtml;
    tl.scrollTop = tl.scrollHeight;
  }

  // #thinkingRow is cleanly managed by renderPrismaThinkingBubble(ex) above.
}

let execEventSource = null;
let sseReconnectTimer = null;
let lastConfigVersion = 0;
let lastUiVersion = 0;
let activeApprovalId = null;

