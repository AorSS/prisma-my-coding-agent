/**
 * Prisma Markdown, Mermaid, Code Highlighting & Lightbox Renderer Component
 */
function escapeHtml(str) {
  return String(str || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
const _ogPreviewCache = {};
function triggerChatPrompt(encodedPrompt) {
  try {
    const promptTxt = decodeURIComponent(encodedPrompt || '');
    const inp = document.getElementById('chatInput');
    if (inp && promptTxt) {
      inp.value = promptTxt;
      if (typeof sendChat === 'function') sendChat();
    }
  } catch (e) {}
}
function hydrateLinkPreviews(slotId, urls) {
  if (!urls || !urls.length) return;
  setTimeout(async () => {
    const slot = document.getElementById(slotId);
    if (!slot) return;
    const shown = [];
    for (const u of urls.slice(0, 2)) {
      try {
        let info = _ogPreviewCache[u];
        if (!info) {
          info = await api('/api/link-preview?url=' + encodeURIComponent(u));
          _ogPreviewCache[u] = info;
        }
        if (info && info.ok && info.title) {
          const thumb = info.image ? `<img class="og-card-thumb" src="${escapeHtml(info.image)}" alt="" onerror="this.style.display='none'"/>` : '';
          shown.push(`<a class="og-card" href="${escapeHtml(info.url)}" target="_blank" rel="noopener noreferrer">${thumb}<div class="og-card-body"><div class="og-card-site">${escapeHtml(info.site_name || '')}</div><div class="og-card-title">${escapeHtml(info.title)}</div>${info.description ? `<div class="og-card-desc">${escapeHtml(info.description)}</div>` : ''}</div></a>`);
        }
      } catch (e) {}
    }
    if (shown.length && document.getElementById(slotId)) {
      document.getElementById(slotId).innerHTML = shown.join('');
    }
  }, 60);
}
function _sanitizeMediaUrl(rawUrl) {
  let u = String(rawUrl || '').trim().replace(/&amp;/g, '&');
  if (!u) return '';
  if (/^(?:javascript|vbscript):/i.test(u)) return '';
  if (/^workspace_memory\/uploads\//i.test(u)) {
    u = '/api/uploads/' + u.replace(/^workspace_memory\/uploads\//i, '');
  }
  if (/^(?:https?:\/\/|\/|data:image\/(?:png|jpe?g|webp|gif|svg\+xml|bmp);base64,)/i.test(u)) {
    return u;
  }
  return '';
}

function openMdImageLightbox(imgEl) {
  if (!imgEl) return;
  const src = imgEl.getAttribute('src') || '';
  if (!src) return;
  const alt = imgEl.getAttribute('alt') || 'image';
  const container = imgEl.closest('.msg-body, .present-card-rendered') || document;
  const imgs = Array.from(container.querySelectorAll('img.md-img')).map(el => ({
    name: el.getAttribute('alt') || 'image',
    url: el.getAttribute('src') || '',
    mime: 'image/png',
  })).filter(x => x.url);
  const idx = Math.max(0, imgs.findIndex(x => x.url === src));
  if (typeof openImageGallery === 'function' && imgs.length) {
    openImageGallery(imgs, idx, false);
  } else {
    window.open(src, '_blank', 'noopener,noreferrer');
  }
}

function handleMdImageError(imgEl) {
  if (!imgEl || imgEl.dataset.fallbackApplied === '1') return;
  imgEl.dataset.fallbackApplied = '1';
  const src = imgEl.getAttribute('src') || '';
  const alt = imgEl.getAttribute('alt') || 'ไม่พบไฟล์ภาพ';
  const isLocalApi = src.startsWith('/api/') || src.startsWith('blob:') || src.startsWith('data:');
  const el = document.createElement(isLocalApi ? 'button' : 'a');
  el.className = 'md-img-fallback';
  if (isLocalApi) {
    el.type = 'button';
    el.textContent = '⚠️ ไม่พบไฟล์ภาพ: ' + alt;
    el.onclick = () => {
      if (typeof toast === 'function') toast('ไม่สามารถดูภาพได้: ไม่พบไฟล์ภาพนี้ในระบบ', 'warn');
    };
  } else {
    el.href = src;
    el.target = '_blank';
    el.rel = 'noopener noreferrer';
    el.textContent = alt + ' (Click to open original)';
  }
  const wrap = imgEl.closest('.md-img-wrap');
  if (wrap) {
    wrap.innerHTML = '';
    wrap.appendChild(el);
  } else {
    imgEl.replaceWith(el);
  }
}

function _normalizeHljsLang(lang) {
  const raw = String(lang || '').trim().toLowerCase();
  const aliases = {
    py: 'python', py3: 'python', python3: 'python',
    js: 'javascript', jsx: 'javascript', mjs: 'javascript', cjs: 'javascript',
    ts: 'typescript', tsx: 'typescript',
    sh: 'bash', shell: 'bash', zsh: 'bash',
    yml: 'yaml', md: 'markdown',
    htm: 'xml', html: 'xml', svg: 'xml',
    'c++': 'cpp', cc: 'cpp', cxx: 'cpp',
    cs: 'csharp', 'c#': 'csharp',
    rb: 'ruby', rs: 'rust', kt: 'kotlin',
    txt: 'plaintext', text: 'plaintext', plain: 'plaintext', code: 'plaintext',
  };
  return aliases[raw] || raw || 'plaintext';
}

let _richHydrateTimer = null;
let _hljsRetryCount = 0;
let _mermaidRetryCount = 0;

function scheduleRichMarkdownHydration() {
  if (_richHydrateTimer) clearTimeout(_richHydrateTimer);
  _richHydrateTimer = setTimeout(() => {
    _richHydrateTimer = null;
    hydrateCodeBlocks();
    hydrateMermaidDiagrams(false);
  }, 35);
}

function hydrateCodeBlocks() {
  const pending = document.querySelectorAll('code[data-hljs-pending="1"]');
  if (!pending.length) return;
  if (!window.hljs || typeof window.hljs.highlightElement !== 'function') {
    if (_hljsRetryCount < 16) {
      _hljsRetryCount++;
      setTimeout(hydrateCodeBlocks, 250);
    }
    return;
  }
  _hljsRetryCount = 0;
  pending.forEach(el => {
    el.dataset.hljsPending = '0';
    try {
      el.removeAttribute('data-highlighted');
      window.hljs.highlightElement(el);
    } catch (e) {}
  });
}

function _sanitizeMermaidCode(raw) {
  let code = String(raw || '').replace(/\r\n?/g, '\n').trim();
  if (!code) return '';
  // Normalize curly quotes to straight quotes
  code = code.replace(/[“”]/g, '"').replace(/[‘’]/g, "'");
  // Fix LLM typo where <style / <classDef / <linkStyle is glued onto a line or prefixed with '<'
  code = code.replace(/([^\n])\s*<\s*(style|classDef|linkStyle|class|subgraph)\b/gi, '$1\n$2');
  code = code.replace(/^\s*<\s*(style|classDef|linkStyle|class|subgraph|end)\b/gim, '$1');
  // Split multiple style statements accidentally put on the same line (e.g. "color:#fff style End fill:#F44")
  code = code.replace(/([^\n;])\s+(style\s+[A-Za-z0-9_-]+\s+[a-zA-Z-]+\s*:)/g, '$1\n$2');
  // Strip stray trailing '>' on style/classDef lines (e.g. "<style End fill:#F44>")
  code = code.replace(/^(\s*(?:style|classDef|linkStyle)\b[^\n]*?)>\s*$/gim, '$1');
  return code;
}

function _autoHealMermaidCode(raw) {
  let code = _sanitizeMermaidCode(raw);
  // Quote unquoted bracket labels containing tricky chars like () : / & when not already quoted
  code = code.replace(/(\b[A-Za-z0-9_]+)\[([^\]"\n]+)\]/g, (m, id, lbl) => {
    if (/[():/;&]/.test(lbl) && !lbl.startsWith('(') && !lbl.startsWith('/')) {
      return `${id}["${lbl.replace(/"/g, "'")}"]`;
    }
    return m;
  });
  // Quote unquoted diamond labels containing tricky chars
  code = code.replace(/(\b[A-Za-z0-9_]+)\{([^\}"\n]+)\}/g, (m, id, lbl) => {
    if (/[():/;&]/.test(lbl)) {
      return `${id}{"${lbl.replace(/"/g, "'")}"}`;
    }
    return m;
  });
  // Avoid lowercase reserved keyword `end` as bare node ID in style statements
  code = code.replace(/^(\s*style\s+)end(\s+)/gm, '$1End$2');
  return code;
}

function _stripMermaidStyleLines(raw) {
  return _autoHealMermaidCode(raw)
    .split('\n')
    .filter(ln => !/^\s*(?:style|classDef|linkStyle)\b/i.test(ln))
    .join('\n')
    .trim();
}

async function hydrateMermaidDiagrams(forceRerender = false) {
  const sel = forceRerender ? '.mermaid-render[data-mermaid-src-id]' : '.mermaid-render[data-mermaid-pending="1"]';
  const nodes = Array.from(document.querySelectorAll(sel));
  if (!nodes.length) return;
  if (!window.mermaid || typeof window.mermaid.render !== 'function') {
    if (_mermaidRetryCount < 16) {
      _mermaidRetryCount++;
      setTimeout(() => hydrateMermaidDiagrams(forceRerender), 250);
    } else {
      nodes.forEach(el => {
        if (el.dataset.mermaidRendered === '1') return;
        el.dataset.mermaidPending = '0';
        const srcEl = document.getElementById(el.dataset.mermaidSrcId || '');
        el.innerHTML = '<div class="mermaid-err">ไม่สามารถโหลด Mermaid.js ได้ในขณะนี้ — แสดงโค้ดต้นฉบับด้านล่าง</div>';
        if (srcEl) srcEl.style.display = 'block';
      });
    }
    return;
  }
  _mermaidRetryCount = 0;
  const isLight = document.documentElement.getAttribute('data-theme') === 'light';
  try {
    window.mermaid.initialize({
      startOnLoad: false,
      theme: isLight ? 'default' : 'dark',
      securityLevel: 'loose',
      flowchart: { useMaxWidth: true, htmlLabels: true },
      fontFamily: 'Inter, Noto Sans Thai, -apple-system, sans-serif',
    });
  } catch (e) {}

  const _tryRender = async (codeText) => {
    const svgId = 'mmd_svg_' + Math.random().toString(36).slice(2, 10);
    try {
      return await window.mermaid.render(svgId, codeText);
    } catch (err) {
      const stray = document.getElementById('d' + svgId) || document.getElementById(svgId);
      if (stray && stray.parentNode === document.body) stray.remove();
      throw err;
    }
  };

  for (const el of nodes) {
    const srcEl = document.getElementById(el.dataset.mermaidSrcId || '');
    const rawCode = srcEl ? srcEl.textContent.trim() : '';
    el.dataset.mermaidPending = '0';
    if (!rawCode) {
      el.innerHTML = '<div class="mermaid-loading">(ไม่มีโค้ด Mermaid)</div>';
      continue;
    }
    const candidates = [
      { code: _sanitizeMermaidCode(rawCode), healed: false },
      { code: _autoHealMermaidCode(rawCode), healed: true },
      { code: _stripMermaidStyleLines(rawCode), healed: true },
    ];
    let rendered = null;
    let lastErr = null;
    let usedHealed = false;
    const tried = new Set();
    for (const c of candidates) {
      if (!c.code || tried.has(c.code)) continue;
      tried.add(c.code);
      try {
        rendered = await _tryRender(c.code);
        usedHealed = c.healed || (c.code !== rawCode);
        break;
      } catch (err) {
        lastErr = err;
      }
    }
    if (rendered && rendered.svg) {
      el.innerHTML = rendered.svg;
      if (typeof rendered.bindFunctions === 'function') {
        rendered.bindFunctions(el);
      }
      el.dataset.mermaidRendered = '1';
      if (srcEl) srcEl.style.display = 'none';
      if (usedHealed) {
        const block = el.closest('.mermaid-block');
        const badge = block ? block.querySelector('.mermaid-badge') : null;
        if (badge && !badge.querySelector('.mermaid-healed-note')) {
          badge.insertAdjacentHTML('beforeend', '<span class="mermaid-healed-note">· ปรับแก้ไวยากรณ์อัตโนมัติ</span>');
        }
      }
    } else {
      const errMsg = escapeHtml((lastErr && lastErr.message) ? String(lastErr.message).slice(0, 180) : 'Mermaid syntax error');
      el.innerHTML = `<div class="mermaid-err">ไม่สามารถเรนเดอร์แผนผัง Mermaid ได้ (${errMsg}) — แสดงโค้ดต้นฉบับด้านล่าง</div>`;
      if (srcEl) srcEl.style.display = 'block';
    }
  }
}

