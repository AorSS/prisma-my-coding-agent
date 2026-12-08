/* Modular part 4 extracted from views/chat-execution-view.js */
async function createSession() {
  try {
    saveActiveRoomDraft();
    const el = document.getElementById('newSessTitle');
    const title = el.value.trim() || 'New Chat';
    el.value = '';
    const profile_id = document.getElementById('activeProfilePicker').value || 'prisma';
    const ch = (typeof getPrismaClientChannel === 'function') ? getPrismaClientChannel(false) : 'web';
    await api('/api/sessions', { method: 'POST', body: JSON.stringify({ title, profile_id, channel: ch }) });
    switchTab('chat', document.getElementById('navBtnChat'));
    toast('Created new chat room for @' + profile_id, 'ok');
    refreshState();
  } catch (e) { toast(e.message, 'err'); }
}
async function renameSession(id, oldTitle) {
  const next = await prismaDialogPrompt('Rename Chat Room', oldTitle, { placeholder: 'Enter chat room name...' });
  if (!next || !next.trim()) return;
  await api('/api/sessions/' + id, { method: 'PATCH', body: JSON.stringify({ title: next.trim() }) });
  toast('Session renamed', 'ok');
  refreshState();
}
async function pinSession(id) {
  await api('/api/sessions/' + id, { method: 'PATCH', body: JSON.stringify({ toggle_pin: true }) });
  refreshState();
}
async function deleteSession(id) {
  if (!(await prismaDialogConfirm('ยืนยันการลบห้องแชทนี้?', { danger: true, okText: 'ลบห้องแชท' }))) return;
  if (window.PrismaUX && typeof window.PrismaUX.toastWithUndo === 'function') {
    const rowEl = document.querySelector(`[data-sess-id="${id}"]`);
    if (rowEl) rowEl.style.display = 'none';
    window.PrismaUX.toastWithUndo(
      'กำลังลบห้องแชท...',
      () => {
        if (rowEl) rowEl.style.display = '';
        toast('Cancelled room deletion', 'info');
      },
      async () => {
        await api('/api/sessions/' + id, { method: 'DELETE' });
        refreshState();
      },
      5000
    );
    return;
  }
  await api('/api/sessions/' + id, { method: 'DELETE' });
  toast('Session deleted', 'ok');
  refreshState();
}
function exportActiveSession() {
  if (!lastStateCache) return;
  window.open(`/api/sessions/${lastStateCache.session_id}/export`, '_blank');
}
function copyWholeChat() {
  if (!lastStateCache || !lastStateCache.messages) return;
  const txt = lastStateCache.messages
    .filter(m => m.role === 'user' || (m.role === 'assistant' && m.content))
    .map(m => `${m.role === 'user' ? 'User' : 'Assistant'}:\n${m.content}`)
    .join('\n\n---\n\n');
  copyText(txt, 'คัดลอกประวัติแชททั้งหมดแล้ว');
}

/* --- ISOLATED PROFILES --- */
