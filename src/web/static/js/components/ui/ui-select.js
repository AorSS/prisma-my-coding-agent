/**
 * Reusable UI Component: Global Custom Modern Dropdown & Combobox Engine (PrismaSelect v272)
 * - Unifies 100% of <select> elements and <input list="..."> datalists into one consistent Prisma theme
 * - Built-in live search for long lists (8+ items), keyboard navigation, optgroup support, and viewport-safe positioning
 * - Zero-flicker synchronous i18n translation + guarded DOM updates
 */
/* === PRISMA v272: GLOBAL CUSTOM MODERN DROPDOWN & COMBOBOX ENGINE (PrismaSelect) === */
(function () {
  let _activeMenu = null;
  let _activeTrigger = null;
  let _activeKeyHandler = null;
  let _menuOpenedAt = 0;

  function _tSel(text) {
    const raw = String(text || '').trim();
    if (!raw) return raw;
    if (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function') {
      return window.PrismaI18n.translateText(raw);
    }
    return raw;
  }

  function _esc(s) {
    if (typeof escapeHtml === 'function') return escapeHtml(String(s == null ? '' : s));
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function closeActiveSelectMenu() {
    if (_activeKeyHandler) {
      document.removeEventListener('keydown', _activeKeyHandler, true);
      _activeKeyHandler = null;
    }
    if (_activeMenu) {
      _activeMenu.remove();
      _activeMenu = null;
    }
    if (_activeTrigger) {
      _activeTrigger.classList.remove('open');
      _activeTrigger.setAttribute('aria-expanded', 'false');
      _activeTrigger = null;
    }
  }

  function _positionMenu(menu, anchorEl, estItems, hasSearch) {
    const rect = anchorEl.getBoundingClientRect();
    const vw = document.documentElement.clientWidth || window.innerWidth || 360;
    const vh = document.documentElement.clientHeight || window.innerHeight || 640;
    const desiredW = Math.min(vw - 16, Math.max(rect.width, 188));
    const centeredLeft = rect.width < desiredW - 12 ? (rect.left + (rect.width - desiredW) / 2) : rect.left;
    const left = Math.max(8, Math.min(centeredLeft, vw - desiredW - 8));
    menu.style.width = desiredW + 'px';
    menu.style.left = Math.round(left) + 'px';

    const searchExtra = hasSearch ? 46 : 0;
    const estH = Math.min(320, Math.max(52, estItems * 36 + 16 + searchExtra));
    const spaceBelow = vh - rect.bottom - 12;
    const spaceAbove = rect.top - 12;

    if (spaceBelow < estH && spaceAbove > spaceBelow) {
      const maxH = Math.max(120, Math.min(320, spaceAbove));
      menu.dataset.dir = 'up';
      menu.style.maxHeight = maxH + 'px';
      menu.style.bottom = Math.max(8, Math.round(vh - rect.top + 6)) + 'px';
      menu.style.top = 'auto';
      menu.style.transformOrigin = 'bottom center';
    } else {
      const maxH = Math.max(120, Math.min(320, spaceBelow > 120 ? spaceBelow : vh - 24));
      menu.dataset.dir = 'down';
      menu.style.maxHeight = maxH + 'px';
      menu.style.top = Math.min(vh - 60, Math.round(rect.bottom + 6)) + 'px';
      menu.style.bottom = 'auto';
      menu.style.transformOrigin = 'top center';
    }
  }

  function _wireMenuKeyboard(menu) {
    let focusIdx = -1;
    const getVisibleOpts = () => Array.from(menu.querySelectorAll('.ps-opt:not([disabled])')).filter(b => b.style.display !== 'none');
    const highlight = (idx) => {
      const opts = getVisibleOpts();
      opts.forEach(b => b.classList.remove('ps-kbd-focus'));
      if (!opts.length) return;
      focusIdx = (idx + opts.length) % opts.length;
      opts[focusIdx].classList.add('ps-kbd-focus');
      opts[focusIdx].scrollIntoView({ block: 'nearest' });
    };
    _activeKeyHandler = (e) => {
      if (!_activeMenu) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        closeActiveSelectMenu();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        highlight(focusIdx + 1);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        highlight(focusIdx <= 0 ? getVisibleOpts().length - 1 : focusIdx - 1);
      } else if (e.key === 'Enter') {
        const opts = getVisibleOpts();
        if (focusIdx >= 0 && opts[focusIdx]) {
          e.preventDefault();
          opts[focusIdx].click();
        }
      }
    };
    document.addEventListener('keydown', _activeKeyHandler, true);
  }

  function syncTriggerLabel(sel, trigger) {
    if (!sel || !trigger) return;
    const lbl = trigger.querySelector('.ps-trigger-label');
    if (!lbl) return;
    let opt = sel.options[sel.selectedIndex];
    if (!opt && sel.value) {
      opt = Array.from(sel.options).find(o => o.value === sel.value);
    }
    if (!opt) opt = sel.options[0];
    const next = _tSel(opt ? opt.textContent.trim() : 'เลือก...');
    const hasVoice = /^\s*🎙️?\s*/u.test(next);
    const cleanNext = hasVoice ? next.replace(/^\s*🎙️?\s*/u, '') : next;
    const nextHtml = (hasVoice ? '<i class="ri-mic-line room-voice-ico" aria-hidden="true"></i>' : '') + _esc(cleanNext);
    if (lbl.innerHTML !== nextHtml) {
      lbl.innerHTML = nextHtml;
    }
    trigger.disabled = !!sel.disabled;
    trigger.classList.toggle('is-disabled', !!sel.disabled);
  }

  function openSelectMenu(sel, trigger) {
    if (_activeTrigger === trigger) { closeActiveSelectMenu(); return; }
    closeActiveSelectMenu();
    syncTriggerLabel(sel, trigger);

    const anchorEl = trigger.closest('.center-session-pill') || trigger;
    const allOptions = Array.from(sel.options);
    const showSearch = allOptions.length >= 8;

    const menu = document.createElement('div');
    menu.className = 'ps-menu open';
    menu.setAttribute('role', 'listbox');
    menu.addEventListener('click', (ev) => ev.stopPropagation());

    let searchInput = null;
    if (showSearch) {
      const sw = document.createElement('div');
      sw.className = 'ps-menu-search-wrap';
      sw.innerHTML = `<i class="ri-search-line"></i><input type="text" class="ps-menu-search" placeholder="${_esc(_tSel('ค้นหารายการ...'))}" autocomplete="off" />`;
      searchInput = sw.querySelector('input');
      menu.appendChild(sw);
    }

    const listWrap = document.createElement('div');
    listWrap.className = 'ps-menu-list';

    const emptyEl = document.createElement('div');
    emptyEl.className = 'ps-menu-empty';
    emptyEl.textContent = _tSel('ไม่พบรายการที่ค้นหา');
    emptyEl.style.display = 'none';

    const addOptButton = (opt, idx, container) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ps-opt' + (idx === sel.selectedIndex ? ' selected' : '');
      btn.setAttribute('role', 'option');
      btn.setAttribute('aria-selected', idx === sel.selectedIndex ? 'true' : 'false');
      if (opt.disabled) btn.disabled = true;
      const optLabel = _tSel(opt.textContent.trim());
      const hasVoice = /^\s*🎙️?\s*/u.test(optLabel);
      const cleanOptLabel = hasVoice ? optLabel.replace(/^\s*🎙️?\s*/u, '') : optLabel;
      const optHtml = hasVoice
        ? `<span class="ps-opt-inline"><i class="ri-mic-line room-voice-ico" aria-hidden="true"></i><span class="ps-opt-text">${_esc(cleanOptLabel)}</span></span>`
        : _esc(cleanOptLabel);
      btn.dataset.searchText = (cleanOptLabel + ' ' + (opt.value || '')).toLowerCase();
      btn.innerHTML = `<span class="ps-opt-label">${optHtml}</span><i class="ri-check-line ps-check"></i>`;
      btn.onclick = (ev) => {
        ev.stopPropagation();
        if (opt.disabled) return;
        sel.selectedIndex = idx;
        sel.value = opt.value;
        syncTriggerLabel(sel, trigger);
        closeActiveSelectMenu();
        sel.dispatchEvent(new Event('change', { bubbles: true }));
      };
      container.appendChild(btn);
    };

    let optCounter = 0;
    Array.from(sel.children).forEach((child) => {
      if (child.tagName === 'OPTGROUP') {
        const grpLbl = document.createElement('div');
        grpLbl.className = 'ps-group-lbl';
        grpLbl.textContent = _tSel(child.label || '');
        listWrap.appendChild(grpLbl);
        Array.from(child.children).forEach((opt) => {
          if (opt.tagName === 'OPTION') {
            addOptButton(opt, optCounter++, listWrap);
          }
        });
      } else if (child.tagName === 'OPTION') {
        addOptButton(child, optCounter++, listWrap);
      }
    });

    listWrap.appendChild(emptyEl);
    menu.appendChild(listWrap);

    if (searchInput) {
      searchInput.addEventListener('input', () => {
        const q = searchInput.value.trim().toLowerCase();
        let visible = 0;
        listWrap.querySelectorAll('.ps-opt').forEach((btn) => {
          const match = !q || (btn.dataset.searchText || '').includes(q);
          btn.style.display = match ? '' : 'none';
          if (match) visible++;
        });
        emptyEl.style.display = visible === 0 ? 'block' : 'none';
      });
    }

    _positionMenu(menu, anchorEl, allOptions.length, showSearch);
    document.body.appendChild(menu);
    trigger.classList.add('open');
    trigger.setAttribute('aria-expanded', 'true');
    _activeMenu = menu;
    _activeTrigger = trigger;
    _menuOpenedAt = Date.now();
    _wireMenuKeyboard(menu);

    const selBtn = listWrap.querySelector('.ps-opt.selected');
    if (selBtn) {
      try { listWrap.scrollTop = Math.max(0, selBtn.offsetTop - Math.floor(listWrap.clientHeight / 2)); } catch (_) {}
    }
    if (searchInput && window.innerWidth > 760) {
      setTimeout(() => { try { searchInput.focus({ preventScroll: true }); } catch (_) {} }, 30);
    }
  }

  function enhanceSelect(sel) {
    if (!sel || sel.dataset.psEnhanced === '1') return;
    if (sel.multiple || sel.size > 1) return;
    // Skip intentionally hidden internal proxy selects (e.g. #activeProfilePicker, #model3dStyleSel)
    const inlineStyle = (sel.getAttribute('style') || '').replace(/\s+/g, '').toLowerCase();
    if (inlineStyle.includes('display:none')) return;

    sel.dataset.psEnhanced = '1';
    const wrap = document.createElement('div');
    wrap.className = 'ps-wrap';
    if (sel.id) wrap.dataset.psFor = sel.id;
    if (sel.style.minWidth) wrap.style.minWidth = sel.style.minWidth;
    if (sel.style.maxWidth) wrap.style.maxWidth = sel.style.maxWidth;
    if (sel.style.flex) wrap.style.flex = sel.style.flex;
    if (sel.style.marginBottom) wrap.style.marginBottom = sel.style.marginBottom;

    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'ps-trigger';
    if (sel.classList.contains('mcs-model-select')) trigger.classList.add('ps-trigger-mcs');
    if (sel.classList.contains('p3s-in')) trigger.classList.add('ps-trigger-compact');
    if (sel.classList.contains('flow-pill-select')) trigger.classList.add('ps-trigger-compact');
    trigger.setAttribute('aria-haspopup', 'listbox');
    trigger.setAttribute('aria-expanded', 'false');
    if (sel.getAttribute('aria-label')) trigger.setAttribute('aria-label', sel.getAttribute('aria-label'));
    if (sel.title) trigger.title = sel.title;
    trigger.innerHTML = '<span class="ps-trigger-label"></span><i class="ri-arrow-down-s-line ps-trigger-chev"></i>';
    syncTriggerLabel(sel, trigger);

    trigger.addEventListener('click', (ev) => {
      ev.stopPropagation();
      if (sel.disabled) return;
      openSelectMenu(sel, trigger);
    });

    sel.parentNode.insertBefore(wrap, sel);
    sel.style.display = 'none';
    wrap.appendChild(sel);
    wrap.appendChild(trigger);

    sel.addEventListener('change', () => syncTriggerLabel(sel, trigger));
    const optObs = new MutationObserver(() => syncTriggerLabel(sel, trigger));
    optObs.observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled', 'selected'] });
    sel._psSync = () => syncTriggerLabel(sel, trigger);
  }

  /* === PRISMA v272: GLOBAL CUSTOM DATALIST COMBOBOX (Replaces ugly native <datalist> dropdowns) === */
  function _getDatalistItems(listId) {
    const dl = listId ? document.getElementById(listId) : null;
    if (!dl) return [];
    return Array.from(dl.querySelectorAll('option')).map((opt) => {
      const val = (opt.value || opt.getAttribute('value') || '').trim();
      const lbl = (opt.textContent || opt.label || val).trim();
      return { value: val, label: lbl || val };
    }).filter(it => it.value);
  }

  function openDatalistMenu(inp, chevBtn, filterText) {
    const listId = inp.dataset.psListId;
    const items = _getDatalistItems(listId);
    closeActiveSelectMenu();
    if (!items.length) return;

    const q = String(filterText || '').trim().toLowerCase();
    const matched = q
      ? items.filter(it => it.value.toLowerCase().includes(q) || it.label.toLowerCase().includes(q))
      : items;

    const menu = document.createElement('div');
    menu.className = 'ps-menu ps-combo-menu open';
    menu.setAttribute('role', 'listbox');
    menu.addEventListener('click', (ev) => ev.stopPropagation());

    const listWrap = document.createElement('div');
    listWrap.className = 'ps-menu-list';

    if (!matched.length) {
      const emptyEl = document.createElement('div');
      emptyEl.className = 'ps-menu-empty';
      emptyEl.textContent = _tSel('ไม่พบรายการที่ตรงกัน (พิมพ์ค่าเองได้เลย)');
      listWrap.appendChild(emptyEl);
    } else {
      const curVal = (inp.value || '').trim();
      matched.forEach((it) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        const isSel = curVal === it.value;
        btn.className = 'ps-opt' + (isSel ? ' selected' : '');
        btn.setAttribute('role', 'option');
        btn.setAttribute('aria-selected', isSel ? 'true' : 'false');
        const showSub = it.label && it.label !== it.value;
        btn.innerHTML = showSub
          ? `<span class="ps-opt-label"><span class="ps-opt-main">${_esc(it.value)}</span><span class="ps-opt-sub">${_esc(_tSel(it.label))}</span></span><i class="ri-check-line ps-check"></i>`
          : `<span class="ps-opt-label">${_esc(_tSel(it.label))}</span><i class="ri-check-line ps-check"></i>`;
        btn.onclick = (ev) => {
          ev.stopPropagation();
          inp.value = it.value;
          closeActiveSelectMenu();
          inp.dispatchEvent(new Event('input', { bubbles: true }));
          inp.dispatchEvent(new Event('change', { bubbles: true }));
        };
        listWrap.appendChild(btn);
      });
    }

    menu.appendChild(listWrap);
    const wrap = inp.closest('.ps-combo-wrap') || inp;
    _positionMenu(menu, wrap, Math.min(matched.length || 1, 9), false);
    document.body.appendChild(menu);
    if (chevBtn) {
      chevBtn.classList.add('open');
      chevBtn.setAttribute('aria-expanded', 'true');
    }
    _activeMenu = menu;
    _activeTrigger = chevBtn || inp;
    _menuOpenedAt = Date.now();
    _wireMenuKeyboard(menu);
  }

  function enhanceDatalistInput(inp) {
    if (!inp || inp.dataset.psComboEnhanced === '1') return;
    const listId = inp.getAttribute('list');
    if (!listId) return;

    inp.dataset.psComboEnhanced = '1';
    inp.dataset.psListId = listId;
    inp.removeAttribute('list'); // Prevent ugly native browser datalist popup
    inp.setAttribute('autocomplete', 'off');

    const wrap = document.createElement('div');
    wrap.className = 'ps-combo-wrap';
    if (inp.style.marginBottom) {
      wrap.style.marginBottom = inp.style.marginBottom;
      inp.style.marginBottom = '0';
    }

    const chev = document.createElement('button');
    chev.type = 'button';
    chev.className = 'ps-combo-chev';
    chev.setAttribute('aria-label', _tSel('เปิดรายการตัวเลือก'));
    chev.setAttribute('aria-expanded', 'false');
    chev.innerHTML = '<i class="ri-arrow-down-s-line"></i>';

    inp.parentNode.insertBefore(wrap, inp);
    wrap.appendChild(inp);
    wrap.appendChild(chev);

    chev.addEventListener('click', (ev) => {
      ev.stopPropagation();
      if (_activeTrigger === chev) {
        closeActiveSelectMenu();
        return;
      }
      openDatalistMenu(inp, chev, '');
    });

    inp.addEventListener('focus', () => {
      if (_activeTrigger !== chev) {
        openDatalistMenu(inp, chev, '');
      }
    });

    inp.addEventListener('input', () => {
      openDatalistMenu(inp, chev, inp.value);
    });
  }

  window.syncPrismaSelect = function (selOrId) {
    const sel = typeof selOrId === 'string' ? document.getElementById(selOrId) : selOrId;
    if (!sel) return;
    if (sel.dataset.psEnhanced === '1' && typeof sel._psSync === 'function') {
      sel._psSync();
    } else {
      enhanceSelect(sel);
    }
  };

  window.closePrismaSelectMenu = closeActiveSelectMenu;

  window.refreshAllCustomSelects = function () {
    document.querySelectorAll('select').forEach(sel => {
      if (sel.dataset.psEnhanced === '1' && typeof sel._psSync === 'function') {
        sel._psSync();
      } else {
        enhanceSelect(sel);
      }
    });
    document.querySelectorAll('input[list]').forEach(enhanceDatalistInput);
  };

  document.addEventListener('click', (e) => {
    if (_activeMenu && !_activeMenu.contains(e.target) && (!e.target.closest || !e.target.closest('.ps-combo-wrap'))) {
      closeActiveSelectMenu();
    }
  });
  window.addEventListener('resize', closeActiveSelectMenu);
  window.addEventListener('scroll', (e) => {
    if (!_activeMenu) return;
    if (Date.now() - _menuOpenedAt < 220) return;
    if (!_activeMenu.contains(e.target)) closeActiveSelectMenu();
  }, true);

  // Enhance on load + watch for dynamically inserted selects & datalist inputs
  let _obsTimer = null;
  const domObs = new MutationObserver(() => {
    if (_obsTimer) return;
    _obsTimer = setTimeout(() => {
      _obsTimer = null;
      document.querySelectorAll('select:not([data-ps-enhanced="1"])').forEach(enhanceSelect);
      document.querySelectorAll('input[list]:not([data-ps-combo-enhanced="1"])').forEach(enhanceDatalistInput);
    }, 140);
  });
  setTimeout(() => {
    window.refreshAllCustomSelects();
    domObs.observe(document.body, { childList: true, subtree: true });
  }, 100);

  // Periodic light sync for JS code that sets sel.value directly without dispatching 'change'
  setInterval(() => {
    if (document.hidden) return;
    document.querySelectorAll('select[data-ps-enhanced="1"]').forEach(sel => {
      if (typeof sel._psSync === 'function') sel._psSync();
    });
  }, 2500);
})();
