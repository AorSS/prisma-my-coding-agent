/* Prisma Helper: Fuzzy Settings Search & AI Prompt Polish */
/* === PRISMA v182: COMPACT COLLAPSIBLE 3D SEARCH & MODEL OVERFLOW MENU === */
/* === PRISMA v185: UNIVERSAL GOOGLE/ANDROID-STYLE FUZZY SEARCH & AI GRAMMAR/PROMPT POLISH === */
function _normSearchLoose(s) {
  return String(s || '')
    .toLowerCase()
    .normalize('NFC')
    .replace(/[\u0E47-\u0E4E\u0E31\u0E34-\u0E3A]/g, '')
    .replace(/[^a-z0-9\u0E00-\u0E7F]+/g, ' ')
    .trim();
}

function _levenshteinBounded(a, b, maxD) {
  const la = a.length, lb = b.length;
  if (Math.abs(la - lb) > maxD) return maxD + 1;
  let prev = new Array(lb + 1);
  let curr = new Array(lb + 1);
  for (let j = 0; j <= lb; j++) prev[j] = j;
  for (let i = 1; i <= la; i++) {
    curr[0] = i;
    let rowMin = i;
    for (let j = 1; j <= lb; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let val = Math.min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        val = Math.min(val, (i === 2 ? j - 2 : prev[j - 1]) + 1);
      }
      curr[j] = val;
      if (val < rowMin) rowMin = val;
    }
    if (rowMin > maxD) return maxD + 1;
    const tmp = prev; prev = curr; curr = tmp;
  }
  return prev[lb];
}

function _tokenFuzzyScore(tok, rawTarget, looseTarget, looseWords) {
  if (!tok) return 0;
  if (rawTarget.includes(tok)) return 100;
  const lt = _normSearchLoose(tok).replace(/\s+/g, '');
  if (!lt) return 0;
  if (looseTarget.includes(lt)) return 88;
  let qi = 0;
  for (let i = 0; i < looseTarget.length && qi < lt.length; i++) {
    if (looseTarget[i] === lt[qi]) qi++;
  }
  if (qi === lt.length && lt.length >= 2) return 70;
  const maxD = lt.length >= 6 ? 2 : (lt.length >= 3 ? 1 : 0);
  if (maxD > 0) {
    let best = 0;
    for (let w of looseWords) {
      if (!w) continue;
      if (w.length <= lt.length + maxD) {
        const d = _levenshteinBounded(lt, w, maxD);
        if (d <= maxD) best = Math.max(best, 78 - d * 18);
      } else {
        const winLen = lt.length;
        for (let k = 0; k <= w.length - winLen; k += Math.max(1, Math.floor(winLen / 3))) {
          const d = _levenshteinBounded(lt, w.slice(k, k + winLen), maxD);
          if (d <= maxD) { best = Math.max(best, 72 - d * 18); break; }
        }
      }
    }
    if (best > 0) return best;
  }
  return 0;
}

function prismaFuzzyScore(query, target) {
  const qRaw = String(query || '').trim().toLowerCase();
  if (!qRaw) return 1;
  const tRaw = String(target || '').toLowerCase();
  if (!tRaw) return 0;
  if (tRaw === qRaw) return 120;
  if (tRaw.includes(qRaw)) return 105;
  const tLoose = _normSearchLoose(tRaw);
  const tWords = tLoose.split(/\s+/).filter(Boolean);
  const tokens = qRaw.split(/\s+/).filter(Boolean);
  let total = 0, matched = 0;
  for (const tok of tokens) {
    const sc = _tokenFuzzyScore(tok, tRaw, tLoose, tWords);
    if (sc > 0) { total += sc; matched++; }
  }
  if (matched === 0) return 0;
  if (tokens.length <= 2 && matched < tokens.length) return 0;
  if (tokens.length >= 3 && matched < Math.ceil(tokens.length * 0.65)) return 0;
  return Math.round(total / tokens.length) + (matched === tokens.length ? 15 : 0);
}

function prismaHighlightMatch(text, query) {
  const raw = String(text || '');
  const q = String(query || '').trim();
  if (!q) return escapeHtml(raw);
  const tokens = Array.from(new Set(q.split(/\s+/).map(t => t.trim()).filter(t => t.length >= 1))).sort((a, b) => b.length - a.length);
  if (!tokens.length) return escapeHtml(raw);
  const escRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const re = new RegExp('(' + tokens.map(escRe).join('|') + ')', 'gi');
  let out = '';
  let lastIdx = 0;
  let m;
  while ((m = re.exec(raw)) !== null) {
    if (m.index > lastIdx) out += escapeHtml(raw.slice(lastIdx, m.index));
    out += '<mark class="prisma-hl">' + escapeHtml(m[0]) + '</mark>';
    lastIdx = re.lastIndex;
    if (m[0].length === 0) break;
  }
  if (lastIdx < raw.length) out += escapeHtml(raw.slice(lastIdx));
  return out;
}

let _smDeepSearchMatches = [];

const _SM_PANE_ALIASES = {
  models: 'model models ai api key provider fallback rotation clone gemini openai claude deepseek qwen ollama โมเดล คีย์',
  profiles: 'profile profiles voice audio mic speaker aec asr avatar color language sprache stimme โปรไฟล์ เสียง ไมค์ ลำโพง อวตาร',
  bots: 'bot bots channel telegram line facebook messenger webhook บอท ช่องทาง',
  mcp: 'mcp server servers tool tools protocol เครื่องมือ',
  tunnel: 'tunnel proxy ngrok cloudflare domain reverse url ทันเนล พร็อกซี',
  notifications: 'notifications alert sound chime voice tts browser chrome android แจ้งเตือน เสียง กระดิ่ง พูด',
  autostart: 'autostart auto start cron schedule job restart boot อัตโนมัติ รีสตาร์ต',
  security: 'security token quota timeout limit shell permission file safety kontingent sicherheit โควตา ความปลอดภัย',
  update: 'update backup restore snapshot cloud gdrive github yaml translator logs system dev อัปเดต สำรอง บันทึก',
  about: 'about docs documentation manual blueprint architecture tools developer license author readme changelog เกี่ยวกับ เอกสาร คู่มือ ลิขสิทธิ์ ผู้พัฒนา',
};

function _smExtraKeywords(el, paneId) {
  const parts = [_SM_PANE_ALIASES[paneId] || ''];
  if (el) {
    const id = el.id || '';
    if (id) parts.push(id.replace(/([a-z])([A-Z])/g, '$1 $2'));
    if (el.querySelector && el.querySelector('#smMountVoice, [id*="voice" i], [id*="Voice"]')) {
      parts.push('voice audio mic speaker aec echo sprache stimme โหมดเสียง ตั้งค่าเสียง เสียง');
    }
    if (el.querySelector && el.querySelector('#smMountAvatar')) {
      parts.push('avatar icon color profile รูปโปรไฟล์ สีประจำตัว');
    }
    if (el.querySelector && el.querySelector('#smMountYaml')) {
      parts.push('yaml config translator translators 14 translators');
    }
  }
  return parts.join(' ');
}

function _getSettingsPaneTitle(paneId, paneEl) {
  const navBtn = document.querySelector(`#smSidebarNav .sm-nav-btn[data-sm-pane="${paneId}"]`);
  if (navBtn && navBtn.textContent.trim()) return navBtn.textContent.trim();
  const h = paneEl && paneEl.querySelector('.sm-pane-head h3, .sm-pane-head h2');
  return (h && h.textContent.trim()) || paneId;
}

function clearSettingsSearchFocus() {
  document.querySelectorAll('#smContentArea .sm-search-dimmed').forEach(el => el.classList.remove('sm-search-dimmed'));
  document.querySelectorAll('#smContentArea .prisma-search-spotlight').forEach(el => el.classList.remove('prisma-search-spotlight'));
  const bar = document.getElementById('smSearchFocusBar');
  if (bar) bar.remove();
}

function _filterSettingsSidebarByQuery(q, paneScoreMap) {
  const nav = document.getElementById('smSidebarNav');
  if (!nav) return;
  const btns = Array.from(nav.querySelectorAll('.sm-nav-btn'));
  const labels = Array.from(nav.querySelectorAll('.sm-nav-label'));
  if (!q) {
    btns.forEach(b => { b.style.display = ''; b.style.order = ''; });
    labels.forEach(l => { l.style.display = ''; });
    return;
  }
  labels.forEach(l => { l.style.display = 'none'; });
  btns.forEach((b, idx) => {
    const pid = b.getAttribute('data-sm-pane') || '';
    const directSc = prismaFuzzyScore(q, (b.textContent || '') + ' ' + (_SM_PANE_ALIASES[pid] || ''));
    const bestSc = Math.max(directSc, paneScoreMap[pid] || 0);
    if (bestSc > 0) {
      b.style.display = '';
      b.style.order = String(1000 - Math.min(999, bestSc) + idx * 0.001 | 0);
    } else {
      b.style.display = 'none';
      b.style.order = '';
    }
  });
}

function onSettingsFuzzySearch(query) {
  const box = document.getElementById('smSearchResults');
  if (!box) return;
  const q = String(query || '').trim();
  if (!q) {
    _smDeepSearchMatches = [];
    _filterSettingsSidebarByQuery('', {});
    clearSettingsSearchFocus();
    if (document.activeElement && document.activeElement.id === 'smSearchInput') {
      renderSettingsSearchHistory();
    } else {
      box.classList.remove('open');
      box.innerHTML = '';
    }
    return;
  }
  if (typeof initSettingsModalLayout === 'function') initSettingsModalLayout();

  const items = [];
  const paneScoreMap = {};
  const seenKeys = new Set();

  document.querySelectorAll('#settingsModalOverlay .sm-pane').forEach(pane => {
    const paneId = (pane.id || '').replace(/^sm-pane-/, '');
    const paneTitle = _getSettingsPaneTitle(paneId, pane);

    // 1. Index every <details.st-acc> accordion section
    pane.querySelectorAll('details.st-acc').forEach(det => {
      const sumTxt = (det.querySelector('summary')?.textContent || '').trim();
      if (!sumTxt) return;
      const accKw = _smExtraKeywords(det, paneId);
      const sc = prismaFuzzyScore(q, `${sumTxt} ${paneTitle} ${accKw}`) + (prismaFuzzyScore(q, sumTxt) > 0 ? 25 : 0);
      if (sc > 0) {
        const key = `${paneId}|acc|${sumTxt}`;
        if (!seenKeys.has(key)) {
          seenKeys.add(key);
          items.push({ sc, paneId, paneTitle, title: sumTxt, sub: paneTitle, targetEl: det, detailsEl: det, cardEl: det, kind: 'accordion' });
          paneScoreMap[paneId] = Math.max(paneScoreMap[paneId] || 0, sc);
        }
      }
    });

    // 2. Index every .card AND every sub-field (.field label, checkbox row, button) inside it
    pane.querySelectorAll('.card').forEach(card => {
      const detParent = card.closest('details.st-acc');
      const accTitle = detParent ? (detParent.querySelector('summary')?.textContent || '').trim() : '';
      const cTitle = (card.querySelector('.card-title, .card-head')?.textContent || accTitle || '').trim().split('\n')[0].trim();
      const cardLabels = Array.from(card.querySelectorAll('label')).map(l => l.textContent.trim()).join(' ');
      const cardKw = _smExtraKeywords(card, paneId);
      const cardSc = prismaFuzzyScore(q, `${cTitle} ${accTitle} ${paneTitle} ${cardLabels} ${cardKw}`) + (prismaFuzzyScore(q, cTitle) > 0 ? 22 : 0);
      if (cardSc > 0 && cTitle) {
        const key = `${paneId}|card|${cTitle}`;
        if (!seenKeys.has(key)) {
          seenKeys.add(key);
          items.push({
            sc: cardSc,
            paneId,
            paneTitle,
            title: cTitle,
            sub: accTitle && accTitle !== cTitle ? `${paneTitle} › ${accTitle}` : paneTitle,
            targetEl: card,
            detailsEl: detParent,
            cardEl: card,
            kind: 'card',
          });
          paneScoreMap[paneId] = Math.max(paneScoreMap[paneId] || 0, cardSc);
        }
      }

      // Deep sub-fields inside card (Android OS sub-setting precision!)
      card.querySelectorAll('.field, label.row, label.pop-check').forEach(fld => {
        const lblEl = fld.tagName === 'LABEL' ? fld : fld.querySelector('label');
        const lblTxt = (lblEl ? lblEl.textContent : fld.textContent || '').trim().replace(/\s+/g, ' ');
        if (!lblTxt || lblTxt.length < 2 || lblTxt.length > 90) return;
        const directSc = prismaFuzzyScore(q, lblTxt);
        if (directSc <= 0) return;
        const sc = directSc + 40; // Sub-setting exact/fuzzy match ranks highest!
        const key = `${paneId}|fld|${cTitle}|${lblTxt}`;
        if (!seenKeys.has(key)) {
          seenKeys.add(key);
          const crumb = [paneTitle, cTitle].filter(Boolean).join(' › ');
          items.push({
            sc,
            paneId,
            paneTitle,
            title: lblTxt,
            sub: crumb,
            targetEl: fld,
            detailsEl: detParent,
            cardEl: card,
            kind: 'field',
          });
          paneScoreMap[paneId] = Math.max(paneScoreMap[paneId] || 0, sc);
        }
      });
    });
  });

  items.sort((a, b) => b.sc - a.sc);
  _filterSettingsSidebarByQuery(q, paneScoreMap);
  _smDeepSearchMatches = items.slice(0, 12);

  if (!_smDeepSearchMatches.length) {
    const emptyMsg = _gsTr('ไม่พบการตั้งค่าที่ตรงกับคำค้น');
    box.innerHTML = `<div style="font-size:12px;color:var(--text-3);padding:10px 12px;text-align:center">${escapeHtml(emptyMsg)}</div>`;
  } else {
    box.innerHTML = _smDeepSearchMatches.map((it, idx) => {
      const icon = it.kind === 'field' ? 'ri-equalizer-line' : (it.kind === 'accordion' ? 'ri-folder-open-line' : 'ri-settings-4-line');
      return `
      <button type="button" class="sm-search-item" onclick="jumpToSettingsMatchIdx(${idx})">
        <span class="sm-search-item-ico" aria-hidden="true"><i class="${icon}"></i></span>
        <span class="sm-search-item-body">
          <span class="sm-search-item-title">${prismaHighlightMatch(it.title, q)}</span>
          <span class="sm-search-item-sub">${prismaHighlightMatch(it.sub, q)}</span>
        </span>
      </button>`;
    }).join('');
  }
  box.classList.add('open');
}

function jumpToSettingsMatchIdx(idx) {
  const it = _smDeepSearchMatches[idx];
  if (!it) return;
  const box = document.getElementById('smSearchResults');
  if (box) box.classList.remove('open');
  const qVal = (document.getElementById('smSearchInput')?.value || '').trim();
  if (qVal) saveSettingsSearchHistory(qVal);
  const navBtn = document.querySelector(`#smSidebarNav .sm-nav-btn[data-sm-pane="${it.paneId}"]`);
  if (typeof switchSettingsPane === 'function') switchSettingsPane(it.paneId, navBtn);

  setTimeout(() => {
    clearSettingsSearchFocus();
    const pane = document.getElementById('sm-pane-' + it.paneId);
    if (!pane) return;

    // 1. Auto-expand target accordion AND collapse/dim unrelated siblings (Android OS Focus View!)
    if (it.detailsEl) {
      it.detailsEl.open = true;
    }
    const targetCard = it.cardEl || it.targetEl;
    const topTargetBlock = it.detailsEl || (targetCard && targetCard.closest('.card')) || targetCard;
    if (topTargetBlock) {
      pane.querySelectorAll('details.st-acc').forEach(d => {
        if (d !== it.detailsEl) {
          d.open = false;
          d.classList.add('sm-search-dimmed');
        }
      });
      pane.querySelectorAll('.card').forEach(c => {
        if (c !== targetCard && (!it.detailsEl || !it.detailsEl.contains(c))) {
          c.classList.add('sm-search-dimmed');
        }
      });
      // Inject crisp 1-tap "Show all settings in this pane" banner at top of pane
      const bar = document.createElement('div');
      bar.id = 'smSearchFocusBar';
      bar.className = 'sm-search-focus-bar';
      bar.innerHTML = `<span><i class="ri-focus-3-line"></i> ${escapeHtml(_gsTr('กำลังโฟกัส'))}: <b>${escapeHtml(it.title)}</b></span>` +
        `<button type="button" class="btn btn-ghost btn-xs" onclick="clearSettingsSearchFocus()">${escapeHtml(_gsTr('แสดงทั้งหมด'))}</button>`;
      pane.insertBefore(bar, pane.firstChild);
    }

    // 2. Smooth-scroll directly to exact field/card + Android-style spotlight pulse
    const scrollEl = it.targetEl || targetCard;
    if (scrollEl) {
      scrollEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
      scrollEl.classList.add('prisma-search-spotlight');
      const focusable = scrollEl.querySelector('input:not([type="hidden"]), select, textarea');
      if (focusable && it.kind === 'field') {
        try { focusable.focus({ preventScroll: true }); } catch (_) {}
      }
      setTimeout(() => scrollEl.classList.remove('prisma-search-spotlight'), 2600);
    }
  }, 90);
}

function jumpToSettingsMatch(paneId, cardTitle) {
  const foundIdx = _smDeepSearchMatches.findIndex(x => x.paneId === paneId && x.title.includes(cardTitle));
  if (foundIdx >= 0) { jumpToSettingsMatchIdx(foundIdx); return; }
  const box = document.getElementById('smSearchResults');
  if (box) box.classList.remove('open');
  const navBtn = document.querySelector(`#smSidebarNav .sm-nav-btn[data-sm-pane="${paneId}"]`);
  if (typeof switchSettingsPane === 'function') switchSettingsPane(paneId, navBtn);
  setTimeout(() => {
    const pane = document.getElementById('sm-pane-' + paneId);
    if (!pane) return;
    const card = Array.from(pane.querySelectorAll('.card')).find(c => (c.querySelector('.card-title')?.textContent || '').includes(cardTitle));
    if (card) {
      const det = card.closest('details.st-acc');
      if (det) det.open = true;
      card.scrollIntoView({ behavior: 'smooth', block: 'center' });
      card.classList.add('prisma-search-spotlight');
      setTimeout(() => card.classList.remove('prisma-search-spotlight'), 2200);
    }
  }, 80);
}

let _polishOptionsCache = [];
function closePrismaPolishModal() {
  const m = document.getElementById('prismaPolishModal');
  if (m) m.classList.remove('open');
}
function applyPolishedPrompt(idx) {
  const opt = _polishOptionsCache[idx];
  const inp = document.getElementById('chatInput');
  if (opt && inp) {
    inp.value = opt.text || '';
    inp.dispatchEvent(new Event('input'));
    inp.focus();
    toast('Inserted polished text into chat input', 'ok');
  }
  closePrismaPolishModal();
}
function copyPolishedPrompt(idx) {
  const item = _polishOptionsCache[idx];
  if (!item) return;
  if (typeof copyText === 'function') copyText(String(item.text || ''), 'คัดลอกข้อความที่ปรับปรุงแล้ว');
}
function handlePolishBoxKeydown(ev, el) {
  if ((ev.ctrlKey || ev.metaKey) && String(ev.key || '').toLowerCase() === 'a') {
    ev.preventDefault();
    ev.stopPropagation();
    try {
      const sel = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(el);
      sel.removeAllRanges();
      sel.addRange(range);
    } catch (_) {}
  }
}
async function openPrismaPolishModal() {
  const inp = document.getElementById('chatInput');
  const rawText = (inp && inp.value || '').trim();
  if (!rawText) {
    toast('Please type a message before polishing', 'warn');
    return;
  }
  const m = document.getElementById('prismaPolishModal');
  const origEl = document.getElementById('polishOrigPreview');
  const wrap = document.getElementById('polishOptionsWrap');
  if (origEl) origEl.textContent = 'ข้อความเดิม: ' + rawText;
  if (wrap) wrap.innerHTML = '<div class="prisma-polish-loading" style="display:flex;align-items:center;justify-content:center;gap:10px;padding:24px 16px;color:var(--text-2);font-size:13px"><span class="prisma-eq" aria-hidden="true"></span><span class="prisma-shimmer">AI กำลังตรวจคำผิด เรียบเรียง และสร้าง 3 ตัวเลือกให้...</span></div>';
  if (m) m.classList.add('open');
  try {
    const pid = (lastStateCache && lastStateCache.active_profile) || 'prisma';
    const res = await api('/api/chat/polish', { method: 'POST', body: JSON.stringify({ text: rawText, profile_id: pid }) });
    const opts = (res && Array.isArray(res.options)) ? res.options : [];
    _polishOptionsCache = opts;
    if (!opts.length) throw new Error('ไม่ได้รับตัวเลือกจาก AI');
    wrap.innerHTML = opts.map((o, i) => `
      <div class="polish-card">
        <div class="polish-card-head">
          <div>
            <strong style="font-size:12.5px;color:var(--accent)">${i + 1}. ${escapeHtml(o.label)}</strong>
            <div style="font-size:11px;color:var(--text-3)">${escapeHtml(o.desc || '')}</div>
          </div>
          <div class="row" style="gap:6px;flex-shrink:0">
            <button type="button" class="btn btn-secondary btn-xs" onclick="copyPolishedPrompt(${i})"><i class="ri-file-copy-line"></i> คัดลอก</button>
            <button type="button" class="btn btn-primary btn-xs" onclick="applyPolishedPrompt(${i})">ใช้ข้อความนี้</button>
          </div>
        </div>
        <div class="polish-card-text" tabindex="0" onkeydown="handlePolishBoxKeydown(event, this)">${escapeHtml(o.text || '')}</div>
      </div>
    `).join('');
  } catch (e) {
    if (wrap) wrap.innerHTML = `<div style="padding:14px;color:#ef4444;font-size:12.5px">${escapeHtml(e.message || 'ไม่สามารถเชื่อมต่อ AI เพื่อปรับข้อความได้')}</div>`;
  }
}

document.addEventListener('click', (e) => {
  const sr = document.getElementById('smSearchResults');
  if (sr && sr.classList.contains('open') && !e.target.closest('.sm-search-wrap')) {
    sr.classList.remove('open');
  }
});


/* === PRISMA v1.0.0-alpha.1: MS TEAMS-STYLE GLOBAL SCOPED SEARCH === */
let _topGlobalSearchScope = 'all';

function expandTopGlobalSearch() {
  openTopGlobalSearch();
}

function openTopGlobalSearch() {
  const modal = document.getElementById('topGlobalSearchModal');
  const inp = document.getElementById('topGlobalSearchInput');
  if (modal) modal.classList.add('open');
  renderTopGlobalSearch();
  if (inp) setTimeout(() => { inp.focus(); inp.select(); }, 60);
}

function closeTopGlobalSearch() {
  const modal = document.getElementById('topGlobalSearchModal');
  const inp = document.getElementById('topGlobalSearchInput');
  if (modal) modal.classList.remove('open');
  if (inp) inp.blur();
}

function setTopGlobalSearchScope(scope) {
  _topGlobalSearchScope = scope || 'all';
  document.querySelectorAll('#topGlobalSearchScopes .tb-gs-scope').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.scope === _topGlobalSearchScope);
  });
  renderTopGlobalSearch();
  const inp = document.getElementById('topGlobalSearchInput');
  if (inp) inp.focus();
}

function _gsTr(s) {
  return (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function')
    ? window.PrismaI18n.translateText(s) : s;
}

function renderTopGlobalSearch() {
  const box = document.getElementById('topGlobalSearchResults');
  const inp = document.getElementById('topGlobalSearchInput');
  if (!box) return;
  const q = (inp && inp.value || '').trim();
  if (typeof renderTopGlobalSearchHistory === 'function') renderTopGlobalSearchHistory(q);
  const scope = _topGlobalSearchScope || 'all';
  const results = [];
  const scoreFn = (text) => {
    if (!q) return 50;
    if (typeof prismaFuzzyScore === 'function') return prismaFuzzyScore(q, text);
    return String(text || '').toLowerCase().includes(q.toLowerCase()) ? 90 : 0;
  };

  // 1. Rooms
  if (scope === 'all' || scope === 'rooms') {
    const sessions = (typeof lastStateCache !== 'undefined' && lastStateCache && Array.isArray(lastStateCache.sessions))
      ? lastStateCache.sessions : [];
    sessions.forEach(s => {
      const rawTitle = String(s.title || s.id || 'Chat');
      const isVoiceTitle = /^\s*🎙️?\s*/u.test(rawTitle);
      const title = isVoiceTitle ? rawTitle.replace(/^\s*🎙️?\s*/u, '') : rawTitle;
      const sc = scoreFn(title + ' ' + (s.profile || ''));
      if (sc > 0) {
        results.push({
          score: sc + (q ? 4 : 0),
          icon: isVoiceTitle ? 'ri-mic-line' : 'ri-chat-3-line',
          title,
          sub: '@' + (s.profile || 'prisma'),
          badge: _gsTr('ห้องแชท'),
          run: () => { if (typeof switchTopSession === 'function') switchTopSession(s.id); },
        });
      }
    });
  }

  // 2. Messages in active room
  if (scope === 'all' || scope === 'messages') {
    const msgs = (typeof lastStateCache !== 'undefined' && lastStateCache && Array.isArray(lastStateCache.messages))
      ? lastStateCache.messages : [];
    msgs.forEach((m, idx) => {
      const raw = typeof m.content === 'string' ? m.content : '';
      if (!raw) return;
      const sc = q ? scoreFn(raw) : (idx >= msgs.length - 4 ? 30 : 0);
      if (sc > 0) {
        results.push({
          score: sc,
          icon: m.role === 'user' ? 'ri-user-line' : 'ri-sparkling-line',
          title: raw.replace(/\s+/g, ' ').slice(0, 72),
          sub: (m.role === 'user' ? _gsTr('คุณ') : '@' + (lastStateCache.active_profile || 'prisma')) + ' · #' + (idx + 1),
          badge: _gsTr('ข้อความ'),
          run: () => {
            const el = document.querySelector('.msg-card[data-msg-idx="' + idx + '"]');
            if (el) {
              el.scrollIntoView({ behavior: 'smooth', block: 'center' });
              el.style.outline = '2px solid var(--accent)';
              setTimeout(() => { el.style.outline = ''; }, 1800);
            }
          },
        });
      }
    });
  }

  // 3. Settings
  if (scope === 'all' || scope === 'settings') {
    const idxList = (typeof _buildSettingsSearchIndex === 'function') ? _buildSettingsSearchIndex() : [];
    idxList.forEach(it => {
      const sc = scoreFn((it.title || '') + ' ' + (it.keywords || '') + ' ' + (it.tabLabel || ''));
      if (sc > 0) {
        results.push({
          score: sc,
          icon: 'ri-settings-3-line',
          title: _gsTr(it.title || ''),
          sub: _gsTr(it.tabLabel || 'ตั้งค่า'),
          badge: _gsTr('ตั้งค่า'),
          run: () => {
            if (typeof openSettingsModal === 'function') openSettingsModal(it.tab || 'models');
            if (it.cardId && typeof _focusSettingsCard === 'function') {
              setTimeout(() => _focusSettingsCard(it.cardId), 160);
            }
          },
        });
      }
    });
  }

  // 4. Profiles
  if (scope === 'all' || scope === 'profiles') {
    const profs = (typeof profilesCache !== 'undefined' && Array.isArray(profilesCache)) ? profilesCache : [];
    profs.forEach(p => {
      const sc = scoreFn('@' + p.name + ' ' + (p.name || ''));
      if (sc > 0) {
        results.push({
          score: sc + 2,
          icon: 'ri-robot-2-line',
          title: '@' + p.name,
          sub: (p.session_count || 0) + ' ' + _gsTr('ห้อง'),
          badge: _gsTr('โปรไฟล์'),
          run: () => { if (typeof activateProfile === 'function') activateProfile(p.name); },
        });
      }
    });
  }

  results.sort((a, b) => b.score - a.score);
  const top = results.slice(0, 12);
  window._topGlobalSearchActions = top.map(r => r.run);
  if (!top.length) {
    box.innerHTML = `<div class="tb-gs-empty">${escapeHtml(_gsTr('ไม่พบผลลัพธ์ในหมวดนี้'))}</div>`;
    return;
  }
  box.innerHTML = top.map((r, i) => `
    <button type="button" class="tb-gs-item" onclick="if(typeof _runTopGlobalSearchAction==='function'){_runTopGlobalSearchAction(${i});}else{closeTopGlobalSearch();window._topGlobalSearchActions&&window._topGlobalSearchActions[${i}]&&window._topGlobalSearchActions[${i}]();}">
      <span class="tb-gs-item-ic"><i class="${r.icon}"></i></span>
      <span class="tb-gs-item-meta">
        <div class="tb-gs-item-title">${escapeHtml(r.title)}</div>
        <div class="tb-gs-item-sub">${escapeHtml(r.sub || '')}</div>
      </span>
      <span class="tb-gs-badge">${escapeHtml(r.badge)}</span>
    </button>
  `).join('');
}



const _SM_SEARCH_HIST_KEY = 'prisma_sm_search_history';
function _getSettingsSearchHistory() {
  try {
    const arr = JSON.parse(localStorage.getItem(_SM_SEARCH_HIST_KEY) || '[]');
    return Array.isArray(arr) ? arr.filter(x => typeof x === 'string' && x.trim()).slice(0, 6) : [];
  } catch (_) { return []; }
}
function saveSettingsSearchHistory(term) {
  const clean = String(term || '').trim();
  if (!clean) return;
  try {
    const prev = _getSettingsSearchHistory().filter(x => x.toLowerCase() !== clean.toLowerCase());
    prev.unshift(clean);
    localStorage.setItem(_SM_SEARCH_HIST_KEY, JSON.stringify(prev.slice(0, 6)));
  } catch (_) {}
}
function removeSettingsSearchHistoryItem(idx, ev) {
  if (ev) { ev.stopPropagation(); ev.preventDefault(); }
  try {
    const prev = _getSettingsSearchHistory();
    prev.splice(idx, 1);
    localStorage.setItem(_SM_SEARCH_HIST_KEY, JSON.stringify(prev));
  } catch (_) {}
  renderSettingsSearchHistory();
}
function clearSettingsSearchHistory(ev) {
  if (ev) { ev.stopPropagation(); ev.preventDefault(); }
  try { localStorage.removeItem(_SM_SEARCH_HIST_KEY); } catch (_) {}
  const box = document.getElementById('smSearchResults');
  if (box) { box.classList.remove('open'); box.innerHTML = ''; }
}
function applySettingsSearchHistory(idx) {
  const hist = _getSettingsSearchHistory();
  const term = hist[idx];
  const inp = document.getElementById('smSearchInput');
  if (!term || !inp) return;
  inp.value = term;
  onSettingsFuzzySearch(term);
}
function renderSettingsSearchHistory() {
  const box = document.getElementById('smSearchResults');
  if (!box) return;
  const hist = _getSettingsSearchHistory();
  if (!hist.length) {
    box.classList.remove('open');
    box.innerHTML = '';
    return;
  }
  const tr = (s) => (window.PrismaI18n && typeof window.PrismaI18n.translateText === 'function')
    ? window.PrismaI18n.translateText(s) : s;
  box.innerHTML = `
    <div class="sm-search-hist-head">
      <span>${escapeHtml(tr('ประวัติการค้นหาล่าสุด'))}</span>
      <button type="button" class="sm-search-hist-clear" onclick="clearSettingsSearchHistory(event)">${escapeHtml(tr('ล้าง'))}</button>
    </div>` + hist.map((term, i) => `
    <div class="sm-search-hist-row">
      <button type="button" class="sm-search-hist-btn" onclick="applySettingsSearchHistory(${i})">
        <span class="sm-search-item-ico" aria-hidden="true"><i class="ri-history-line"></i></span>
        <span class="sm-search-item-title">${escapeHtml(term)}</span>
      </button>
      <button type="button" class="sm-search-hist-del" onclick="removeSettingsSearchHistoryItem(${i}, event)" aria-label="Remove"><i class="ri-close-line"></i></button>
    </div>`).join('');
  box.classList.add('open');
}
function onSettingsSearchFocus() {
  const inp = document.getElementById('smSearchInput');
  const val = (inp && inp.value || '').trim();
  if (val) {
    onSettingsFuzzySearch(val);
  } else {
    renderSettingsSearchHistory();
  }
}

/* === PRISMA v1.0.0-alpha.1: GLOBAL SEARCH MODAL RECENT HISTORY === */
const _GS_HIST_KEY = 'prisma_global_search_history';
function _getTopGlobalSearchHistory() {
  try {
    const arr = JSON.parse(localStorage.getItem(_GS_HIST_KEY) || '[]');
    return Array.isArray(arr) ? arr.filter(x => typeof x === 'string' && x.trim()).slice(0, 6) : [];
  } catch (_) { return []; }
}
function saveTopGlobalSearchHistory(term) {
  const clean = String(term || '').trim();
  if (!clean) return;
  try {
    const prev = _getTopGlobalSearchHistory().filter(x => x.toLowerCase() !== clean.toLowerCase());
    prev.unshift(clean);
    localStorage.setItem(_GS_HIST_KEY, JSON.stringify(prev.slice(0, 6)));
  } catch (_) {}
}
function removeTopGlobalSearchHistoryItem(idx, ev) {
  if (ev) { ev.stopPropagation(); ev.preventDefault(); }
  try {
    const prev = _getTopGlobalSearchHistory();
    prev.splice(idx, 1);
    localStorage.setItem(_GS_HIST_KEY, JSON.stringify(prev));
  } catch (_) {}
  renderTopGlobalSearchHistory('');
}
function clearTopGlobalSearchHistory(ev) {
  if (ev) { ev.stopPropagation(); ev.preventDefault(); }
  try { localStorage.removeItem(_GS_HIST_KEY); } catch (_) {}
  renderTopGlobalSearchHistory('');
}
function applyTopGlobalSearchHistory(idx) {
  const hist = _getTopGlobalSearchHistory();
  const term = hist[idx];
  const inp = document.getElementById('topGlobalSearchInput');
  if (!term || !inp) return;
  inp.value = term;
  renderTopGlobalSearch();
  inp.focus();
}
function renderTopGlobalSearchHistory(currentQuery) {
  const wrap = document.getElementById('topGlobalSearchHistory');
  if (!wrap) return;
  const q = String(currentQuery || '').trim();
  const hist = _getTopGlobalSearchHistory();
  if (q || !hist.length) {
    wrap.classList.remove('has-items');
    wrap.innerHTML = '';
    return;
  }
  wrap.innerHTML = `
    <div class="tb-gs-history-head">
      <span>${escapeHtml(_gsTr('ประวัติการค้นหาล่าสุด'))}</span>
      <button type="button" class="tb-gs-history-clear" onclick="clearTopGlobalSearchHistory(event)">${escapeHtml(_gsTr('ล้าง'))}</button>
    </div>
    <div class="tb-gs-history-chips">
      ${hist.map((term, i) => `
        <span class="tb-gs-history-chip">
          <button type="button" class="tb-gs-history-chip-btn" onclick="applyTopGlobalSearchHistory(${i})"><i class="ri-history-line"></i><span>${escapeHtml(term)}</span></button>
          <button type="button" class="tb-gs-history-chip-del" onclick="removeTopGlobalSearchHistoryItem(${i}, event)" aria-label="Remove"><i class="ri-close-line"></i></button>
        </span>`).join('')}
    </div>`;
  wrap.classList.add('has-items');
}
function _runTopGlobalSearchAction(idx) {
  const inp = document.getElementById('topGlobalSearchInput');
  const q = (inp && inp.value || '').trim();
  if (q) saveTopGlobalSearchHistory(q);
  closeTopGlobalSearch();
  if (window._topGlobalSearchActions && window._topGlobalSearchActions[idx]) {
    window._topGlobalSearchActions[idx]();
  }
}
