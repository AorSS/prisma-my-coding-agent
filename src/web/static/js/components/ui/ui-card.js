/**
 * Reusable UI Component: Card & EmptyState
 */
(function (global) {
  'use strict';
  global.PrismaUI = global.PrismaUI || {};

  global.PrismaUI.Card = function Card({ title = '', subtitle = '', body = '', actions = '' } = {}) {
    const safeTitle = String(title).replace(/[<>&"]/g, '');
    const safeSub = String(subtitle).replace(/[<>&"]/g, '');
    return `<div class="card pui-card" style="margin-bottom:12px">
      ${safeTitle ? `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px"><div><strong style="font-size:13.5px">${safeTitle}</strong>${safeSub ? `<div style="font-size:11.5px;color:var(--text-3)">${safeSub}</div>` : ''}</div><div>${actions}</div></div>` : ''}
      <div class="pui-card-body">${body}</div>
    </div>`;
  };

  global.PrismaUI.EmptyState = function EmptyState({ icon = 'ri-inbox-2-line', title = '', description = '' } = {}) {
    const safeTitle = String(title).replace(/[<>&"]/g, '');
    const safeDesc = String(description).replace(/[<>&"]/g, '');
    return `<div class="pui-empty" style="text-align:center;padding:24px 16px;color:var(--text-3)">
      <i class="${icon}" style="font-size:26px;opacity:0.65;display:block;margin-bottom:6px"></i>
      <div style="font-size:13px;font-weight:600;color:var(--text-2)">${safeTitle}</div>
      ${safeDesc ? `<div style="font-size:12px;margin-top:4px">${safeDesc}</div>` : ''}
    </div>`;
  };
})(window);
