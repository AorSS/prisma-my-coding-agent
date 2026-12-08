/* Prisma Component: Image Gallery Lightbox & File Preview Modal */
let lbDidDrag = false;
let lbDownX = 0;
let lbDownY = 0;
function lbApplyTransform() {
  const img = document.getElementById('lbMainImg');
  if (img) img.style.transform = `translate(${lbPanX}px, ${lbPanY}px) scale(${lbScale})`;
  const lbl = document.getElementById('lbZoomLbl');
  if (lbl) lbl.textContent = Math.round(lbScale * 100) + '%';
}
function lbZoom(delta) {
  lbScale = Math.max(0.5, Math.min(4.0, +(lbScale + delta).toFixed(2)));
  if (lbScale <= 1.0) { lbPanX = 0; lbPanY = 0; }
  lbApplyTransform();
}
function lbResetZoom() { lbScale = 1.0; lbPanX = 0; lbPanY = 0; lbApplyTransform(); }
function lbStep(dir) {
  if (!lbGallery.length) return;
  lbIndex = (lbIndex + dir + lbGallery.length) % lbGallery.length;
  renderLightboxImage();
}
function lbRemoveCurrent() {
  if (!lbIsPending || !lbGallery.length) return;
  const item = lbGallery[lbIndex];
  const origIdx = pendingAttachments.indexOf(item.ref);
  if (origIdx !== -1) pendingAttachments.splice(origIdx, 1);
  renderAttachments();
  lbGallery.splice(lbIndex, 1);
  if (!lbGallery.length) { closePreview(); toast('ลบรูปออกแล้ว', 'info'); return; }
  if (lbIndex >= lbGallery.length) lbIndex = lbGallery.length - 1;
  renderLightboxImage();
  toast('ลบรูปออกแล้ว', 'info');
}
function renderLightboxImage() {
  const cur = lbGallery[lbIndex];
  if (!cur) return;
  lbResetZoom();
  document.getElementById('previewTitle').textContent = `${cur.name} (${cur.mime})`;
  const counter = document.getElementById('previewCounter');
  counter.style.display = lbGallery.length > 1 ? 'inline-flex' : 'none';
  counter.textContent = `รูปที่ ${lbIndex + 1} / ${lbGallery.length}`;
  document.getElementById('lbZoomControls').style.display = 'flex';
  document.getElementById('lbRemoveBtn').style.display = lbIsPending ? 'inline-flex' : 'none';
  const dl = document.getElementById('previewDownload');
  dl.href = cur.url; dl.download = cur.name;

  const body = document.getElementById('previewBody');
  body.innerHTML = '';
  const stage = document.createElement('div');
  stage.className = 'lb-stage';
  if (lbGallery.length > 1) {
    const prev = document.createElement('button'); prev.className = 'lb-nav prev'; prev.textContent = '‹'; prev.title = 'ภาพก่อนหน้า (←)';
    prev.onclick = e => { e.stopPropagation(); lbStep(-1); };
    const next = document.createElement('button'); next.className = 'lb-nav next'; next.textContent = '›'; next.title = 'ภาพถัดไป (→)';
    next.onclick = e => { e.stopPropagation(); lbStep(1); };
    stage.appendChild(prev); stage.appendChild(next);
  }
  stage.style.cursor = 'zoom-out';
  const img = document.createElement('img');
  img.id = 'lbMainImg'; img.src = cur.url; img.draggable = false; img.style.cursor = 'grab';
  img.onerror = () => {
    stage.innerHTML = `<div style="padding:28px 24px;border-radius:14px;background:var(--surface,#181c28);border:1px solid var(--border,rgba(255,255,255,0.12));color:var(--text,#f1f5f9);text-align:center;max-width:360px"><i class="ri-image-line" style="font-size:32px;color:var(--warn,#f59e0b);display:block;margin-bottom:8px"></i><div style="font-weight:600;margin-bottom:4px">ไม่สามารถเปิดดูภาพได้</div><div style="font-size:12.5px;opacity:.75">ไม่พบไฟล์ภาพหรือไฟล์ถูกลบไปแล้ว</div></div>`;
    if (typeof toast === 'function') toast('ไม่สามารถเปิดดูภาพได้ — ไม่พบไฟล์ภาพหรือไฟล์ถูกลบไปแล้ว', 'warn');
  };
  img.ondblclick = e => { e.stopPropagation(); if (lbScale > 1.1) lbResetZoom(); else lbZoom(1.0); };
  img.addEventListener('click', e => e.stopPropagation());
  stage.addEventListener('wheel', e => { e.preventDefault(); lbZoom(e.deltaY < 0 ? 0.2 : -0.2); }, { passive: false });
  img.addEventListener('mousedown', e => {
    e.preventDefault(); lbDragging = true; lbDidDrag = false; lbDownX = e.clientX; lbDownY = e.clientY;
    lbDragStartX = e.clientX - lbPanX; lbDragStartY = e.clientY - lbPanY;
    img.classList.add('dragging');
  });
  stage.addEventListener('click', e => {
    if (lbDidDrag) { lbDidDrag = false; return; }
    if (e.target === stage) closePreview();
  });

  stage.appendChild(img);
  body.appendChild(stage);
  document.getElementById('previewModal').classList.add('open');
}
function openImageGallery(items, startIndex = 0, isPending = false) {
  lbGallery = items; lbIndex = Math.max(0, Math.min(startIndex, items.length - 1)); lbIsPending = isPending;
  renderLightboxImage();
}
async function openPreview(name, url, mime, inlineText) {
  if ((mime || '').startsWith('image/')) {
    openImageGallery([{ name, url, mime }], 0, false);
    return;
  }
  lbGallery = []; lbIsPending = false;
  document.getElementById('previewCounter').style.display = 'none';
  document.getElementById('lbZoomControls').style.display = 'none';
  document.getElementById('previewTitle').textContent = `${name} (${mime})`;
  const dl = document.getElementById('previewDownload');
  dl.href = url; dl.download = name;
  const body = document.getElementById('previewBody');
  body.innerHTML = '';
  if (mime === 'application/pdf') {
    const iframe = document.createElement('iframe'); iframe.src = url; body.appendChild(iframe);
  } else {
    const pre = document.createElement('pre');
    if (inlineText) { pre.textContent = inlineText; }
    else { try { const resp = await fetch(url); if (!resp.ok) throw new Error('HTTP ' + resp.status); pre.textContent = await resp.text(); } catch { pre.textContent = 'ไม่สามารถเปิดดูไฟล์ได้ (ไม่พบไฟล์หรือสิทธิ์ไม่เพียงพอ)'; if (typeof toast === 'function') toast('ไม่สามารถเปิดดูไฟล์ได้', 'warn'); } }
    body.appendChild(pre);
  }
  document.getElementById('previewModal').classList.add('open');
}
function closePreview() { document.getElementById('previewModal').classList.remove('open'); }
document.addEventListener('keydown', e => {
  const modal = document.getElementById('previewModal');
  if (!modal || !modal.classList.contains('open')) return;
  if (e.key === 'Escape') closePreview();
  else if (e.key === 'ArrowLeft' && lbGallery.length > 1) lbStep(-1);
  else if (e.key === 'ArrowRight' && lbGallery.length > 1) lbStep(1);
  else if (e.key === '+' || e.key === '=') lbZoom(0.25);
  else if (e.key === '-') lbZoom(-0.25);
  else if (e.key === '0') lbResetZoom();
});
document.addEventListener('mousemove', e => {
  if (typeof lbDragging !== 'undefined' && lbDragging) {
    if (Math.abs(e.clientX - lbDownX) > 4 || Math.abs(e.clientY - lbDownY) > 4) lbDidDrag = true;
  }
});
(function _bindPreviewBackdropClose() {
  const bind = () => {
    const body = document.getElementById('previewBody');
    const modal = document.getElementById('previewModal');
    if (body && !body.dataset.backdropBound) {
      body.dataset.backdropBound = '1';
      body.addEventListener('click', e => {
        if (lbDidDrag) { lbDidDrag = false; return; }
        if (e.target === body) closePreview();
      });
    }
    if (modal && !modal.dataset.backdropBound) {
      modal.dataset.backdropBound = '1';
      modal.addEventListener('click', e => {
        if (lbDidDrag) { lbDidDrag = false; return; }
        if (e.target === modal) closePreview();
      });
    }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind);
  else setTimeout(bind, 50);
})();

