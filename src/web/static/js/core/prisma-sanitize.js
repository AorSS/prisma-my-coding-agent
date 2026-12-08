/* Prisma Central XSS Sanitizer & Safe DOM Helper (v227) */
(function (global) {
  'use strict';

  const ESC_MAP = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
    '`': '&#96;',
  };

  function escapeHtml(str) {
    return String(str == null ? '' : str).replace(/[&<>"'`]/g, (ch) => ESC_MAP[ch] || ch);
  }

  function sanitizeUrl(url) {
    const raw = String(url == null ? '' : url).trim();
    if (!raw) return '';
    if (/^(javascript|vbscript|data:text\/html)/i.test(raw)) return '#blocked-unsafe-url';
    return raw;
  }

  function sanitizeHtml(html) {
    let out = String(html == null ? '' : html);
    // Strip <script>, <iframe>, <object>, <embed> tags and inline on* event handlers from untrusted markup
    out = out.replace(/<\s*(script|iframe|object|embed)\b[^>]*>[\s\S]*?<\s*\/\s*\1\s*>/gi, '');
    out = out.replace(/<\s*(script|iframe|object|embed)\b[^>]*\/?>/gi, '');
    out = out.replace(/\son[a-z]+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi, '');
    out = out.replace(/(href|src)\s*=\s*(["'])\s*javascript:[^"']*\2/gi, '$1=$2#$2');
    return out;
  }

  function safeSetHtml(el, html) {
    if (!el) return;
    el.innerHTML = sanitizeHtml(html);
  }

  global.PrismaSanitize = Object.freeze({
    escapeHtml,
    sanitizeUrl,
    sanitizeHtml,
    safeSetHtml,
  });
})(window);
