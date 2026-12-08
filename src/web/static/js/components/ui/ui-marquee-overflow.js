/* ============================================================================
   PRISMA: SEAMLESS 1-WAY CONTINUOUS MARQUEE OVERFLOW ENGINE
   Scrolls truncated/clipped text continuously forward (front wraps to back)
   using a seamless duplicated track (-50% linear infinite), zero reverse bounce.
   ============================================================================ */
(function () {
  const TARGET_SELECTOR = [
    '.ps-opt-label',
    '.ps-val',
    '.session-title-text',
    '.topbar-sess-pill > span',
    '.tb-pill-btn > span',
    '.nav-item > span',
    '.drawer-tab',
    '.stage-tab',
    '.pop-tile > span',
    '.pt-tooltip',
    '.btn > span'
  ].join(', ');

  function applyMarqueeIfOverflow(el) {
    if (!el || el.nodeType !== 1) return;
    if (el.closest && el.closest('#prismaLoaderGrid')) return;
    if (el.querySelector && el.querySelector('input, select, textarea, .prisma-svg-loader')) return;
    if (el.dataset.mqDone === '1') return;

    const diff = el.scrollWidth - el.clientWidth;
    if (diff <= 2 || el.clientWidth <= 0) return;

    const origHtml = el.innerHTML;
    const track = document.createElement('span');
    track.className = 'prisma-mq-track';

    const copy1 = document.createElement('span');
    copy1.className = 'prisma-mq-copy';
    copy1.innerHTML = origHtml;

    const sep1 = document.createElement('span');
    sep1.className = 'prisma-mq-sep';
    sep1.setAttribute('aria-hidden', 'true');
    sep1.innerHTML = '&nbsp;&nbsp;&bull;&nbsp;&nbsp;';

    const copy2 = document.createElement('span');
    copy2.className = 'prisma-mq-copy';
    copy2.setAttribute('aria-hidden', 'true');
    copy2.innerHTML = origHtml;

    const sep2 = document.createElement('span');
    sep2.className = 'prisma-mq-sep';
    sep2.setAttribute('aria-hidden', 'true');
    sep2.innerHTML = '&nbsp;&nbsp;&bull;&nbsp;&nbsp;';

    track.appendChild(copy1);
    track.appendChild(sep1);
    track.appendChild(copy2);
    track.appendChild(sep2);

    el.innerHTML = '';
    el.appendChild(track);
    el.dataset.mqDone = '1';
    el.classList.add('prisma-mq-overflow');

    const halfWidth = Math.max(copy1.scrollWidth + sep1.scrollWidth, el.clientWidth);
    const dur = Math.max(4.5, halfWidth / 34).toFixed(2);
    track.style.setProperty('--mq-dur', `${dur}s`);
  }

  function scanVisibleTargets(root) {
    const scope = root && root.querySelectorAll ? root : document;
    const list = scope.querySelectorAll(TARGET_SELECTOR);
    for (let i = 0; i < list.length; i++) {
      applyMarqueeIfOverflow(list[i]);
    }
  }

  function boot() {
    scanVisibleTargets(document);

    document.addEventListener('pointerenter', (e) => {
      const t = e.target;
      if (!t || !t.closest) return;
      const host = t.closest(TARGET_SELECTOR) || t.closest('button, .ps-opt, .ps-btn, .session-item, .nav-item, .pop-tile');
      if (!host) return;
      if (host.matches && host.matches(TARGET_SELECTOR)) {
        applyMarqueeIfOverflow(host);
      } else {
        const inner = host.querySelectorAll ? host.querySelectorAll(TARGET_SELECTOR) : [];
        for (let i = 0; i < inner.length; i++) applyMarqueeIfOverflow(inner[i]);
      }
    }, true);

    if (typeof MutationObserver !== 'undefined' && document.body) {
      let queued = false;
      const obs = new MutationObserver(() => {
        if (queued) return;
        queued = true;
        requestAnimationFrame(() => {
          queued = false;
          scanVisibleTargets(document);
        });
      });
      obs.observe(document.body, { childList: true, subtree: true });
    }
  }

  window.scanPrismaMarqueeOverflow = scanVisibleTargets;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
