/* Prisma Helper: Unified Diff, Tool Traces & Session Time Formatters */
function renderUnifiedDiffHtml(diffText, title = 'Code Changes') {
  if (!diffText || !diffText.trim()) return '';
  let adds = 0, dels = 0;
  const linesHtml = diffText.split('\n').map(l => {
    if (l.startsWith('+') && !l.startsWith('+++')) { adds++; return `<div class="diff-line diff-add">${escapeHtml(l)}</div>`; }
    if (l.startsWith('-') && !l.startsWith('---')) { dels++; return `<div class="diff-line diff-del">${escapeHtml(l)}</div>`; }
    if (l.startsWith('@@')) return `<div class="diff-line diff-hunk">${escapeHtml(l)}</div>`;
    return `<div class="diff-line diff-ctx">${escapeHtml(l)}</div>`;
  }).join('');
  return `<div class="diff-card"><div class="diff-head"><span>${escapeHtml(title)}</span><span><b style="color:#34d399">+${adds}</b> <b style="color:#fb7185">-${dels}</b></span></div><div class="diff-lines">${linesHtml}</div></div>`;
}

function renderToolTracesHtml(traces) {
  if (!Array.isArray(traces) || !traces.length) return '';
  let html = '<div class="tool-traces-wrap">';
  for (const t of traces) {
    const ok = t.status !== 'error';
    const argsStr = JSON.stringify(t.arguments || {}, null, 2);
    const outStr = String(t.output || '');
    const outId = 'to_' + Math.random().toString(36).slice(2, 8);
    html += `
      <details class="tool-trace-card">
        <summary>
          <span><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="vertical-align:-2px;margin-right:4px;color:var(--accent-2)"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg><b>${escapeHtml(t.name)}</b> <span style="color:var(--text-3)">Step ${t.step || 1}</span></span>
          <span class="row" style="gap:6px">
            <span class="badge ${ok ? 'ok' : 'error'}">${ok ? 'สำเร็จ' : 'ผิดพลาด'}</span>
            <span style="color:var(--text-3)">${t.elapsed_ms || 0} ms</span>
          </span>
        </summary>
        <div class="tool-trace-body">
          <div class="row" style="justify-content:space-between">
            <span style="color:var(--accent-2)">Arguments</span>
            <button class="btn btn-ghost btn-xs" onclick="copyCode('${outId}')">คัดลอก Output</button>
          </div>
          <pre>${escapeHtml(argsStr)}</pre>
          ${t.diff ? renderUnifiedDiffHtml(t.diff, "Diff: " + ((t.arguments && t.arguments.path) || t.name)) : ""}
          <span style="color:var(--green)">Output</span>
          <pre id="${outId}">${escapeHtml(outStr)}</pre>
        </div>
      </details>`;
  }
  html += '</div>';
  return html;
}

function formatSessionTime(isoStr) {
  if (!isoStr) return '';
  const dt = new Date(isoStr);
  if (isNaN(dt.getTime())) return '';
  const now = new Date();
  const diffSec = Math.max(0, Math.floor((now - dt) / 1000));
  if (diffSec < 60) return 'เมื่อสักครู่';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)} นาทีที่แล้ว`;
  if (diffSec < 86400 && dt.getDate() === now.getDate()) return `${Math.floor(diffSec / 3600)} ชม.ที่แล้ว`;
  const yest = new Date(now); yest.setDate(now.getDate() - 1);
  const hh = String(dt.getHours()).padStart(2, '0');
  const mm = String(dt.getMinutes()).padStart(2, '0');
  if (dt.getDate() === yest.getDate() && dt.getMonth() === yest.getMonth() && dt.getFullYear() === yest.getFullYear()) {
    return `เมื่อวาน ${hh}:${mm}`;
  }
  const dd = String(dt.getDate()).padStart(2, '0');
  const mo = String(dt.getMonth() + 1).padStart(2, '0');
  if (dt.getFullYear() === now.getFullYear()) return `${dd}/${mo}`;
  return `${dd}/${mo}/${dt.getFullYear()}`;
}

function formatMsgTime(isoStr) {
  if (!isoStr) return '';
  const dt = new Date(isoStr);
  if (isNaN(dt.getTime())) return '';
  const now = new Date();
  const hh = String(dt.getHours()).padStart(2, '0');
  const mm = String(dt.getMinutes()).padStart(2, '0');
  if (dt.getDate() === now.getDate() && dt.getMonth() === now.getMonth() && dt.getFullYear() === now.getFullYear()) {
    return `${hh}:${mm}`;
  }
  const yest = new Date(now); yest.setDate(now.getDate() - 1);
  if (dt.getDate() === yest.getDate() && dt.getMonth() === yest.getMonth() && dt.getFullYear() === yest.getFullYear()) {
    return `เมื่อวาน ${hh}:${mm}`;
  }
  const dd = String(dt.getDate()).padStart(2, '0');
  const mo = String(dt.getMonth() + 1).padStart(2, '0');
  return `${dd}/${mo} ${hh}:${mm}`;
}

function formatRoomTitleHtml(title, highlightQuery) {
  let raw = String(title || 'แชท');
  const hasPin = /^\s*📌\s*/u.test(raw);
  if (hasPin) raw = raw.replace(/^\s*📌\s*/u, '');
  const hasVoice = /^\s*🎙️?\s*/u.test(raw);
  const clean = hasVoice ? raw.replace(/^\s*🎙️?\s*/u, '') : raw;
  const textHtml = (highlightQuery && typeof prismaHighlightMatch === 'function')
    ? prismaHighlightMatch(clean, highlightQuery)
    : escapeHtml(clean);
  return (hasPin ? '<i class="ri-pushpin-2-fill room-pin-ico" aria-hidden="true"></i>' : '')
    + (hasVoice ? '<i class="ri-mic-line room-voice-ico" aria-hidden="true"></i>' : '')
    + textHtml;
}
window.formatRoomTitleHtml = formatRoomTitleHtml;

function showSessHover(el, s) {
  const card = document.getElementById('sessHoverCard');
  if (!card) return;
  const rect = el.getBoundingClientRect();
  document.getElementById('shcTitle').innerHTML = formatRoomTitleHtml(s.title || 'แชท');
  document.getElementById('shcSummary').textContent = s.summary || 'ยังไม่มีบทสรุปเบื้องหลัง (ระบบจะสรุปและตั้งชื่อให้อัตโนมัติหลังมีการสนทนา)';
  const fullTime = s.updated_at ? new Date(s.updated_at).toLocaleString((window.PrismaI18n && window.PrismaI18n.locale) || 'en-US', { dateStyle: 'medium', timeStyle: 'short' }) : '';
  document.getElementById('shcMeta').innerHTML = `<span>@${escapeHtml(s.profile_id || 'orchestrator')} · ${s.message_count || 0} ข้อความ</span><span>${escapeHtml(fullTime)}</span>`;
  card.style.left = Math.min(window.innerWidth - 305, rect.right + 10) + 'px';
  card.style.top = Math.max(12, Math.min(window.innerHeight - 170, rect.top - 4)) + 'px';
  card.classList.add('show');
}
function hideSessHover() {
  const card = document.getElementById('sessHoverCard');
  if (card) card.classList.remove('show');
}

