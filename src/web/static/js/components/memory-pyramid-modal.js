/* Prisma Component: Memory Pyramid (L0-L4) & Anchors Inspector */
function openMemoryInspector() {
  const dr = document.getElementById('rightDrawer');
  if (dr && !dr.classList.contains('open')) toggleDrawer();
  switchDrawer('memory');
}

async function loadMemoryPyramid() {
  const statsEl = document.getElementById('memPyramidStats');
  const ancEl = document.getElementById('memAnchorsList');
  const nodesEl = document.getElementById('memNodesList');
  if (!statsEl || !ancEl || !nodesEl) return;
  try {
    const d = await api('/api/memory/pyramid');
    const c = d.counts || {};
    const lim = d.limits || { l1_max: 6, l2_max: 4, l3_max: 1 };
    statsEl.innerHTML =
      `<div class="mp-stat"><b>L0 สด</b><span>${c.l0_recent || 0}/${lim.l0_keep || 18}</span></div>` +
      `<div class="mp-stat"><b>L1 ละเอียด</b><span>${c.l1_active || 0}/${lim.l1_max}</span></div>` +
      `<div class="mp-stat"><b>L2 บทสรุป</b><span>${c.l2_active || 0}/${lim.l2_max}</span></div>` +
      `<div class="mp-stat"><b>L3 ภาพรวม</b><span>${c.l3_active || 0}/${lim.l3_max}</span></div>` +
      `<div class="mp-stat mp-stat-wide"><b>L4 Permanent SQLite Archive (Uncompressed)</b><span>${c.l4_raw_messages || 0} messages · ${c.l4_archived_nodes || 0} archived</span></div>`;

    const ancs = d.anchors || [];
    if (!ancs.length) {
      ancEl.innerHTML = '<div style="font-size:11.5px;color:var(--text-3);padding:6px 0">ยังไม่มีหมุดความจำ — พิมพ์ด้านบนหรือใช้ /pin ในแชทได้เลย</div>';
    } else {
      ancEl.innerHTML = ancs.map(a =>
        `<div class="mp-card mp-anchor">` +
          `<div class="mp-card-head"><span><i class="ri-star-fill" style="color:var(--amber)"></i> ${escapeHtml(a.id)}</span>` +
          `<button class="icon-btn-xs" onclick="unpinMemoryAnchorUI('${escapeHtml(a.id)}')" title="ถอดหมุด"><i class="ri-close-line"></i></button></div>` +
          `<div class="mp-card-body">${escapeHtml(a.content)}</div>` +
          `${(a.keywords && a.keywords.length) ? `<div class="mp-kws">${a.keywords.map(k => `<span>${escapeHtml(k)}</span>`).join('')}</div>` : ''}` +
        `</div>`
      ).join('');
    }

    const allNodes = []
      .concat((d.l3 || []).map(n => ({ ...n, tier: 'L3 ภาพรวม' })))
      .concat((d.l2 || []).map(n => ({ ...n, tier: 'L2 บทสรุป' })))
      .concat((d.l1 || []).map(n => ({ ...n, tier: 'L1 รายตอน' })));
    if (!allNodes.length) {
      nodesEl.innerHTML = '<div style="font-size:11.5px;color:var(--text-3);padding:6px 0">ยังไม่มีการ์ดสรุป — ระบบจะสร้างอัตโนมัติเมื่อคุยยาวขึ้น หรือกด "บีบอัดตอนนี้"</div>';
    } else {
      const _decLabels = { adopted: 'เลือกใช้จริง', rejected: 'ปัดตก', idea_only: 'เปรียบเทียบ', active: 'กำลังคุย' };
      nodesEl.innerHTML = allNodes.map(n => {
        const dec = n.decision || (n.status === 'active' ? 'active' : 'adopted');
        const decLbl = _decLabels[dec] || 'เลือกใช้จริง';
        const topicHtml = n.topic ? `<div class="mp-topic-row"><span class="mp-topic-lbl">${escapeHtml(n.topic)}</span><span class="mp-dec mp-dec-${escapeHtml(dec)}">${escapeHtml(decLbl)}</span></div>` : `<div class="mp-topic-row"><span class="mp-dec mp-dec-${escapeHtml(dec)}">${escapeHtml(decLbl)}</span></div>`;
        return `<div class="mp-card mp-l${n.level}">` +
          `<div class="mp-card-head"><span class="mp-tier-tag">${escapeHtml(n.tier)} · ${escapeHtml(n.id)}</span><span class="mp-range">msg #${n.start_msg_idx}-#${n.end_msg_idx}</span></div>` +
          topicHtml +
          `<div class="mp-card-body">${escapeHtml(n.summary)}</div>` +
          `${(n.keywords && n.keywords.length) ? `<div class="mp-kws">${n.keywords.map(k => `<span>${escapeHtml(k)}</span>`).join('')}</div>` : ''}` +
        `</div>`;
      }).join('');
    }
  } catch (e) {
    nodesEl.innerHTML = `<div style="font-size:11.5px;color:var(--red)">${escapeHtml(e.message)}</div>`;
  }
}

async function pinNewMemoryAnchor() {
  const inp = document.getElementById('memAnchorInput');
  const kwInp = document.getElementById('memAnchorKw');
  const content = (inp?.value || '').trim();
  if (!content) { toast('Please enter text to pin', 'err'); return; }
  try {
    await api('/api/memory/anchors', {
      method: 'POST',
      body: JSON.stringify({ action: 'pin', title: content.slice(0, 48), content, keywords: (kwInp?.value || '').trim(), always_on: true }),
    });
    if (inp) inp.value = '';
    if (kwInp) kwInp.value = '';
    toast('Pinned permanent memory anchor', 'ok');
    loadMemoryPyramid();
  } catch (e) { toast(e.message, 'err'); }
}

async function unpinMemoryAnchorUI(id) {
  try {
    await api('/api/memory/anchors', { method: 'POST', body: JSON.stringify({ action: 'unpin', anchor_id: id }) });
    toast('Memory anchor unpinned', 'info');
    loadMemoryPyramid();
  } catch (e) { toast(e.message, 'err'); }
}

async function compactPyramidNow() {
  try {
    const r = await api('/api/memory/compact-now', { method: 'POST', body: '{}' });
    toast(r.compacted ? 'Compacted memory into L1–L3 pyramid' : 'Message count is below threshold; no compaction needed', r.compacted ? 'ok' : 'info');
    loadMemoryPyramid();
  } catch (e) { toast(e.message, 'err'); }
}

