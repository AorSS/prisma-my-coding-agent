/* Modular part 2 extracted from components/markdown-renderer.js */
function toggleMermaidView(mId, btn) {
  const renderEl = document.getElementById(mId);
  if (!renderEl) return;
  const srcEl = document.getElementById(renderEl.dataset.mermaidSrcId || '');
  if (!srcEl) return;
  const showingCode = srcEl.style.display !== 'none';
  if (showingCode) {
    srcEl.style.display = 'none';
    renderEl.style.display = 'flex';
    if (btn) btn.textContent = 'ดูโค้ด';
  } else {
    srcEl.style.display = 'block';
    renderEl.style.display = 'none';
    if (btn) btn.textContent = 'ดูแผนผัง';
  }
}

function downloadMermaidSvg(mId) {
  const renderEl = document.getElementById(mId);
  const svg = renderEl ? renderEl.querySelector('svg') : null;
  if (!svg) { toast('ยังไม่มีแผนผัง SVG สำหรับดาวน์โหลด', 'err'); return; }
  const blob = new Blob([svg.outerHTML], { type: 'image/svg+xml;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `prisma-diagram-${Date.now()}.svg`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  toast('ดาวน์โหลดแผนผัง SVG แล้ว', 'ok');
}

function _formatInlineMd(s, foundUrls) {
  const placeholders = [];
  const stash = (html) => {
    const k = placeholders.length;
    placeholders.push(html);
    return `@@MDPH_${k}@@`;
  };
  let out = s.replace(/`([^`]+)`/g, (_, c) => stash(`<code>${c}</code>`));
  // Interactive action buttons: [btn:Label|Prompt] or [action:Label|Prompt]
  out = out.replace(/\[(?:btn|action):([^|\]]+)\|([^\]]+)\]/gi, (_, label, prompt) => {
    return stash(`<button type="button" class="md-action-btn" onclick="triggerChatPrompt('${encodeURIComponent(prompt.trim())}')">${label.trim()}</button>`);
  });
  // Linked Markdown images: [![alt](imgUrl)](linkUrl)
  out = out.replace(/\[!\[([^\]]*)\]\(\s*([^)\s"]+)(?:\s+(?:&quot;|")([^)"]*)(?:&quot;|"))?\s*\)\]\((https?:\/\/[^)\s]+)\)/g, (m, alt, imgUrl, title, linkUrl) => {
    const cleanImg = _sanitizeMediaUrl(imgUrl);
    if (!cleanImg) return m;
    const safeSrc = escapeHtml(cleanImg);
    return stash(`<span class="md-img-wrap"><a href="${linkUrl}" target="_blank" rel="noopener noreferrer"><img class="md-img" src="${safeSrc}" alt="${alt || 'image'}" title="${title || alt || ''}" loading="lazy" onerror="handleMdImageError(this)"/></a></span>`);
  });
  // Markdown images: ![alt](url) or ![alt](url "title") — supports https://, /api/..., data:image/..., workspace_memory/uploads/...
  out = out.replace(/!\[([^\]]*)\]\(\s*([^)\s"]+)(?:\s+(?:&quot;|")([^)"]*)(?:&quot;|"))?\s*\)/g, (m, alt, url, title) => {
    const cleanUrl = _sanitizeMediaUrl(url);
    if (!cleanUrl) return m;
    const safeSrc = escapeHtml(cleanUrl);
    const caption = (title || '').trim();
    return stash(`<span class="md-img-wrap"><img class="md-img" src="${safeSrc}" alt="${alt || 'image'}" title="${caption || alt || 'คลิกเพื่อขยาย'}" loading="lazy" onclick="openMdImageLightbox(this)" onerror="handleMdImageError(this)"/>${caption ? `<span class="md-img-caption">${caption}</span>` : ''}</span>`);
  });
  // Escaped raw HTML <img> tags (safe extraction of src & alt only)
  out = out.replace(/&lt;img\b([^&]*?)\/?&gt;/gi, (m, attrs) => {
    const srcM = attrs.match(/src\s*=\s*(?:&quot;|"|')([^"'&]+(?:&amp;[^"'&]+)*)(?:&quot;|"|')/i);
    if (!srcM) return m;
    const cleanUrl = _sanitizeMediaUrl(srcM[1]);
    if (!cleanUrl) return m;
    const altM = attrs.match(/alt\s*=\s*(?:&quot;|"|')([^"']*)(?:&quot;|"|')/i);
    const alt = altM ? altM[1] : 'image';
    const safeSrc = escapeHtml(cleanUrl);
    return stash(`<span class="md-img-wrap"><img class="md-img" src="${safeSrc}" alt="${alt}" title="${alt}" loading="lazy" onclick="openMdImageLightbox(this)" onerror="handleMdImageError(this)"/></span>`);
  });
  // Markdown links: [label](https://...)
  out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, (_, label, url) => {
    if (foundUrls && !foundUrls.includes(url)) foundUrls.push(url);
    return stash(`<a class="md-link" href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`);
  });
  // Auto-link bare URLs not already inside href/src
  out = out.replace(/(^|[\s(>])(https?:\/\/[^\s<)"']+)/g, (m, pre, url) => {
    const cleanU = url.replace(/[.,;:!?]+$/, '');
    const trail = url.slice(cleanU.length);
    if (foundUrls && !foundUrls.includes(cleanU)) foundUrls.push(cleanU);
    return `${pre}${stash(`<a class="md-link" href="${cleanU}" target="_blank" rel="noopener noreferrer">${cleanU}</a>`)}${trail}`;
  });
  out = out
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1<em>$2</em>')
    .replace(/~~(.+?)~~/g, '<del>$1</del>');
  placeholders.forEach((pHtml, k) => { out = out.replace(`@@MDPH_${k}@@`, pHtml); });
  return out;
}

function renderMarkdown(text) {
  const blocks = [];
  const foundUrls = [];
  let safe = escapeHtml(String(text || '')).replace(/```([a-zA-Z0-9_+#.-]*)[^\n]*\r?\n([\s\S]*?)```/g, (_, lang, code) => {
    const idx = blocks.length;
    blocks.push({ lang: (lang || 'code').trim(), code: code.replace(/\n$/, '') });
    return `\n@@CODEBLOCK_${idx}@@\n`;
  });

  const lines = safe.split(/\r?\n/);
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const ln = lines[i];
    const trim = ln.trim();
    if (/^@@CODEBLOCK_\d+@@$/.test(trim)) {
      out.push(trim);
      i++;
      continue;
    }
    // Markdown Table: header row with | followed by separator row |---|---|
    if (trim.includes('|') && i + 1 < lines.length && /^\|?[\s:]*-{2,}[\s:]*(?:\|[\s:]*-{2,}[\s:]*)+\|?$/.test(lines[i + 1].trim())) {
      const splitRow = (r) => r.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(c => c.trim());
      const headers = splitRow(lines[i]);
      i += 2;
      const rows = [];
      while (i < lines.length && lines[i].trim().includes('|') && !/^@@CODEBLOCK_\d+@@$/.test(lines[i].trim())) {
        rows.push(splitRow(lines[i]));
        i++;
      }
      const thead = '<thead><tr>' + headers.map(h => `<th>${_formatInlineMd(h, foundUrls)}</th>`).join('') + '</tr></thead>';
      const tbody = '<tbody>' + rows.map(r => '<tr>' + headers.map((_, ci) => `<td>${_formatInlineMd(r[ci] || '', foundUrls)}</td>`).join('') + '</tr>').join('') + '</tbody>';
      out.push(`<div class="md-table-wrap"><table class="md-table">${thead}${tbody}</table></div>`);
      continue;
    }
    // Unordered list
    if (/^[-*]\s+/.test(trim)) {
      const items = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(`<li>${_formatInlineMd(lines[i].trim().replace(/^[-*]\s+/, ''), foundUrls)}</li>`);
        i++;
      }
      out.push(`<ul class="md-list">${items.join('')}</ul>`);
      continue;
    }
    // Ordered list
    if (/^\d+\.\s+/.test(trim)) {
      const items = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(`<li>${_formatInlineMd(lines[i].trim().replace(/^\d+\.\s+/, ''), foundUrls)}</li>`);
        i++;
      }
      out.push(`<ol class="md-list">${items.join('')}</ol>`);
      continue;
    }
    // Blockquote
    if (/^&gt;\s?/.test(trim)) {
      const qLines = [];
      while (i < lines.length && /^&gt;\s?/.test(lines[i].trim())) {
        qLines.push(_formatInlineMd(lines[i].trim().replace(/^&gt;\s?/, ''), foundUrls));
        i++;
      }
      out.push(`<blockquote class="md-quote">${qLines.join('<br/>')}</blockquote>`);
      continue;
    }
    if (/^---+$/.test(trim)) { out.push('<hr class="md-hr"/>'); i++; continue; }
    if (/^####\s+/.test(trim)) { out.push(`<span class="md-h3">${_formatInlineMd(trim.slice(5), foundUrls)}</span>`); i++; continue; }
    if (/^###\s+/.test(trim)) { out.push(`<span class="md-h3">${_formatInlineMd(trim.slice(4), foundUrls)}</span>`); i++; continue; }
    if (/^##\s+/.test(trim)) { out.push(`<span class="md-h2">${_formatInlineMd(trim.slice(3), foundUrls)}</span>`); i++; continue; }
    if (/^#\s+/.test(trim)) { out.push(`<span class="md-h1">${_formatInlineMd(trim.slice(2), foundUrls)}</span>`); i++; continue; }
    if (!trim) { out.push('<br/>'); i++; continue; }
    out.push(_formatInlineMd(ln, foundUrls) + '<br/>');
    i++;
  }

  let resHtml = out.join('').replace(/(<br\/>){3,}/g, '<br/><br/>').replace(/<br\/>$/, '');
  let needsHydrate = false;
  blocks.forEach((b, idx) => {
    const langLower = String(b.lang || '').toLowerCase();
    if (langLower === 'mermaid') {
      needsHydrate = true;
      const mId = 'mmd_' + Math.random().toString(36).slice(2, 9);
      const srcId = 'mmd_src_' + Math.random().toString(36).slice(2, 9);
      const mHtml = `<div class="mermaid-block" data-mermaid-id="${mId}"><div class="mermaid-bar"><span class="mermaid-badge">◇ MERMAID DIAGRAM</span><div class="row" style="gap:4px"><button type="button" class="btn btn-ghost btn-xs" onclick="toggleMermaidView('${mId}', this)">ดูโค้ด</button><button type="button" class="btn btn-ghost btn-xs" onclick="downloadMermaidSvg('${mId}')">SVG</button><button type="button" class="btn btn-ghost btn-xs" onclick="copyCode('${srcId}')">คัดลอก</button></div></div><div class="mermaid-render" id="${mId}" data-mermaid-pending="1" data-mermaid-src-id="${srcId}"><div class="mermaid-loading">กำลังเรนเดอร์แผนผัง Mermaid...</div></div><pre class="mermaid-src" id="${srcId}" style="display:none"><code class="language-mermaid">${b.code}</code></pre></div>`;
      resHtml = resHtml.replace(`@@CODEBLOCK_${idx}@@`, mHtml);
    } else {
      needsHydrate = true;
      const id = 'cb_' + Math.random().toString(36).slice(2, 9);
      const normLang = _normalizeHljsLang(b.lang);
      const langClass = normLang && normLang !== 'plaintext' ? `hljs language-${normLang}` : 'hljs';
      const html = `<div class="code-block"><div class="code-bar"><span class="code-lang-badge">${b.lang || 'code'}</span><button type="button" class="btn btn-ghost btn-xs" onclick="copyCode('${id}')"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg> คัดลอก</button></div><pre class="code-pre"><code id="${id}" class="${langClass}" data-hljs-pending="1">${b.code}</code></pre></div>`;
      resHtml = resHtml.replace(`@@CODEBLOCK_${idx}@@`, html);
    }
  });
  if (needsHydrate) {
    scheduleRichMarkdownHydration();
  }
  // Async OpenGraph Link Preview Cards for external URLs
  const extUrls = foundUrls.filter(u => /^https?:\/\//i.test(u) && !/localhost|127\.0\.0\.1/i.test(u));
  if (extUrls.length) {
    const slotId = 'og_' + Math.random().toString(36).slice(2, 9);
    resHtml += `<div id="${slotId}" class="og-card-slot"></div>`;
    hydrateLinkPreviews(slotId, extUrls);
  }
  return resHtml;
}
function copyCode(id) {
  const el = document.getElementById(id);
  if (el) navigator.clipboard.writeText(el.textContent).then(() => toast('คัดลอกโค้ดแล้ว', 'ok'));
}

