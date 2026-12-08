/**
 * Reusable UI Component: Badge / Status Pill
 */
(function (global) {
  'use strict';
  global.PrismaUI = global.PrismaUI || {};

  const TONES = {
    neutral: 'background:rgba(148,163,184,0.16);color:var(--text-2,#cbd5e1)',
    success: 'background:rgba(16,185,129,0.16);color:#10b981',
    warning: 'background:rgba(245,158,11,0.16);color:#f59e0b',
    danger: 'background:rgba(239,68,68,0.16);color:#ef4444',
    accent: 'background:rgba(99,102,241,0.18);color:#818cf8',
  };

  global.PrismaUI.Badge = function Badge({ text = '', tone = 'neutral', icon = '' } = {}) {
    const safeText = String(text).replace(/[<>&"]/g, '');
    const style = TONES[tone] || TONES.neutral;
    const iconHtml = icon ? `<i class="${icon}" style="margin-right:4px"></i>` : '';
    return `<span class="pui-badge" style="display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;${style}">${iconHtml}${safeText}</span>`;
  };
})(window);
