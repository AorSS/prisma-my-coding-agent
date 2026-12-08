/* Prisma UX/UI Standards Engine (v229):
 * Live Interactive UX: Code Block Copy Bar, One-Tap Follow-Up Chips, Edit & Resend, Regenerate,
 * Live Skeleton Shimmer on Session Switch, 5s Undo Toast, Human Error Translator,
 * Settings Basic/Advanced Progressive Disclosure + Unsaved Pill & Guard, Onboarding Wizard,
 * Mobile Edge-Swipe Sidebar, and WCAG 2.1 AA Auto-ARIA + Focus Trap.
 */
(function (global) {
  'use strict';

  /* --- 1. Human-Friendly Error Translator --- */
  function humanizeError(raw, status) {
    const s = String(raw || '').trim();
    if (!s) return status ? `เชื่อมต่อไม่สำเร็จ (HTTP ${status}) — กรุณาลองใหม่อีกครั้ง` : 'เกิดข้อผิดพลาดในการเชื่อมต่อ';
    if (/Failed to fetch|NetworkError|ECONNREFUSED/i.test(s)) {
      return 'ไม่สามารถเชื่อมต่อเซิร์ฟเวอร์ Prisma ได้ — ตรวจสอบว่าโปรแกรมยังรันอยู่แล้วลองใหม่';
    }
    if (/API_KEY_INVALID|invalid api key|incorrect api key|401|UNAUTHORIZED/i.test(s)) {
      return 'API Key ไม่ถูกต้องหรือหมดอายุ — เปิดเมนูตั้งค่า > โมเดล AI & API เพื่อตรวจสอบคีย์';
    }
    if (/429|rate limit|RESOURCE_EXHAUSTED|quota/i.test(s)) {
      return 'ใช้งานเกินโควตาชั่วคราว (Rate Limit) — รอสักครู่หรือสลับไปใช้โมเดลอื่น';
    }
    if (/CircuitBreaker.*OPEN/i.test(s)) {
      return 'ระบบพักการเชื่อมต่อค่าย AI ชั่วคราวเนื่องจากปลายทางขัดข้องต่อเนื่อง — รอ 30 วินาทีแล้วลองใหม่';
    }
    if (/budget limit exceeded/i.test(s)) {
      return 'ใช้งานเกินงบประมาณ Token รายวันที่ตั้งไว้ — ปรับเพิ่มได้ที่ตั้งค่า > โควตา & ความปลอดภัย';
    }
    if (/403|forbidden|csrf/i.test(s)) {
      return 'ไม่มีสิทธิ์ทำรายการนี้หรือเซสชันหมดอายุ — ลองรีเฟรชหน้าเว็บแล้วทำรายการใหม่';
    }
    if (/422|validation_error/i.test(s)) {
      return 'ข้อมูลที่กรอกไม่ถูกต้องหรือเกินขอบเขตที่กำหนด — กรุณาตรวจสอบตัวเลข/ข้อความอีกครั้ง';
    }
    if (/timeout|timed out/i.test(s)) {
      return 'การเชื่อมต่อหมดเวลา (Timeout) — ลองส่งใหม่อีกครั้งหรือเพิ่มเวลา Timeout ในหน้าตั้งค่า';
    }
    return s;
  }

  /* --- 2. One-Tap Code Block Header + Copy Button --- */
  function enhanceCodeBlocks(rootEl) {
    if (!rootEl || !rootEl.querySelectorAll) return;
    rootEl.querySelectorAll('pre').forEach((pre) => {
      if (pre.closest('.prisma-code-wrap') || pre.classList.contains('mermaid')) return;
      const code = pre.querySelector('code');
      if (!code) return;
      let lang = 'code';
      const cls = String(code.className || '');
      const m = cls.match(/language-([a-zA-Z0-9_+-]+)/);
      if (m && m[1]) lang = m[1].toLowerCase();
      const wrap = document.createElement('div');
      wrap.className = 'prisma-code-wrap';
      const head = document.createElement('div');
      head.className = 'prisma-code-head';
      const langSpan = document.createElement('span');
      langSpan.textContent = lang;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'prisma-code-copy';
      btn.setAttribute('aria-label', 'คัดลอกโค้ด');
      btn.innerHTML = '<i class="ri-file-copy-line"></i> คัดลอกโค้ด';
      btn.onclick = () => {
        const text = code.textContent || '';
        if (typeof global.copyText === 'function') {
          global.copyText(text, 'คัดลอกโค้ดแล้ว');
        } else if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).catch(() => {});
        }
        btn.classList.add('copied');
        btn.innerHTML = '<i class="ri-check-line"></i> คัดลอกแล้ว';
        setTimeout(() => {
          btn.classList.remove('copied');
          btn.innerHTML = '<i class="ri-file-copy-line"></i> คัดลอกโค้ด';
        }, 1800);
      };
      head.appendChild(langSpan);
      head.appendChild(btn);
      pre.parentNode.insertBefore(wrap, pre);
      wrap.appendChild(head);
      wrap.appendChild(pre);
    });
  }

  /* --- 3. One-Tap Follow-Up Suggestion Chips --- */
  const FOLLOWUP_CHIPS = [
    { icon: 'ri-compress-line', label: 'สรุปให้สั้นลง', prompt: 'ช่วยสรุปคำตอบก่อนหน้าให้สั้น กระชับ และเห็นประเด็นสำคัญเป็นข้อๆ หน่อย' },
    { icon: 'ri-code-s-slash-line', label: 'ยกตัวอย่างโค้ด', prompt: 'ช่วยยกตัวอย่างโค้ดที่นำไปใช้งานได้จริงจากเรื่องที่คุยกันหน่อย' },
    { icon: 'ri-arrow-right-circle-line', label: 'ขั้นตอนต่อไป', prompt: 'ขั้นตอนต่อไปที่ควรทำต่อจากนี้คืออะไร?' },
  ];

  function renderFollowUpChips(cardEl) {
    if (!cardEl || cardEl.querySelector('.prisma-followup-row')) return;
    const row = document.createElement('div');
    row.className = 'prisma-followup-row';
    row.setAttribute('role', 'group');
    row.setAttribute('aria-label', 'คำสั่งถามต่อด่วน');
    FOLLOWUP_CHIPS.forEach((chip) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'prisma-followup-chip';
      b.setAttribute('aria-label', chip.label);
      b.innerHTML = `<i class="${chip.icon}"></i><span>${chip.label}</span>`;
      b.onclick = () => {
        const inp = document.getElementById('chatInput');
        if (!inp) return;
        inp.value = chip.prompt;
        inp.dispatchEvent(new Event('input', { bubbles: true }));
        if (typeof global.sendChat === 'function') {
          global.sendChat();
        } else {
          inp.focus();
        }
      };
      row.appendChild(b);
    });
    cardEl.appendChild(row);
  }

  /* --- 4. Undo Toast (5-Second Reversible Action) --- */
  function toastWithUndo(msg, onUndo, onCommit, delayMs) {
    const wait = Number(delayMs) > 0 ? Number(delayMs) : 5000;
    const wrap = document.getElementById('toastWrap');
    if (!wrap) {
      if (typeof onCommit === 'function') onCommit();
      return;
    }
    let undone = false;
    const el = document.createElement('div');
    el.className = 'toast info toast-with-undo';
    el.setAttribute('role', 'status');
    const txt = document.createElement('span');
    txt.textContent = msg;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'toast-undo-btn';
    btn.textContent = 'เลิกทำ (Undo)';
    const timer = setTimeout(() => {
      if (!undone && typeof onCommit === 'function') onCommit();
      el.style.opacity = '0';
      setTimeout(() => el.remove(), 220);
    }, wait);
    btn.onclick = (ev) => {
      ev.stopPropagation();
      undone = true;
      clearTimeout(timer);
      el.remove();
      if (typeof onUndo === 'function') onUndo();
    };
    el.appendChild(txt);
    el.appendChild(btn);
    wrap.appendChild(el);
  }

  /* --- 5. Skeleton Loader --- */
  function showChatSkeleton() {
    const box = document.getElementById('chatMessages');
    if (!box) return;
    box.innerHTML =
      '<div class="prisma-skeleton-wrap" aria-busy="true" aria-label="กำลังโหลดบทสนทนา">' +
        '<div class="prisma-skeleton-card"><div class="prisma-skeleton-line" style="width:32%"></div><div class="prisma-skeleton-line" style="width:88%"></div><div class="prisma-skeleton-line" style="width:64%"></div></div>' +
        '<div class="prisma-skeleton-card"><div class="prisma-skeleton-line" style="width:28%"></div><div class="prisma-skeleton-line" style="width:76%"></div></div>' +
      '</div>';
  }

  /* --- 6. Guided Empty State Helper --- */
  function renderEmptyChatState(box) {
    if (!box) return;
    const btn = box.querySelector('.prisma-hero-onboard-btn');
    if (btn) btn.onclick = () => openOnboardingWizard(true);
  }

  /* --- 7. Edit & Resend + Regenerate Message Actions --- */
  function editMessageInComposer(text) {
    const inp = document.getElementById('chatInput');
    if (!inp) return;
    inp.value = String(text || '');
    inp.dispatchEvent(new Event('input', { bubbles: true }));
    inp.focus();
    inp.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    if (typeof global.syncComposerActionBtn === 'function') global.syncComposerActionBtn(true);
    if (typeof global.toast === 'function') global.toast('Loaded message into input — edit and send', 'info');
  }

  function regenerateLastAssistantReply() {
    const st = global.lastStateCache;
    if (!st || !Array.isArray(st.messages)) return;
    const lastUser = [...st.messages].reverse().find((m) => m && m.role === 'user' && String(m.content || '').trim());
    if (!lastUser) {
      if (typeof global.toast === 'function') global.toast('No previous user message found to regenerate', 'info');
      return;
    }
    const inp = document.getElementById('chatInput');
    if (inp) {
      inp.value = String(lastUser.content || '').trim();
      if (typeof global.sendChat === 'function') {
        global.sendChat();
      } else if (typeof global.handleComposerAction === 'function') {
        global.handleComposerAction();
      }
    }
  }

  /* --- 8. Settings Basic / Advanced Toggle & Unsaved Changes Guard + Live Dirty Pill --- */
  let _settingsDirty = false;
  function _syncDirtyBadge() {
    const badge = document.getElementById('smDirtyBadge');
    if (badge) badge.classList.toggle('visible', _settingsDirty);
  }
  function markSettingsDirty(flag) {
    _settingsDirty = Boolean(flag);
    _syncDirtyBadge();
  }
  function isSettingsDirty() {
    return _settingsDirty;
  }

  function toggleSettingsAdvancedMode(enabled) {
    const on = Boolean(enabled);
    const nav = document.getElementById('smSidebarNav');
    if (nav) nav.classList.toggle('sm-show-adv', on);
    const chk1 = document.getElementById('smAdvModeToggle');
    const chk2 = document.getElementById('chkUpdateDevMode');
    if (chk1 && chk1.checked !== on) chk1.checked = on;
    if (chk2 && chk2.checked !== on) chk2.checked = on;
    try { localStorage.setItem('prisma_settings_adv', on ? '1' : '0'); } catch (_) {}
  }

  function initSettingsUXGuards() {
    const nav = document.getElementById('smSidebarNav');
    if (nav) {
      let savedAdv = false;
      try { savedAdv = localStorage.getItem('prisma_settings_adv') === '1'; } catch (_) {}
      nav.classList.toggle('sm-show-adv', savedAdv);
      const chk = document.getElementById('smAdvModeToggle');
      if (chk) chk.checked = savedAdv;
      const chk2 = document.getElementById('chkUpdateDevMode');
      if (chk2) chk2.checked = savedAdv;
    }
    // Inject live Unsaved Badge into Settings header if missing
    const smHead = document.querySelector('#settingsModalOverlay .sm-header .row');
    if (smHead && !document.getElementById('smDirtyBadge')) {
      const pill = document.createElement('span');
      pill.id = 'smDirtyBadge';
      pill.className = 'sm-dirty-pill';
      pill.innerHTML = '<i class="ri-error-warning-line"></i> ยังไม่บันทึก';
      smHead.insertBefore(pill, smHead.firstChild);
    }
    const area = document.getElementById('smContentArea');
    if (area && !area.dataset.uxDirtyWired) {
      area.dataset.uxDirtyWired = '1';
      const _nonDirtyIds = new Set(['smSearchInput', 'cfgScopeProfile', 'logSearchInput', 'cloneSourceProfile', 'profileSelect', 'skillProfileSelect', 'selPrismaNotiMode', 'chkPrismaOsNoti', 'chkPrismaNotiSound', 'chkPrismaNotiVoice', 'inpPrismaNotiVoiceTpl']);
      area.addEventListener('input', (e) => {
        if (e.target && !_nonDirtyIds.has(e.target.id) && !e.target.classList.contains('ps-menu-search')) markSettingsDirty(true);
      });
      area.addEventListener('change', (e) => {
        if (e.target && !_nonDirtyIds.has(e.target.id) && !e.target.classList.contains('ps-menu-search')) markSettingsDirty(true);
      });
      area.addEventListener('click', (e) => {
        const btn = e.target && e.target.closest ? e.target.closest('button') : null;
        if (btn && /บันทึก|save|apply|อัปเดต/i.test(btn.textContent || '')) {
          markSettingsDirty(false);
        }
      });
    }
    global.addEventListener('beforeunload', (e) => {
      const ov = document.getElementById('settingsModalOverlay');
      if (_settingsDirty && ov && ov.classList.contains('open')) {
        e.preventDefault();
        e.returnValue = '';
      }
    });
  }

  /* --- 9. First-Run Onboarding Wizard (3 Steps, Skippable) --- */
  function openOnboardingWizard(force) {
    try {
      if (!force && localStorage.getItem('prisma_onboarding_done') === '1') return;
    } catch (_) {}
    let bd = document.getElementById('prismaOnboardingBackdrop');
    if (!bd) {
      bd = document.createElement('div');
      bd.id = 'prismaOnboardingBackdrop';
      bd.className = 'prisma-onboard-backdrop';
      bd.setAttribute('role', 'dialog');
      bd.setAttribute('aria-modal', 'true');
      bd.setAttribute('aria-label', 'เริ่มต้นใช้งาน Prisma');
      bd.innerHTML =
        '<div class="prisma-onboard-card">' +
          '<div class="prisma-onboard-steps"><div class="prisma-onboard-step-dot active"></div><div class="prisma-onboard-step-dot active"></div><div class="prisma-onboard-step-dot"></div></div>' +
          '<h3 style="margin:0 0 8px;font-size:18px"><i class="ri-sparkling-2-line" style="color:var(--accent)"></i> ตั้งค่าด่วน Prisma 3 ขั้น</h3>' +
          '<p style="margin:0 0 14px;font-size:14px;color:var(--text-2);line-height:1.6">1. เลือกค่าย AI (Gemini / Claude / GPT / Ollama)<br>2. ใส่ API Key แล้วกดทดสอบเชื่อมต่อ<br>3. เริ่มแชท คุยเสียง หรือสั่งงานโค้ดได้ทันที</p>' +
          '<div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap">' +
            '<button type="button" class="btn btn-ghost btn-sm" id="btnOnboardSkip">ข้ามไปก่อน</button>' +
            '<button type="button" class="btn btn-primary btn-sm" id="btnOnboardSetup"><i class="ri-settings-3-line"></i> เปิดหน้าตั้งค่า AI เลย</button>' +
          '</div>' +
        '</div>';
      document.body.appendChild(bd);
      const finish = () => {
        try { localStorage.setItem('prisma_onboarding_done', '1'); } catch (_) {}
        bd.classList.remove('open');
      };
      bd.querySelector('#btnOnboardSkip').onclick = finish;
      bd.querySelector('#btnOnboardSetup').onclick = () => {
        finish();
        if (typeof global.openSettingsModal === 'function') global.openSettingsModal('models');
      };
    }
    bd.classList.add('open');
  }

  /* --- 10. Mobile Edge-Swipe Sidebar Gesture --- */
  function initMobileSwipeGestures() {
    let sx = 0;
    let sy = 0;
    document.addEventListener('touchstart', (e) => {
      if (!e.touches || e.touches.length !== 1) return;
      sx = e.touches[0].clientX;
      sy = e.touches[0].clientY;
    }, { passive: true });
    document.addEventListener('touchend', (e) => {
      if (global.innerWidth > 860 || !e.changedTouches || !e.changedTouches.length) return;
      const dx = e.changedTouches[0].clientX - sx;
      const dy = Math.abs(e.changedTouches[0].clientY - sy);
      if (dy > 60) return;
      const sb = document.querySelector('.sidebar');
      if (!sb) return;
      if (sx < 28 && dx > 60 && !sb.classList.contains('open')) {
        if (typeof global.toggleMobileSidebar === 'function') global.toggleMobileSidebar();
      } else if (dx < -70 && sb.classList.contains('open')) {
        if (typeof global.toggleMobileSidebar === 'function') global.toggleMobileSidebar();
      }
    }, { passive: true });
  }

  /* --- 11. WCAG 2.1 AA: Auto-ARIA Hydration & Modal Focus Trap --- */
  function hydrateAriaAndDialogs() {
    document.querySelectorAll('button:not([aria-label])').forEach((btn) => {
      const lbl = (btn.getAttribute('title') || btn.textContent || '').trim();
      if (lbl) btn.setAttribute('aria-label', lbl.slice(0, 80));
    });
    ['settingsModalOverlay', 'prismaVoiceModal', 'prismaRoomsModal', 'prismaAvatarModal'].forEach((id) => {
      const el = document.getElementById(id);
      if (el && !el.querySelector('[role="dialog"]')) {
        el.setAttribute('role', 'dialog');
        el.setAttribute('aria-modal', 'true');
      }
    });
    const tw = document.getElementById('toastWrap');
    if (tw) tw.setAttribute('aria-live', 'polite');
  }

  function initFocusTrapAndEsc() {
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Tab') {
        const activeModal = document.querySelector('.sm-overlay.open .sm-dialog, .prisma-onboard-backdrop.open .prisma-onboard-card, .prisma-modal-backdrop.open .prisma-modal-card');
        if (!activeModal) return;
        const focusables = [...activeModal.querySelectorAll('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')]
          .filter((el) => el.offsetParent !== null);
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      } else if (e.key === 'Escape') {
        const ob = document.getElementById('prismaOnboardingBackdrop');
        if (ob && ob.classList.contains('open')) {
          ob.classList.remove('open');
          try { localStorage.setItem('prisma_onboarding_done', '1'); } catch (_) {}
        }
      }
    });
  }

  function bootstrap() {
    initSettingsUXGuards();
    initMobileSwipeGestures();
    hydrateAriaAndDialogs();
    initFocusTrapAndEsc();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootstrap);
  } else {
    bootstrap();
  }

  global.PrismaUX = Object.freeze({
    humanizeError,
    enhanceCodeBlocks,
    renderFollowUpChips,
    toastWithUndo,
    showChatSkeleton,
    renderEmptyChatState,
    editMessageInComposer,
    regenerateLastAssistantReply,
    markSettingsDirty,
    isSettingsDirty,
    toggleSettingsAdvancedMode,
    openOnboardingWizard,
    hydrateAriaAndDialogs,
  });
})(window);
