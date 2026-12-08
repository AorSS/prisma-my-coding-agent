/**
 * Reusable UI Component: Smart Hover Info Tooltips & Conditional Form Visibility
 */
/* === PRISMA v168: SMART HOVER INFO TOOLTIPS + CONDITIONAL FORM VISIBILITY === */
(function () {
  let _tipEl = null;

  function hideTip() {
    if (_tipEl) { _tipEl.remove(); _tipEl = null; }
  }

  function showTip(anchor, text) {
    if (!anchor || !text) return;
    hideTip();
    const tip = document.createElement('div');
    tip.className = 'pt-tooltip';
    const _trTip = (raw) => {
      if (!(window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function')) return raw;
      return String(raw).split('\n').map(ln => window.PrismaI18n.translateText(ln.replace(/\s+/g, ' ').trim())).join('\n');
    };
    tip.textContent = _trTip(text);
    document.body.appendChild(tip);
    const r = anchor.getBoundingClientRect();
    const tw = tip.offsetWidth || 240;
    const th = tip.offsetHeight || 36;
    let left = r.left + r.width / 2 - tw / 2;
    left = Math.max(10, Math.min(window.innerWidth - tw - 10, left));
    let top = r.top - th - 8;
    if (top < 10) top = r.bottom + 8;
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
    _tipEl = tip;
  }

  // Convert verbose parenthetical notes inside <label> into clean 1-line labels + hover info icon!
  window.enhanceFormLabelsWithTooltips = function () {
    document.querySelectorAll('#settingsModalOverlay .field > label, .card .field > label').forEach(lbl => {
      if (lbl.dataset.ptEnhanced === '1') return;
      if (lbl.querySelector('input')) return;
      const raw = (lbl.textContent || '').trim();
      const m = raw.match(/^(.+?)\s*\(([^()]{4,})\)\s*$/);
      if (!m) return;
      const shortText = m[1].trim();
      const hintText = m[2].trim();
      lbl.dataset.ptEnhanced = '1';
      lbl.textContent = '';
      const span = document.createElement('span');
      span.textContent = shortText;
      span.style.cssText = 'overflow:hidden;text-overflow:ellipsis;white-space:nowrap;';
      const icon = document.createElement('span');
      icon.className = 'pt-info-icon';
      icon.innerHTML = '<i class="ri-information-line"></i>';
      icon.addEventListener('mouseenter', () => showTip(icon, hintText));
      icon.addEventListener('mouseleave', hideTip);
      lbl.appendChild(span);
      lbl.appendChild(icon);

      // Also show tooltip gently when hovering/focusing the sibling input if helpful
      const field = lbl.closest('.field');
      const ctrl = field ? field.querySelector('input, select, textarea, .ps-trigger') : null;
      if (ctrl && !ctrl.dataset.ptBound) {
        ctrl.dataset.ptBound = '1';
        ctrl.addEventListener('focus', () => showTip(icon, hintText));
        ctrl.addEventListener('blur', hideTip);
      }
    });

    // Helper: attach or merge tooltip onto a single (i) icon per heading (zero duplicate icons!)
    const _attachOrMergeTip = (heading, hintText) => {
      const cleanHint = String(hintText || '').replace(/\s+/g, ' ').trim();
      if (!heading || !cleanHint) return;
      const headWrap = heading.closest('.card-head') || heading;
      const existing = headWrap.querySelector('.prisma-info-btn, .pt-info-icon');
      if (existing) {
        const prev = (existing.getAttribute('data-prisma-tip') || '').trim();
        if (!prev.includes(cleanHint)) {
          existing.setAttribute('data-prisma-tip', prev ? (prev + '\n' + cleanHint) : cleanHint);
        }
        return;
      }
      const tipIc = document.createElement('span');
      tipIc.className = 'pt-info-icon';
      tipIc.style.marginLeft = '6px';
      tipIc.setAttribute('data-prisma-tip', cleanHint);
      tipIc.innerHTML = '<i class="ri-information-line"></i>';
      heading.appendChild(tipIc);
    };

    // Collapse parenthetical descriptions inside Settings card titles too (keeps headers ultra-clean!)
    document.querySelectorAll('#settingsModalOverlay .card-head > span:first-child, #settingsModalOverlay .card-title').forEach(el => {
      if (el.dataset.ptTitleDone === '1') return;
      const iconEl = el.querySelector('i[class^="ri-"]');
      const rawTxt = (el.textContent || '').trim();
      const m = rawTxt.match(/^(.+?)\s*\(([^()]{8,})\)\s*$/);
      if (!m) return;
      el.dataset.ptTitleDone = '1';
      el.textContent = '';
      if (iconEl) { el.appendChild(iconEl); el.appendChild(document.createTextNode(' ')); }
      el.appendChild(document.createTextNode(m[1].trim()));
      _attachOrMergeTip(el, m[2].trim());
    });

    // Also collapse verbose paragraph descriptions in Settings Modal headers & cards into sleek hover (i) icons!
    document.querySelectorAll('#settingsModalOverlay .sm-pane-head > p, #settingsModalOverlay .card > p').forEach(p => {
      if (p.dataset.ptCollapsed === '1') return;
      const txt = (p.textContent || '').replace(/\s+/g, ' ').trim();
      if (txt.length < 18) return;
      const parent = p.parentElement;
      const heading = parent ? (parent.querySelector('h3, .card-head > span, .card-title') || parent.firstElementChild) : null;
      if (!heading || heading === p) return;
      p.dataset.ptCollapsed = '1';
      p.style.display = 'none';
      _attachOrMergeTip(heading, txt);
    });
  };

  // Smart conditional field visibility so users only see fields relevant to their chosen mode/provider!
  window.syncSmartFormVisibility = function () {
    const tMode = document.getElementById('tunnelMode');
    const tProv = document.getElementById('tunnelProvider');
    const setFieldVis = (inputId, visible) => {
      const el = document.getElementById(inputId);
      const fld = el ? el.closest('.field') : null;
      if (fld) fld.style.display = visible ? '' : 'none';
    };
    if (tProv) {
      const pv = tProv.value || '';
      setFieldVis('tunnelNgrokDomain', pv === 'ngrok');
      setFieldVis('tunnelNgrokToken', pv === 'ngrok');
      setFieldVis('tunnelCfToken', pv === 'cloudflare_named' || pv === 'cloudflared_token');
    }
    if (tMode) {
      setFieldVis('tunnelStandalonePort', tMode.value === 'standalone');
    }
    const bMode = document.getElementById('botMode');
    if (bMode) {
      setFieldVis('botPublicUrl', bMode.value === 'webhook');
    }
  };

  document.addEventListener('change', (e) => {
    if (e.target && ['tunnelMode', 'tunnelProvider', 'botMode'].includes(e.target.id)) {
      window.syncSmartFormVisibility();
    }
  });
  /* === PRISMA v1.0.0-alpha.1: UNIVERSAL GLOBAL THEMED TOOLTIP ENGINE (ZERO NATIVE BROWSER TOOLTIPS) === */
  let _tipTimer = null;
  let _tipAnchor = null;

  function _clearTipTimer() {
    if (_tipTimer) { clearTimeout(_tipTimer); _tipTimer = null; }
  }

  function _hideGlobalTip() {
    _clearTipTimer();
    _tipAnchor = null;
    hideTip();
  }

  function _upgradeNativeTitles(root) {
    if (!root || !root.querySelectorAll) return;
    root.querySelectorAll('[title]').forEach(el => {
      const tag = (el.tagName || '').toLowerCase();
      if (tag === 'iframe' || tag === 'title' || tag === 'svg') return;
      const val = (el.getAttribute('title') || '').trim();
      el.removeAttribute('title');
      if (val) el.setAttribute('data-prisma-tip', val);
    });
  }
  window.upgradePrismaTooltips = _upgradeNativeTitles;

  function _resolveTipTarget(node) {
    if (!node || node.nodeType !== 1) return null;
    const el = node.closest('[data-prisma-tip], [title]');
    if (!el) return null;
    const tag = (el.tagName || '').toLowerCase();
    if (tag === 'iframe' || tag === 'title' || tag === 'svg') return null;
    if (el.hasAttribute('title')) {
      const v = (el.getAttribute('title') || '').trim();
      el.removeAttribute('title');
      if (v) el.setAttribute('data-prisma-tip', v);
    }
    const txt = (el.getAttribute('data-prisma-tip') || '').trim();
    return txt ? { el, txt } : null;
  }

  document.addEventListener('pointerover', (e) => {
    if (e.pointerType === 'touch') return;
    const hit = _resolveTipTarget(e.target);
    if (!hit) {
      if (_tipAnchor && (!e.target || !_tipAnchor.contains(e.target))) _hideGlobalTip();
      return;
    }
    if (hit.el === _tipAnchor) return;
    _clearTipTimer();
    _tipAnchor = hit.el;
    _tipTimer = setTimeout(() => {
      if (_tipAnchor === hit.el && document.body.contains(hit.el)) {
        showTip(hit.el, hit.txt);
      }
    }, 170);
  }, true);

  document.addEventListener('pointerout', (e) => {
    if (!_tipAnchor) return;
    const rel = e.relatedTarget;
    if (rel && _tipAnchor.contains(rel)) return;
    _hideGlobalTip();
  }, true);

  document.addEventListener('pointerdown', _hideGlobalTip, true);
  document.addEventListener('click', _hideGlobalTip, true);
  document.addEventListener('keydown', _hideGlobalTip, true);
  document.addEventListener('scroll', _hideGlobalTip, true);
  window.addEventListener('blur', _hideGlobalTip);

  let _mutTimer = null;
  if (typeof MutationObserver === 'function' && document.body) {
    const _obs = new MutationObserver(() => {
      if (_mutTimer) return;
      _mutTimer = setTimeout(() => {
        _mutTimer = null;
        _upgradeNativeTitles(document.body);
      }, 180);
    });
    _obs.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['title'] });
  }

  setTimeout(() => {
    _upgradeNativeTitles(document.body);
    window.enhanceFormLabelsWithTooltips();
    window.syncSmartFormVisibility();
  }, 220);
  // Re-run when Settings modal opens or panes switch
  const origOpen = window.openSettingsModal;
  if (typeof origOpen === 'function') {
    window.openSettingsModal = function (...args) {
      const r = origOpen.apply(this, args);
      setTimeout(() => {
        window.enhanceFormLabelsWithTooltips();
        window.syncSmartFormVisibility();
      }, 60);
      return r;
    };
  }
})();
