/* Prisma View: Profile Avatar Editor & Topbar Avatar Helpers */
// === PRISMA v56: CUSTOM AVATARS + UNLIMITED GROUP ROOMS (INVITE/KICK) + 3-MODE STAGE BOARD + DUAL-MODE REAL-TIME VOICE ===
function findProfileObj(pid) {
  const list = (typeof profilesCache !== 'undefined' && profilesCache) ? profilesCache : [];
  return list.find(p => (p.name || p.id) === pid) || null;
}

function renderProfileAvatarInner(pid) {
  const p = findProfileObj(pid);
  const av = p && p.avatar;
  if (av && av.has_image && av.avatar_url) {
    return `<img class="av-img-fit" src="${escapeHtml(av.avatar_url)}" alt="${escapeHtml(pid)}" />`;
  }
  if (av && av.emoji) return escapeHtml(av.emoji);
  return escapeHtml(getProfileInitials(pid));
}

function getProfileAvatarBg(pid) {
  const p = findProfileObj(pid);
  const av = p && p.avatar;
  return (av && av.color) ? av.color : '';
}

// Enhance top profile circles to show real uploaded images / emojis + right-click to edit avatar!
const _origRenderTopProfileAndSessionBar = typeof renderTopProfileAndSessionBar === 'function' ? renderTopProfileAndSessionBar : null;
renderTopProfileAndSessionBar = function() {
  if (_origRenderTopProfileAndSessionBar) _origRenderTopProfileAndSessionBar();
  const profs = (typeof profilesCache !== 'undefined' && profilesCache && profilesCache.length)
    ? profilesCache
    : [{ name: (lastStateCache && lastStateCache.active_profile) || 'prisma' }];
  const activeProf = (lastStateCache && lastStateCache.active_profile) || 'prisma';
  const makeCircles = () => profs.slice(0, 7).map(p => {
    const pid = p.name || p.id || 'prisma';
    const act = pid === activeProf ? 'active' : '';
    const bg = (!act && getProfileAvatarBg(pid)) ? `style="background:${escapeHtml(getProfileAvatarBg(pid))};color:#fff"` : '';
    return `<button type="button" class="top-prof-av ${act}" ${bg} onclick="activateProfile('${escapeHtml(pid)}')" oncontextmenu="event.preventDefault();openAvatarModal('${escapeHtml(pid)}')" title="คลิกสลับเป็น @${escapeHtml(pid)} · คลิกขวาเปลี่ยนรูปโปรไฟล์">${renderProfileAvatarInner(pid)}</button>`;
  }).join('') + `<button type="button" class="top-prof-av" onclick="openAvatarModal('${escapeHtml(activeProf)}')" title="เปลี่ยนรูปโปรไฟล์ของ @${escapeHtml(activeProf)}" style="font-size:12px"><i class="ri-image-edit-line"></i></button>`;
  const topC = document.getElementById('topProfileCircles');
  if (topC) topC.innerHTML = makeCircles();
  const voiceC = document.getElementById('voiceProfileCircles');
  if (voiceC) voiceC.innerHTML = makeCircles();
};

// Profile Avatar Modal
const avatarEditState = { pid: 'prisma', pendingDataUrl: '', clearImg: false };
function openAvatarModal(pid) {
  avatarEditState.pid = pid || (lastStateCache && lastStateCache.active_profile) || 'prisma';
  avatarEditState.pendingDataUrl = '';
  avatarEditState.clearImg = false;
  const p = findProfileObj(avatarEditState.pid);
  const av = (p && p.avatar) || {};
  document.getElementById('avatarModalTitle').innerHTML = `<i class="ri-image-edit-line"></i> ตั้งค่ารูปโปรไฟล์ของ @${escapeHtml(avatarEditState.pid)}`;
  document.getElementById('avatarEmojiInput').value = av.emoji || '';
  document.getElementById('avatarColorInput').value = av.color || '#6366f1';
  document.getElementById('avatarFileInput').value = '';
  refreshAvatarModalPreview();
  document.getElementById('prismaAvatarModal').classList.add('open');
}
function closeAvatarModal() {
  document.getElementById('prismaAvatarModal').classList.remove('open');
}
function onAvatarFilePicked(inp) {
  const f = inp && inp.files && inp.files[0];
  if (!f) return;
  const reader = new FileReader();
  reader.onload = () => {
    avatarEditState.pendingDataUrl = String(reader.result || '');
    avatarEditState.clearImg = false;
    refreshAvatarModalPreview();
  };
  reader.readAsDataURL(f);
}
function clearAvatarUploadedImage() {
  avatarEditState.pendingDataUrl = '';
  avatarEditState.clearImg = true;
  refreshAvatarModalPreview();
}
function refreshAvatarModalPreview() {
  const prev = document.getElementById('avatarPreviewCircle');
  if (!prev) return;
  const emoji = (document.getElementById('avatarEmojiInput').value || '').trim();
  const color = document.getElementById('avatarColorInput').value || '#6366f1';
  prev.style.background = color;
  if (avatarEditState.pendingDataUrl) {
    prev.innerHTML = `<img class="av-img-fit" src="${avatarEditState.pendingDataUrl}" />`;
    return;
  }
  const p = findProfileObj(avatarEditState.pid);
  if (!avatarEditState.clearImg && p && p.avatar && p.avatar.has_image && p.avatar.avatar_url) {
    prev.innerHTML = `<img class="av-img-fit" src="${escapeHtml(p.avatar.avatar_url)}" />`;
    return;
  }
  prev.textContent = emoji || getProfileInitials(avatarEditState.pid);
}
async function saveProfileAvatarModal() {
  try {
    const payload = {
      emoji: document.getElementById('avatarEmojiInput').value.trim(),
      color: document.getElementById('avatarColorInput').value || '#6366f1',
      clear_image: avatarEditState.clearImg,
    };
    if (avatarEditState.pendingDataUrl) payload.image_data_url = avatarEditState.pendingDataUrl;
    const r = await api('/api/profiles/' + encodeURIComponent(avatarEditState.pid) + '/avatar', { method: 'POST', body: JSON.stringify(payload) });
    if (r.profiles && typeof profilesCache !== 'undefined') profilesCache = r.profiles;
    closeAvatarModal();
    renderTopProfileAndSessionBar();
    if (typeof refreshState === 'function') { lastMessagesSig = ''; refreshState(); }
    toast('Saved profile avatar for @' + avatarEditState.pid, 'ok');
  } catch (e) { toast(e.message || 'Failed to save avatar', 'err'); }
}

