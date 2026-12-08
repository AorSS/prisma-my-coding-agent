/**
 * Reusable UI Component: Avatar (circular image or initials fallback)
 */
(function (global) {
  'use strict';
  global.PrismaUI = global.PrismaUI || {};

  global.PrismaUI.Avatar = function Avatar({ src = '', name = 'P', color = '#4f46e5', size = 28 } = {}) {
    const safeName = String(name || 'P').replace(/[<>&"]/g, '');
    const initials = safeName.slice(0, 2).toUpperCase();
    if (src) {
      const safeSrc = String(src).replace(/"/g, '&quot;');
      return `<span class="pui-avatar" style="width:${size}px;height:${size}px;border-radius:50%;overflow:hidden;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0"><img src="${safeSrc}" alt="${safeName}" style="width:100%;height:100%;object-fit:cover" /></span>`;
    }
    return `<span class="pui-avatar" style="width:${size}px;height:${size}px;border-radius:50%;background:${color};color:#fff;font-size:${Math.max(10, Math.round(size * 0.42))}px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0">${initials}</span>`;
  };
})(window);
