/**
 * Reusable UI Component: Multi-Language Switcher (3-Dot Menu Select + Settings Header Popover + Settings Mount)
 * Uses native Prisma CSS theme tokens (--bg-elev, --text, --border-strong, --shadow-lg) for both Light & Dark modes.
 */
(function (global) {
  'use strict';
  global.PrismaUI = global.PrismaUI || {};

  let _lastTargetId = null;
  let _quickPop = null;

  function closeQuickLangMenu() {
    if (_quickPop) {
      _quickPop.remove();
      _quickPop = null;
    }
  }

  function syncSelectEl(id, locale) {
    const sel = document.getElementById(id);
    if (!sel) return;
    if (sel.value !== locale) sel.value = locale;
    if (typeof sel._psSync === 'function') sel._psSync();
  }

  global.togglePrismaQuickLangMenu = function (ev) {
    if (ev && typeof ev.stopPropagation === 'function') ev.stopPropagation();
    const anchor = (ev && ev.currentTarget) || document.getElementById('btnSmQuickLang');
    if (_quickPop) {
      closeQuickLangMenu();
      return;
    }
    if (!anchor || !global.PrismaI18n) return;
    const locales = global.PrismaI18n.availableLocales || [];
    const cur = global.PrismaI18n.locale || 'en';
    const pop = document.createElement('div');
    pop.id = 'prismaQuickLangPop';
    pop.style.cssText =
      'position:fixed;z-index:10050;min-width:210px;max-height:340px;overflow-y:auto;' +
      'background:var(--bg-elev);color:var(--text);' +
      'border:1px solid var(--border-strong);border-radius:var(--radius,12px);' +
      'box-shadow:var(--shadow-lg);padding:6px;display:flex;flex-direction:column;gap:2px;';

    locales.forEach((loc) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      const isCur = loc.code === cur;
      btn.className = 'pop-item';
      btn.style.cssText =
        'display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;' +
        'padding:7px 10px;border:none;border-radius:8px;cursor:pointer;font-size:12.5px;text-align:left;' +
        `background:${isCur ? 'var(--accent-soft,rgba(99,102,241,0.14))' : 'transparent'};` +
        `color:${isCur ? 'var(--accent)' : 'var(--text)'};font-weight:${isCur ? '600' : '400'};`;
      btn.innerHTML = `<span>${loc.name}</span>${isCur ? '<i class="ri-check-line"></i>' : ''}`;
      btn.onclick = (e) => {
        e.stopPropagation();
        closeQuickLangMenu();
        global.PrismaI18n.setLocale(loc.code, true);
      };
      pop.appendChild(btn);
    });

    document.body.appendChild(pop);
    const r = anchor.getBoundingClientRect();
    const w = pop.offsetWidth || 210;
    const left = Math.max(8, Math.min(window.innerWidth - w - 8, r.right - w));
    pop.style.left = left + 'px';
    pop.style.top = (r.bottom + 6) + 'px';
    _quickPop = pop;
  };

  document.addEventListener('click', closeQuickLangMenu);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeQuickLangMenu();
  });

  global.PrismaUI.LanguageSwitcher = {
    async mount(targetId) {
      _lastTargetId = targetId || _lastTargetId;
      const el = document.getElementById(_lastTargetId);
      if (!el || !global.PrismaI18n) return;
      let locales = global.PrismaI18n.availableLocales || [];
      try {
        const res = await fetch('/api/i18n/locales');
        if (res.ok) {
          const data = await res.json();
          if (Array.isArray(data.locales) && data.locales.length) locales = data.locales;
        }
      } catch {}
      const cur = global.PrismaI18n.locale || 'en';
      el.innerHTML = `<select id="prismaLocaleSelect" class="input" style="max-width:260px" onchange="window.PrismaI18n && window.PrismaI18n.setLocale(this.value)">
        ${locales.map((l) => `<option value="${l.code}" ${l.code === cur ? 'selected' : ''}>${l.name}</option>`).join('')}
      </select>`;
      syncSelectEl('moreMenuLangSelect', cur);
    },
  };

  if (global.PrismaI18n && typeof global.PrismaI18n.onChange === 'function') {
    global.PrismaI18n.onChange((locale) => {
      syncSelectEl('prismaLocaleSelect', locale);
      syncSelectEl('moreMenuLangSelect', locale);
    });
  }
})(window);
