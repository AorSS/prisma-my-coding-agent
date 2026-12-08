/* Prisma View: Shared Group Chat Rooms (Invite / Kick / Multi-Profile) */
// === UNLIMITED SHARED GROUP ROOMS (INVITE / KICK / MULTI-PROFILE CHAT) ===
const prismaGroupState = { rooms: [], activeRoom: null, sending: false };

async function openGroupRoomsModal() {
  try {
    const r = await api('/api/rooms');
    prismaGroupState.rooms = r.rooms || [];
  } catch (_) { prismaGroupState.rooms = []; }
  const profs = (typeof profilesCache !== 'undefined' && profilesCache && profilesCache.length)
    ? profilesCache : [{ name: (lastStateCache && lastStateCache.active_profile) || 'prisma' }];
  const chkBox = document.getElementById('newGroupRoomMembersCheck');
  if (chkBox) {
    chkBox.innerHTML = profs.map(p => {
      const pid = p.name || p.id;
      return `<label class="member-chip" style="cursor:pointer"><input type="checkbox" class="new-room-mem-cb" value="${escapeHtml(pid)}" checked style="accent-color:var(--accent)" /> @${escapeHtml(pid)}</label>`;
    }).join('');
  }
  renderGroupRoomsModalList();
  document.getElementById('prismaRoomsModal').classList.add('open');
}
function closeGroupRoomsModal() {
  document.getElementById('prismaRoomsModal').classList.remove('open');
}
function renderGroupRoomsModalList() {
  const box = document.getElementById('groupRoomsList');
  if (!box) return;
  if (!prismaGroupState.rooms.length) {
    box.innerHTML = '<div style="color:var(--text-3);font-size:12.5px;text-align:center;padding:14px">ยังไม่มีห้องแชทกลุ่ม — สร้างห้องแรกด้านบนได้เลย (สร้างได้ไม่จำกัด)</div>';
    return;
  }
  box.innerHTML = prismaGroupState.rooms.map(rm => `
    <div class="card" style="padding:10px 12px;margin:0;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap">
      <div>
        <strong style="font-size:13.5px"><i class="ri-group-line"></i> ${escapeHtml(rm.title)}</strong>
        <div style="font-size:11.5px;color:var(--text-3)">สมาชิก: ${(rm.members || []).map(m => '@' + m).join(', ') || '-'} · ${rm.message_count || 0} ข้อความ</div>
      </div>
      <div class="row" style="gap:6px">
        <button class="btn btn-primary btn-xs" onclick="enterGroupRoom('${escapeHtml(rm.id)}')">เข้าห้อง</button>
        <button class="btn btn-danger btn-xs" onclick="deleteGroupRoom('${escapeHtml(rm.id)}')">ลบห้อง</button>
      </div>
    </div>
  `).join('');
}
async function createNewGroupRoom() {
  const title = (document.getElementById('newGroupRoomTitle').value || '').trim() || 'ห้องประชุมกลุ่ม';
  const members = Array.from(document.querySelectorAll('.new-room-mem-cb:checked')).map(el => el.value);
  try {
    const r = await api('/api/rooms', { method: 'POST', body: JSON.stringify({ title, members }) });
    document.getElementById('newGroupRoomTitle').value = '';
    prismaGroupState.rooms = r.rooms || [];
    closeGroupRoomsModal();
    await enterGroupRoom(r.room.id);
    toast('Created group room "' + title + '"', 'ok');
  } catch (e) { toast(e.message || 'Failed to create room', 'err'); }
}
async function deleteGroupRoom(rid) {
  if (!(await prismaDialogConfirm('ยืนยันลบห้องแชทกลุ่มนี้?', { danger: true, okText: 'ลบห้องกลุ่ม' }))) return;
  const r = await api('/api/rooms/' + encodeURIComponent(rid), { method: 'DELETE' });
  prismaGroupState.rooms = r.rooms || [];
  if (prismaGroupState.activeRoom && prismaGroupState.activeRoom.id === rid) exitGroupRoomMode();
  renderGroupRoomsModalList();
}
async function enterGroupRoom(rid) {
  const r = await api('/api/rooms/' + encodeURIComponent(rid));
  prismaGroupState.activeRoom = r.room;
  closeGroupRoomsModal();
  if (typeof switchTab === 'function') switchTab('chat');
  renderActiveGroupRoomUI();
  renderLeftPresentBoard();
}
function exitGroupRoomMode() {
  prismaGroupState.activeRoom = null;
  const ban = document.getElementById('groupRoomBanner');
  if (ban) ban.classList.remove('active');
  if (typeof refreshState === 'function') refreshState();
}
function renderActiveGroupRoomUI() {
  const rm = prismaGroupState.activeRoom;
  const ban = document.getElementById('groupRoomBanner');
  if (!rm || !ban) return;
  ban.classList.add('active');
  document.getElementById('groupRoomTitle').innerHTML = '<i class="ri-group-line"></i> ' + escapeHtml(rm.title);
  const memBox = document.getElementById('groupRoomMembers');
  memBox.innerHTML = (rm.members || []).map(m => `
    <span class="member-chip">
      <span class="member-chip-av" style="${getProfileAvatarBg(m) ? 'background:' + escapeHtml(getProfileAvatarBg(m)) : ''}">${renderProfileAvatarInner(m)}</span>
      @${escapeHtml(m)}
      <button class="member-chip-kick" onclick="kickFromActiveGroupRoom('${escapeHtml(m)}')" title="นำ @${escapeHtml(m)} ออกจากห้อง">×</button>
    </span>
  `).join('');
  const allProfs = (typeof profilesCache !== 'undefined' && profilesCache) ? profilesCache.map(p => p.name || p.id) : [];
  const notIn = allProfs.filter(p => !(rm.members || []).includes(p));
  const invSel = document.getElementById('groupInviteSelect');
  if (invSel) {
    invSel.innerHTML = notIn.length
      ? notIn.map(p => `<option value="${escapeHtml(p)}">@${escapeHtml(p)}</option>`).join('')
      : '<option value="">(ครบทุกโปรไฟล์แล้ว)</option>';
  }
  // Render Group Room transcript in #messages
  const msgBox = document.getElementById('messages');
  if (msgBox) {
    const msgs = rm.messages || [];
    if (!msgs.length) {
      msgBox.innerHTML = `<div style="text-align:center;color:var(--text-3);padding:40px 16px">เริ่มคุยในห้อง <b>${escapeHtml(rm.title)}</b> ได้เลย — พิมพ์แท็ก <code>@ชื่อบอท</code> เพื่อเรียกคุยเจาะจง หรือพิมพ์หลายชื่อเพื่อให้ตอบต่อกัน</div>`;
    } else {
      msgBox.innerHTML = msgs.map(m => {
        if (m.role === 'system') {
          return `<div style="text-align:center;font-size:11.5px;color:var(--text-3);padding:4px 0">• ${escapeHtml(m.content)} •</div>`;
        }
        const isU = m.role === 'user';
        const sender = m.sender || (isU ? 'คุณ' : 'prisma');
        const avHtml = isU ? 'คุณ' : renderProfileAvatarInner(sender);
        return `<div class="msg-row ${isU ? 'user' : 'assistant'}">
          <div class="msg-av" style="${!isU && getProfileAvatarBg(sender) ? 'background:' + escapeHtml(getProfileAvatarBg(sender)) : ''}">${avHtml}</div>
          <div class="msg-bubble">
            <div style="font-size:11px;font-weight:700;opacity:0.78;margin-bottom:4px">${isU ? 'คุณ' : ('@' + escapeHtml(sender))} <span style="font-weight:400;opacity:0.7">${escapeHtml((m.ts || '').slice(11, 16))}</span></div>
            <div style="white-space:pre-wrap">${escapeHtml(m.content || '')}</div>
          </div>
        </div>`;
      }).join('') + (prismaGroupState.sending ? `<div class="msg-row assistant"><div class="msg-av">◈</div><div class="msg-bubble prisma-think-card"><div class="prisma-think-head"><span class="prisma-eq"><span></span><span></span><span></span><span></span></span><span class="prisma-shimmer">สมาชิกในห้องกำลังคิดและเตรียมคำตอบ...</span></div></div></div>` : '');
      const sc = document.getElementById('messagesScroll');
      if (sc) sc.scrollTop = sc.scrollHeight;
    }
  }
}
async function inviteToActiveGroupRoom() {
  const rm = prismaGroupState.activeRoom;
  const sel = document.getElementById('groupInviteSelect');
  if (!rm || !sel || !sel.value) return;
  const r = await api('/api/rooms/' + encodeURIComponent(rm.id) + '/invite', { method: 'POST', body: JSON.stringify({ profile_id: sel.value }) });
  prismaGroupState.activeRoom = r.room;
  renderActiveGroupRoomUI();
  toast('Invited @' + sel.value + ' to room', 'ok');
}
async function kickFromActiveGroupRoom(pid) {
  const rm = prismaGroupState.activeRoom;
  if (!rm) return;
  const r = await api('/api/rooms/' + encodeURIComponent(rm.id) + '/kick', { method: 'POST', body: JSON.stringify({ profile_id: pid }) });
  prismaGroupState.activeRoom = r.room;
  renderActiveGroupRoomUI();
  toast('Removed @' + pid + ' from room', 'ok');
}

// Hook handlePrimarySend so sending inside an active Group Room routes cleanly to /api/rooms/<id>/chat!
const _origHandlePrimarySend = typeof handlePrimarySend === 'function' ? handlePrimarySend : null;
handlePrimarySend = async function() {
  if (prismaGroupState.activeRoom) {
    const inp = document.getElementById('chatInput');
    const txt = (inp && inp.value || '').trim();
    if (!txt || prismaGroupState.sending) return;
    inp.value = '';
    prismaGroupState.sending = true;
    prismaGroupState.activeRoom.messages.push({ role: 'user', sender: 'user', content: txt, ts: new Date().toISOString() });
    renderActiveGroupRoomUI();
    try {
      const r = await api('/api/rooms/' + encodeURIComponent(prismaGroupState.activeRoom.id) + '/chat', { method: 'POST', body: JSON.stringify({ message: txt }) });
      prismaGroupState.activeRoom = r.room;
    } catch (e) { toast(e.message || 'Failed to send group message', 'err'); }
    finally {
      prismaGroupState.sending = false;
      renderActiveGroupRoomUI();
    }
    return;
  }
  if (_origHandlePrimarySend) return _origHandlePrimarySend();
};

