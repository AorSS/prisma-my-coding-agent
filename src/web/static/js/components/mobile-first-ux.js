/* Prisma v235 — Mobile-First Native UX Controller
 * 1. Real-time visualViewport keyboard height sync (--mobile-vh)
 * 2. Composer [+] Bottom Sheet with Tappable Handle Bar (.mcs-handle-btn) + Swipe-Down + Guaranteed Model List
 * 3. Native Mobile Settings Drill-Down (Category List <-> Detail View with Back Bar + Sticky Save Bar)
 * 4. Universal Click-Outside-to-Close for Voice New Menu, Voice Quick Settings, Session Kebab & More Popover
 */
(function (global) {
  'use strict';

  const MOBILE_BP = 860;
  function isMobile() {
    return global.innerWidth <= MOBILE_BP;
  }

  /* --- 1. VisualViewport Keyboard Sync --- */
  function initVisualViewportSync() {
    const syncVh = () => {
      if (!isMobile()) {
        document.documentElement.style.removeProperty('--mobile-vh');
        return;
      }
      const h = (global.visualViewport && global.visualViewport.height) || global.innerHeight;
      if (h && h > 220) {
        document.documentElement.style.setProperty('--mobile-vh', Math.round(h) + 'px');
      }
    };
    syncVh();
    global.addEventListener('resize', syncVh, { passive: true });
    if (global.visualViewport) {
      global.visualViewport.addEventListener('resize', syncVh, { passive: true });
      global.visualViewport.addEventListener('scroll', syncVh, { passive: true });
    }
  }

  /* --- 2. Unified Mobile Bottom Sheet Backdrop & Composer [+] Sheet --- */
  function ensureMobileSheetDom() {
    let bd = document.getElementById('mobileSheetBackdrop');
    if (!bd) {
      bd = document.createElement('div');
      bd.id = 'mobileSheetBackdrop';
      bd.onclick = () => closeAllMobileSheets();
      document.body.appendChild(bd);
    }
    let sh = document.getElementById('mobileComposerSheet');
    if (!sh) {
      sh = document.createElement('div');
      sh.id = 'mobileComposerSheet';
      sh.setAttribute('role', 'dialog');
      sh.setAttribute('aria-modal', 'true');
      sh.setAttribute('aria-label', 'เครื่องมือช่องพิมพ์');
      sh.innerHTML =
        '<button type="button" class="mcs-handle-btn" id="mcsHandleBtn" aria-label="ย่อ/ปิดหน้าต่าง"><span class="mcs-handle" aria-hidden="true"></span></button>' +
        '<div class="mcs-quick-grid">' +
          '<button type="button" class="mcs-tile" id="mcsBtnAttach"><i class="ri-attachment-2"></i><span>แนบไฟล์/รูป</span></button>' +
          '<button type="button" class="mcs-tile" id="mcsBtnRoomPrompt"><i class="ri-file-edit-line"></i><span data-i18n="room.project_prompt">Project Prompt (.md)</span></button>' +
          '<button type="button" class="mcs-tile" id="mcsBtnPolish"><i class="ri-sparkling-2-line"></i><span>ปรับ Prompt</span></button>' +
          '<button type="button" class="mcs-tile" id="mcsBtnStage"><i class="ri-stack-line"></i><span>บอร์ดงาน 3D</span></button>' +
        '</div>' +
        '<div>' +
          '<span class="mcs-section-lbl">โหมดการทำงานของ AI</span>' +
          '<div class="mcs-mode-pills" id="mcsModePills">' +
            '<button type="button" class="mcs-mode-pill" data-mode="chat">คุยทั่วไป</button>' +
            '<button type="button" class="mcs-mode-pill" data-mode="coding">เขียนโค้ด</button>' +
            '<button type="button" class="mcs-mode-pill" data-mode="plan">วิเคราะห์/วางแผน</button>' +
          '</div>' +
        '</div>' +
        '<div>' +
          '<span class="mcs-section-lbl">โมเดล AI ที่ใช้งานอยู่</span>' +
          '<select id="mcsModelSelect" class="mcs-model-select" aria-label="เลือกโมเดล AI"></select>' +
        '</div>';
      document.body.appendChild(sh);

      sh.querySelector('#mcsHandleBtn').onclick = () => closeAllMobileSheets();
      sh.querySelector('#mcsBtnAttach').onclick = () => {
        closeAllMobileSheets();
        const fi = document.getElementById('fileInput');
        if (fi) fi.click();
      };
      sh.querySelector('#mcsBtnRoomPrompt').onclick = () => {
        closeAllMobileSheets();
        if (typeof global.openRoomPromptModal === 'function') global.openRoomPromptModal();
      };
      sh.querySelector('#mcsBtnPolish').onclick = () => {
        closeAllMobileSheets();
        if (typeof global.openPrismaPolishModal === 'function') global.openPrismaPolishModal();
      };
      sh.querySelector('#mcsBtnStage').onclick = () => {
        closeAllMobileSheets();
        if (typeof global.togglePrisma3DMap === 'function') global.togglePrisma3DMap();
      };
      sh.querySelectorAll('.mcs-mode-pill').forEach((btn) => {
        btn.onclick = () => {
          const mode = btn.getAttribute('data-mode') || 'chat';
          const sel = document.getElementById('flowModeSelect');
          if (sel) sel.value = mode;
          if (typeof global.setFlowMode === 'function') global.setFlowMode(mode);
          syncComposerSheetState();
          closeAllMobileSheets();
        };
      });
      const mSel = sh.querySelector('#mcsModelSelect');
      mSel.onchange = () => {
        const orig = document.getElementById('chatModelSwitcher');
        if (orig && Array.from(orig.options).some(o => o.value === mSel.value)) {
          orig.value = mSel.value;
        }
        if (typeof global.switchChatSavedModel === 'function') global.switchChatSavedModel(mSel.value);
        closeAllMobileSheets();
      };
      attachSwipeDownToClose(sh, closeAllMobileSheets);
    }
    return { bd, sh };
  }

  function _esc(s) {
    return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function populateMobileModelSelect(sheetModel) {
    if (!sheetModel) return;
    const origModel = document.getElementById('chatModelSwitcher');
    if (origModel && origModel.options && origModel.options.length > 0 && origModel.options[0].value !== '__open_settings__') {
      sheetModel.innerHTML = origModel.innerHTML;
      sheetModel.value = origModel.value;
      if (typeof global.syncPrismaSelect === 'function') global.syncPrismaSelect(sheetModel);
      return;
    }
    const st = global.lastStateCache || {};
    const activeProf = st.active_profile || 'prisma';
    const curModelStr = (st.models && (st.models[activeProf] || st.models.prisma || Object.values(st.models)[0])) || '';
    const cat = Array.isArray(global.modelCatalogCache) ? global.modelCatalogCache : [];
    const opts = [];
    if (curModelStr) {
      opts.push(`<option value="__current__" selected>● ${_esc(curModelStr)}</option>`);
    }
    const seen = new Set([curModelStr.split(':').pop()]);
    for (const c of cat.slice(0, 30)) {
      if (c && c.model && !seen.has(c.model)) {
        seen.add(c.model);
        const prov = c.protocol || 'gemini';
        opts.push(`<option value="__cat__:${_esc(prov)}:${_esc(c.model)}">${_esc(c.model)} (${_esc(c.vendor || prov)})</option>`);
      }
    }
    if (!opts.length) {
      opts.push('<option value="__open_settings__">ตั้งค่าโมเดล AI...</option>');
    }
    sheetModel.innerHTML = opts.join('');
    if (typeof global.syncPrismaSelect === 'function') global.syncPrismaSelect(sheetModel);
  }

  function syncComposerSheetState() {
    const sh = document.getElementById('mobileComposerSheet');
    if (!sh) return;
    const flowSel = document.getElementById('flowModeSelect');
    const curMode = (flowSel && flowSel.value) || 'chat';
    sh.querySelectorAll('.mcs-mode-pill').forEach((p) => {
      p.classList.toggle('active', p.getAttribute('data-mode') === curMode);
    });
    const sheetModel = document.getElementById('mcsModelSelect');
    populateMobileModelSelect(sheetModel);
  }

  function openMobileComposerSheet() {
    const { bd, sh } = ensureMobileSheetDom();
    if ((!Array.isArray(global.modelCatalogCache) || !global.modelCatalogCache.length) && typeof global.loadModelCatalog === 'function') {
      global.loadModelCatalog();
    }
    syncComposerSheetState();
    bd.classList.add('open');
    sh.classList.add('open');
  }

  function closeAllMobileSheets() {
    const bd = document.getElementById('mobileSheetBackdrop');
    if (bd) bd.classList.remove('open');
    const sh = document.getElementById('mobileComposerSheet');
    if (sh) sh.classList.remove('open');
    const more = document.getElementById('moreMenuPop');
    if (more) more.classList.remove('open');
    document.querySelectorAll('.prof-popover.open').forEach((p) => p.classList.remove('open'));
  }

  /* --- 3. Swipe-Down-to-Dismiss for Bottom Sheets --- */
  function attachSwipeDownToClose(el, onClose) {
    if (!el || el.dataset.swipeCloseWired) return;
    el.dataset.swipeCloseWired = '1';
    let startY = 0;
    el.addEventListener('touchstart', (e) => {
      if (e.touches && e.touches.length === 1 && el.scrollTop <= 2) {
        startY = e.touches[0].clientY;
      } else {
        startY = 0;
      }
    }, { passive: true });
    el.addEventListener('touchend', (e) => {
      if (!startY || !e.changedTouches || !e.changedTouches.length) return;
      const dy = e.changedTouches[0].clientY - startY;
      startY = 0;
      if (dy > 55 && typeof onClose === 'function') onClose();
    }, { passive: true });
  }

  /* --- 4. Universal Click-Outside-to-Close for Popovers (Voice +, Voice Settings, Session Kebab) --- */
  function wireUniversalPopoverDismiss() {
    if (document.documentElement.dataset.prismaPopDismissWired) return;
    document.documentElement.dataset.prismaPopDismissWired = '1';
    document.addEventListener('click', (ev) => {
      const t = ev.target;
      if (!t || !t.closest) return;

      // 1. Voice Mode (+) New Session / Incognito menu
      const vnm = document.getElementById('voiceNewMenuPop');
      if (vnm && vnm.classList.contains('open') && !t.closest('#voiceNewMenuPop') && !t.closest('#voiceNewMenuBtn')) {
        vnm.classList.remove('open');
      }

      // 2. Voice Mode Quick Settings popover (ignore clicks inside custom PrismaSelect menu!)
      const vqs = document.getElementById('voiceQuickSettings');
      if (vqs && vqs.classList.contains('open') && !t.closest('#voiceQuickSettings') && !t.closest('#voiceQuickSettingsBtn') && !t.closest('.ps-menu')) {
        vqs.classList.remove('open');
      }

      // 3. Session 3-dot kebab menu
      const kebab = document.getElementById('sessItemMenuPop');
      if (kebab && kebab.classList.contains('open') && !t.closest('#sessItemMenuPop') && !t.closest('.sess-kebab-btn')) {
        kebab.classList.remove('open');
      }
    }, true);
  }

  /* --- 5. Native Mobile Drill-Down Settings + Sticky Bottom Save Bar --- */
  function ensureMobileSettingsChrome() {
    const dlg = document.querySelector('#settingsModalOverlay .sm-dialog');
    const content = document.getElementById('smContentArea');
    if (!dlg || !content) return;

    if (!document.getElementById('smMobileBackBar')) {
      const bar = document.createElement('div');
      bar.id = 'smMobileBackBar';
      bar.innerHTML =
        '<button type="button" id="smMobileBackBtn" aria-label="กลับเมนูตั้งค่า"><i class="ri-arrow-left-s-line"></i></button>' +
        '<span id="smMobileBackTitle">ตั้งค่า</span>';
      content.insertBefore(bar, content.firstChild);
      bar.querySelector('#smMobileBackBtn').onclick = () => {
        if (global.PrismaBackNav && typeof global.PrismaBackNav.goBack === 'function') global.PrismaBackNav.goBack();
        else dlg.classList.remove('sm-mobile-detail');
      };
    }

    if (!document.getElementById('smMobileStickySave')) {
      const sticky = document.createElement('div');
      sticky.id = 'smMobileStickySave';
      sticky.innerHTML =
        '<span style="font-size:13px;font-weight:600;color:var(--amber)"><i class="ri-error-warning-line"></i> มีการแก้ไขที่ยังไม่บันทึก</span>' +
        '<button type="button" class="btn btn-primary btn-sm" id="smMobileStickySaveBtn"><i class="ri-save-3-line"></i> บันทึกเลย</button>';
      dlg.appendChild(sticky);
      sticky.querySelector('#smMobileStickySaveBtn').onclick = () => {
        const activePane = document.querySelector('#smContentArea .sm-pane.active');
        const isSaveBtn = (b) => b && b.offsetParent !== null && !b.disabled && /บันทึก|save|อัปเดต/i.test(b.textContent || '');
        let saveBtn = null;
        // v241: Prefer the save button inside the EXACT card/accordion that the user just edited!
        const lastEl = content._lastEditedEl;
        if (lastEl && activePane && activePane.contains(lastEl)) {
          const cardScope = lastEl.closest('.card, details.st-acc');
          if (cardScope) {
            saveBtn = [...cardScope.querySelectorAll('button')].find(isSaveBtn) || null;
          }
        }
        if (!saveBtn && activePane) {
          saveBtn = [...activePane.querySelectorAll('button')].find(isSaveBtn) || null;
        }
        if (saveBtn) saveBtn.click();
        if (global.PrismaUX && typeof global.PrismaUX.markSettingsDirty === 'function') {
          global.PrismaUX.markSettingsDirty(false);
        }
        sticky.classList.remove('visible');
      };
    }

    if (!content.dataset.mobileDirtyBarWired) {
      content.dataset.mobileDirtyBarWired = '1';
      const trackEdited = (e) => {
        if (e && e.target && e.target.id !== 'smSearchInput' && e.target.matches && e.target.matches('input, select, textarea')) {
          content._lastEditedEl = e.target;
        }
      };
      const syncSticky = () => {
        const sticky = document.getElementById('smMobileStickySave');
        if (!sticky) return;
        const dirty = Boolean(global.PrismaUX && typeof global.PrismaUX.isSettingsDirty === 'function' && global.PrismaUX.isSettingsDirty());
        sticky.classList.toggle('visible', isMobile() && dirty && dlg.classList.contains('sm-mobile-detail'));
      };
      content.addEventListener('input', (e) => { trackEdited(e); setTimeout(syncSticky, 20); });
      content.addEventListener('change', (e) => { trackEdited(e); setTimeout(syncSticky, 20); });
      content.addEventListener('click', () => setTimeout(syncSticky, 40));
    }
  }

  function enterMobileSettingsDetail(pane, btn) {
    ensureMobileSettingsChrome();
    const dlg = document.querySelector('#settingsModalOverlay .sm-dialog');
    if (!dlg) return;
    if (isMobile()) {
      dlg.classList.add('sm-mobile-detail');
      const titleEl = document.getElementById('smMobileBackTitle');
      if (titleEl) {
        const navBtn = btn || document.querySelector(`#smSidebarNav .sm-nav-btn[data-sm-pane="${pane}"]`);
        const paneHead = document.querySelector(`#sm-pane-${pane} .sm-pane-head h3, #sm-pane-${pane} .sm-pane-head h2`);
        const label = (navBtn && navBtn.textContent && navBtn.textContent.trim())
          || (paneHead && paneHead.textContent && paneHead.textContent.trim())
          || pane || 'ตั้งค่า';
        titleEl.textContent = label;
      }
    }
  }

  function showMobileSettingsList() {
    ensureMobileSettingsChrome();
    const dlg = document.querySelector('#settingsModalOverlay .sm-dialog');
    if (dlg) dlg.classList.remove('sm-mobile-detail');
    const sticky = document.getElementById('smMobileStickySave');
    if (sticky) sticky.classList.remove('visible');
  }

  function wireMessageTapActions() {
    if (document.body.dataset.mobileMsgTapWired === '1') return;
    document.body.dataset.mobileMsgTapWired = '1';
    document.addEventListener('click', (e) => {
      if (!isMobile()) return;
      if (e.target.closest('.msg-foot, a, img, button, .file-chip')) return;
      const userCard = e.target.closest('.msg-row.user .msg-card');
      const openRows = document.querySelectorAll('.msg-row.user.actions-open');
      if (!userCard) {
        openRows.forEach((r) => r.classList.remove('actions-open'));
        return;
      }
      const row = userCard.closest('.msg-row.user');
      const willOpen = row && !row.classList.contains('actions-open');
      openRows.forEach((r) => r.classList.remove('actions-open'));
      if (row && willOpen) row.classList.add('actions-open');
    });
  }

  function bootstrap() {
    initVisualViewportSync();
    ensureMobileSheetDom();
    ensureMobileSettingsChrome();
    wireUniversalPopoverDismiss();
    wireMessageTapActions();
    const inp = document.getElementById('chatInput');
    if (inp && isMobile()) inp.setAttribute('placeholder', 'พิมพ์ข้อความ...');
    setTimeout(() => {
      if ((!Array.isArray(global.modelCatalogCache) || !global.modelCatalogCache.length) && typeof global.loadModelCatalog === 'function') {
        global.loadModelCatalog();
      }
    }, 350);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootstrap);
  } else {
    bootstrap();
  }

  global.PrismaMobileUX = Object.freeze({
    isMobile,
    openMobileComposerSheet,
    closeAllMobileSheets,
    enterMobileSettingsDetail,
    showMobileSettingsList,
    syncComposerSheetState,
  });
})(window);

/* ============================================================================
   PRISMA v258: FULL NAVIGATION-STACK ANDROID BACK GESTURE & UNIFIED BACK NAV
   - Always intercepts Android edge-swipe Back everywhere (Chat, Settings root/
     detail, Voice Mode, Voice Present, 3D Board, File Inspector, Drawers, Popups)
   - Maintains an ordered visited navigation stack (_navStack) so Back returns
     to the EXACT previous menu/mode/screen (e.g. Voice -> Settings -> Detail
     steps back Detail -> Settings Root -> Voice -> Chat!)
   - At root Chat screen, first Back swipe shows "ปัดกลับอีกครั้งเพื่อออกจากแอป"
     instead of abruptly exiting the PWA.
   ============================================================================ */
(function initPrismaMobileBackGesture() {
  if (typeof window === 'undefined' || !window.history || typeof window.history.pushState !== 'function') return;

  const _navStack = [];
  let _guardArmed = false;
  let _lastRootSwipeAt = 0;
  let _isSteppingBack = false;

  function _isVoiceOpen() {
    const vm = document.getElementById('prismaVoiceModal');
    return !!(vm && vm.classList.contains('open'));
  }

  function _isVoicePresentOpen() {
    if (!_isVoiceOpen()) return false;
    const sc = document.getElementById('voiceStageCenter');
    const vp = document.getElementById('voiceVisualPanel');
    return !!(
      (sc && sc.classList.contains('showing-present')) ||
      (vp && vp.classList.contains('open'))
    );
  }

  function _isSettingsOpen() {
    const sm = document.getElementById('settingsModalOverlay');
    return !!(sm && sm.classList.contains('open'));
  }

  function _isSettingsDetailOpen() {
    if (!_isSettingsOpen()) return false;
    const dlg = document.querySelector('#settingsModalOverlay .sm-dialog');
    return !!(dlg && dlg.classList.contains('sm-mobile-detail'));
  }

  function _getActiveOverlayLayer() {
    // 1. Ephemeral top-most popovers / dialogs / sheets
    const wp = document.getElementById('chatWallpaperModal');
    if (wp && wp.classList.contains('open')) return 'wallpaper';
    const dlg = document.getElementById('prismaCustomDialogOverlay');
    if (dlg && dlg.classList.contains('open')) return 'dialog';
    const mcs = document.getElementById('mobileComposerSheet');
    if (mcs && mcs.classList.contains('open')) return 'composer_sheet';
    const vnm = document.getElementById('voiceNewMenuPop');
    if (vnm && vnm.classList.contains('open')) return 'voice_new_pop';
    const vqs = document.getElementById('voiceQuickSettings');
    if (vqs && vqs.classList.contains('open')) return 'voice_qs_pop';
    const kebab = document.getElementById('sessItemMenuPop');
    if (kebab && kebab.classList.contains('open')) return 'sess_kebab';
    const more = document.getElementById('moreMenuPop');
    if (more && more.classList.contains('open')) return 'more_menu';
    const noti = document.getElementById('prismaNotifyPop');
    if (noti && noti.classList.contains('open')) return 'noti_pop';
    const profPop = document.getElementById('topProfilePop');
    if (profPop && profPop.classList.contains('open')) return 'prof_pop';

    // 2. Full-screen / major modes (ordered by visual z-index & recency)
    if (_isSettingsOpen()) {
      return _isSettingsDetailOpen() ? 'settings_detail' : 'settings_root';
    }
    if (_isVoiceOpen()) {
      return _isVoicePresentOpen() ? 'voice_present' : 'voice_overlay';
    }
    const insp = document.getElementById('prismaFileInspector');
    if (insp && insp.classList.contains('open')) return 'file_inspector';
    const sb = document.getElementById('sidebar');
    if (sb && sb.classList.contains('open')) return 'sidebar';
    const dr = document.getElementById('drawer');
    if (dr && dr.classList.contains('open')) return 'drawer';
    const split = document.getElementById('prismaSplitWrap');
    if (split && !split.classList.contains('map-closed')) return 'stage_board';
    return '';
  }

  function _armBackGuard() {
    if (_guardArmed) return;
    try {
      window.history.pushState({ prismaBackGuard: true, ts: Date.now() }, '');
      _guardArmed = true;
    } catch (_) {}
  }

  function _recordStep(kind, meta) {
    if (_isSteppingBack || !kind) return;
    const top = _navStack.length ? _navStack[_navStack.length - 1] : null;
    if (top && top.kind === kind && JSON.stringify(top.meta || {}) === JSON.stringify(meta || {})) {
      _armBackGuard();
      return;
    }
    _navStack.push({ kind, meta: meta || {}, ts: Date.now() });
    if (_navStack.length > 30) _navStack.shift();
    _armBackGuard();
  }

  function _pruneStaleStackTop() {
    while (_navStack.length) {
      const top = _navStack[_navStack.length - 1];
      if (!top) { _navStack.pop(); continue; }
      if (top.kind === 'settings_detail' && !_isSettingsDetailOpen()) { _navStack.pop(); continue; }
      if (top.kind === 'settings_root' && !_isSettingsOpen()) { _navStack.pop(); continue; }
      if (top.kind === 'voice_present' && !_isVoicePresentOpen()) { _navStack.pop(); continue; }
      if (top.kind === 'voice_overlay' && !_isVoiceOpen()) { _navStack.pop(); continue; }
      if (top.kind === 'stage_board') {
        const sp = document.getElementById('prismaSplitWrap');
        if (!sp || sp.classList.contains('map-closed')) { _navStack.pop(); continue; }
      }
      if (top.kind === 'file_inspector') {
        const fi = document.getElementById('prismaFileInspector');
        if (!fi || !fi.classList.contains('open')) { _navStack.pop(); continue; }
      }
      if (top.kind === 'sidebar') {
        const sb = document.getElementById('sidebar');
        if (!sb || !sb.classList.contains('open')) { _navStack.pop(); continue; }
      }
      if (top.kind === 'drawer') {
        const dr = document.getElementById('drawer');
        if (!dr || !dr.classList.contains('open')) { _navStack.pop(); continue; }
      }
      break;
    }
  }

  function _closeLayer(layer, poppedEntry) {
    switch (layer) {
      case 'wallpaper':
        if (typeof closeChatWallpaperModal === 'function') closeChatWallpaperModal();
        else document.getElementById('chatWallpaperModal')?.classList.remove('open');
        return true;
      case 'dialog': {
        if (typeof global._resolvePrismaDialog === 'function') global._resolvePrismaDialog(false);
        else document.getElementById('prismaCustomDialogOverlay')?.classList.remove('open');
        return true;
      }
      case 'composer_sheet':
        if (window.PrismaMobileUX && typeof window.PrismaMobileUX.closeAllMobileSheets === 'function') {
          window.PrismaMobileUX.closeAllMobileSheets();
        } else {
          document.getElementById('mobileComposerSheet')?.classList.remove('open');
          document.getElementById('mobileSheetBackdrop')?.classList.remove('open');
        }
        return true;
      case 'voice_new_pop':
        document.getElementById('voiceNewMenuPop')?.classList.remove('open');
        return true;
      case 'voice_qs_pop':
        document.getElementById('voiceQuickSettings')?.classList.remove('open');
        return true;
      case 'sess_kebab':
        document.getElementById('sessItemMenuPop')?.classList.remove('open');
        return true;
      case 'more_menu':
        if (typeof toggleMoreMenu === 'function') toggleMoreMenu(null, false);
        else document.getElementById('moreMenuPop')?.classList.remove('open');
        return true;
      case 'noti_pop':
        if (typeof togglePrismaNotifyPop === 'function') togglePrismaNotifyPop(null, false);
        else document.getElementById('prismaNotifyPop')?.classList.remove('open');
        return true;
      case 'prof_pop':
        if (typeof toggleTopProfilePop === 'function') toggleTopProfilePop(null, false);
        else document.getElementById('topProfilePop')?.classList.remove('open');
        return true;
      case 'settings_detail': {
        if (window.PrismaMobileUX && typeof window.PrismaMobileUX.showMobileSettingsList === 'function') {
          window.PrismaMobileUX.showMobileSettingsList();
        } else {
          document.querySelector('#settingsModalOverlay .sm-dialog')?.classList.remove('sm-mobile-detail');
        }
        return true;
      }
      case 'settings_root': {
        if (typeof closeSettingsModal === 'function') closeSettingsModal(true);
        else document.getElementById('settingsModalOverlay')?.classList.remove('open');
        // If Settings was opened from Voice Mode (minimized), restore Voice Mode!
        const shouldRestoreVoice = (poppedEntry && poppedEntry.meta && poppedEntry.meta.fromVoice) || (typeof prismaVoice !== 'undefined' && prismaVoice && prismaVoice.minimized);
        if (shouldRestoreVoice && typeof openPrismaVoiceMode === 'function') {
          setTimeout(() => { try { openPrismaVoiceMode(); } catch (_) {} }, 60);
        }
        return true;
      }
      case 'voice_present':
        if (typeof setVoiceStageView === 'function') setVoiceStageView('voice');
        else {
          document.getElementById('voiceStageCenter')?.classList.remove('showing-present');
          document.getElementById('voiceVisualPanel')?.classList.remove('open');
        }
        return true;
      case 'voice_overlay':
        if (typeof closePrismaVoiceMode === 'function') closePrismaVoiceMode();
        else document.getElementById('prismaVoiceModal')?.classList.remove('open');
        return true;
      case 'file_inspector':
        if (typeof closePrismaFileInspector === 'function') closePrismaFileInspector();
        else document.getElementById('prismaFileInspector')?.classList.remove('open');
        return true;
      case 'stage_board':
        if (typeof togglePrisma3DMap === 'function') togglePrisma3DMap(false);
        else document.getElementById('prismaSplitWrap')?.classList.add('map-closed');
        return true;
      case 'sidebar':
        if (typeof toggleSidebar === 'function') toggleSidebar(false);
        else document.getElementById('sidebar')?.classList.remove('open');
        return true;
      case 'drawer':
        if (typeof toggleDrawer === 'function') toggleDrawer(false);
        else document.getElementById('drawer')?.classList.remove('open');
        return true;
      default:
        return false;
    }
  }

  function _handleBackStep() {
    _isSteppingBack = true;
    try {
      const liveTop = _getActiveOverlayLayer();
      // Ephemeral popups always dismiss first regardless of stack
      const ephemeral = new Set(['wallpaper', 'dialog', 'composer_sheet', 'voice_new_pop', 'voice_qs_pop', 'sess_kebab', 'more_menu', 'noti_pop', 'prof_pop']);
      if (liveTop && ephemeral.has(liveTop)) {
        return _closeLayer(liveTop, null);
      }

      _pruneStaleStackTop();
      if (_navStack.length) {
        const entry = _navStack.pop();
        if (entry && entry.kind) {
          return _closeLayer(entry.kind, entry);
        }
      }
      if (liveTop) {
        return _closeLayer(liveTop, null);
      }
      return false;
    } finally {
      setTimeout(() => { _isSteppingBack = false; }, 50);
    }
  }

  function goBack() {
    const handled = _handleBackStep();
    _armBackGuard();
    return handled;
  }

  window.addEventListener('popstate', () => {
    _guardArmed = false;
    const handled = _handleBackStep();
    if (handled) {
      // Re-arm immediately so next edge-swipe also steps back cleanly
      setTimeout(_armBackGuard, 30);
      return;
    }
    // Root Chat screen: double-swipe Back to exit PWA safely
    const now = Date.now();
    if (now - _lastRootSwipeAt > 2200) {
      _lastRootSwipeAt = now;
      if (typeof toast === 'function') {
        toast('ปัดกลับอีกครั้งเพื่อออกจากแอป', 'info');
      }
      setTimeout(_armBackGuard, 30);
    }
  });

  // Watch real DOM IDs (including #prismaVoiceModal, #voiceStageCenter, .sm-dialog!)
  const _watchIds = [
    'settingsModalOverlay', 'prismaVoiceModal', 'voiceStageCenter', 'voiceVisualPanel',
    'prismaSplitWrap', 'prismaFileInspector', 'sidebar', 'drawer', 'chatWallpaperModal',
    'moreMenuPop', 'prismaNotifyPop', 'topProfilePop', 'prismaCustomDialogOverlay',
    'mobileComposerSheet', 'voiceNewMenuPop', 'voiceQuickSettings', 'sessItemMenuPop'
  ];
  const _obs = new MutationObserver(() => {
    const active = _getActiveOverlayLayer();
    if (active) {
      const major = new Set(['settings_root', 'settings_detail', 'voice_overlay', 'voice_present', 'stage_board', 'file_inspector', 'sidebar', 'drawer']);
      if (major.has(active)) {
        const meta = (active === 'settings_root' && _isVoiceOpen()) ? { fromVoice: true } : {};
        _recordStep(active, meta);
      } else {
        _armBackGuard();
      }
    }
  });

  function _attachObservers() {
    _armBackGuard();
    _watchIds.forEach(id => {
      const el = document.getElementById(id);
      if (el) _obs.observe(el, { attributes: true, attributeFilter: ['class'] });
    });
    const smDlg = document.querySelector('#settingsModalOverlay .sm-dialog');
    if (smDlg) _obs.observe(smDlg, { attributes: true, attributeFilter: ['class'] });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', _attachObservers);
  } else {
    _attachObservers();
  }
  setTimeout(_attachObservers, 800);

  window.PrismaBackNav = {
    getActiveLayer: _getActiveOverlayLayer,
    getStack: () => _navStack.slice(),
    recordStep: _recordStep,
    ensureGuard: _armBackGuard,
    handleBackStep: _handleBackStep,
    goBack,
  };
})();
