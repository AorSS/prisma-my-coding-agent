/**
 * Prisma Shared Helper Utilities (v200)
 * Formatters, safe DOM text/ID helpers, and localStorage wrappers.
 */
(function (global) {
  'use strict';

  const PrismaHelpers = {
    safeJsonParse(raw, fallback = null) {
      try { return JSON.parse(raw); } catch { return fallback; }
    },
    storageGet(key, fallback = '') {
      try {
        const v = localStorage.getItem(key);
        return v === null ? fallback : v;
      } catch { return fallback; }
    },
    storageSet(key, value) {
      try { localStorage.setItem(key, String(value)); } catch {}
    },
    formatShortTime(isoStr) {
      if (!isoStr) return '';
      const d = new Date(isoStr);
      if (Number.isNaN(d.getTime())) return String(isoStr).slice(11, 16) || '';
      return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    },
    clamp(val, min, max) {
      return Math.min(max, Math.max(min, val));
    },
  };

  global.PrismaHelpers = PrismaHelpers;
})(window);
