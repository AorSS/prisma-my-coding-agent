/**
 * Prisma Tunnel Hub, Auto-Start & Smart ZIP Updater Engine
 */
async function loadTunnelHub() {
  try {
    const st = await api('/api/tunnel');
    const setVal = (id, v) => { const el = document.getElementById(id); if (el && v !== undefined && v !== null) el.value = v; };
    setVal('tunnelMode', st.mode || 'none');
    setVal('tunnelProvider', (st.provider === 'cloudflared_token' ? 'cloudflare_named' : (st.provider || 'cloudflared_quick')));
    setVal('tunnelPublicUrl', st.public_base_url || '');
    setVal('tunnelNgrokDomain', st.ngrok_domain || '');
    setVal('tunnelStandalonePort', st.standalone_port || 8000);
    const hideWebEl = document.getElementById('tunnelHidePrismaWeb');
    if (hideWebEl) hideWebEl.checked = !!st.hide_prisma_web_on_hub;
    const ngTokEl = document.getElementById('tunnelNgrokToken');
    if (ngTokEl) ngTokEl.placeholder = st.has_ngrok_authtoken ? 'บันทึก Authtoken ไว้แล้ว (วางใหม่เพื่อเปลี่ยน)' : 'วาง Authtoken จาก dashboard.ngrok.com (ว่างไว้หากไม่เปลี่ยน)';
    const cfTokEl = document.getElementById('tunnelCfToken');
    if (cfTokEl) cfTokEl.placeholder = st.has_cloudflared_token ? 'บันทึก Token ไว้แล้ว (วางใหม่เพื่อเปลี่ยน)' : 'วาง Token จาก Cloudflare Zero Trust (ว่างไว้หากไม่เปลี่ยน)';

    const badge = document.getElementById('tunnelLiveBadge');
    if (badge) {
      if (st.ngrok_port_mismatch) {
        badge.className = 'badge blocked';
        badge.textContent = 'ngrok ชี้ผิดพอร์ต';
      } else if (st.tunnel_running) {
        const pLabel = st.provider_label || st.provider || 'Tunnel';
        const isHealthy = st.health_state === 'healthy';
        badge.className = isHealthy ? 'badge ok' : 'badge enabled';
        badge.textContent = isHealthy
          ? `${pLabel} · Healthy / Connected${st.pid ? ' (PID ' + st.pid + ')' : ''}`
          : `${pLabel} · กำลังเชื่อมต่อ...`;
      } else if (st.standalone_online) {
        badge.className = 'badge ok';
        badge.textContent = `Standalone Hub ออนไลน์ (:${st.standalone_port})`;
      } else if (st.active_public_url) {
        badge.className = 'badge enabled';
        badge.textContent = 'พร้อมใช้ External URL';
      } else {
        badge.className = 'badge disabled';
        badge.textContent = 'ปิดอยู่ (Polling Mode)';
      }
    }
    const infoEl = document.getElementById('tunnelStatusInfo');
    if (infoEl) {
      const bins = `เครื่องมือในเครื่อง: cloudflared=${st.has_cloudflared ? '<i class="ri-checkbox-circle-line" style="color:var(--green)"></i> พร้อม' : '<i class="ri-close-circle-line" style="color:var(--red)"></i> ยังไม่ติดตั้ง'} · ngrok=${st.has_ngrok ? '<i class="ri-checkbox-circle-line" style="color:var(--green)"></i> พร้อม' : '<i class="ri-close-circle-line" style="color:var(--red)"></i> ยังไม่ติดตั้ง'}${st.has_ngrok_authtoken ? ' (<i class="ri-key-2-line"></i> Token พร้อม)' : ''} · Standalone Hub (:${st.standalone_port})=${st.standalone_online ? '<i class="ri-checkbox-blank-circle-fill" style="color:var(--green);font-size:0.75em"></i> ออนไลน์' : '<i class="ri-checkbox-blank-circle-line" style="color:var(--text-3);font-size:0.75em"></i> ยังไม่รัน (รันด้วย ./start_tunnel_hub.sh)'}`;
      const pubLine = st.active_public_url
        ? `<div style="margin-top:4px">Public URL ปัจจุบัน: <code>${escapeHtml(st.active_public_url)}</code> <button class="btn btn-ghost btn-xs" onclick="copyText('${escapeHtml(st.active_public_url)}')">คัดลอก</button></div>`
        : '';
      const ngLive = Array.isArray(st.ngrok_live_tunnels) && st.ngrok_live_tunnels.length
        ? `<div style="margin-top:4px"><i class="ri-search-line"></i> ngrok จริงบนเครื่อง: ${st.ngrok_live_tunnels.map(t => `<code>${escapeHtml(t.public_url)}</code> → <code>${escapeHtml(t.addr)}</code>`).join(' · ')}</div>`
        : '';
      const mismatchBox = st.ngrok_port_mismatch
        ? `<div style="margin-top:6px;padding:8px 10px;border-radius:8px;background:rgba(239,68,68,0.12);border:1px solid rgba(239,68,68,0.35);color:#fca5a5">
            <div><i class="ri-alert-line" style="color:var(--amber)"></i> ${escapeHtml(st.ngrok_mismatch_detail || 'ตรวจพบ ngrok ชี้ไปคนละพอร์ต')}</div>
            <button class="btn btn-primary btn-xs" style="margin-top:6px" onclick="startManagedTunnel(true)"><i class="ri-flashlight-line"></i> ปิด ngrok ตัวเก่าแล้วเปิดใหม่ให้ชี้มาพอร์ตนี้</button>
          </div>`
        : '';
      const wdLine = st.restart_count ? `<div style="margin-top:3px;color:var(--accent)"><i class="ri-shield-check-line"></i> Watchdog ชุบชีวิต Tunnel อัตโนมัติไปแล้ว ${st.restart_count} ครั้ง (ล่าสุด ${escapeHtml(st.last_restart_at || '')})</div>` : '';
      const errLine = st.last_error
        ? `<div style="margin-top:4px;color:#f87171"><i class="ri-alert-line" style="color:var(--amber)"></i> ${escapeHtml(st.last_error)}</div>`
        : '';
      const extCfLine = st.external_cloudflared_running ? `<div style="margin-top:4px;color:var(--green)"><i class="ri-checkbox-circle-line"></i> ตรวจพบ <code>cloudflared</code> รันเป็น OS Service ภายนอก Prisma อยู่แล้ว (หากต้องการควบคุมจากหน้านี้ ให้ใส่ Public Base URL + Token แล้วกดบันทึก)</div>` : '';
      const cfTokLine = (st.provider === 'cloudflare_named' || st.provider === 'cloudflared_token') ? `<div style="margin-top:3px"><i class="ri-key-2-line"></i> Cloudflare Named Tunnel Token: ${st.has_cloudflared_token ? '<span style="color:var(--green)">บันทึกไว้แล้ว</span>' : '<span style="color:var(--amber)">ยังไม่ได้ใส่ Token</span>'}</div>` : '';
      infoEl.innerHTML = `<div>${bins}</div>${extCfLine}${cfTokLine}${pubLine}${ngLive}${mismatchBox}${wdLine}${errLine}`;
      const logsBox = document.getElementById('tunnelLogsBox');
      if (logsBox) {
        const ls = Array.isArray(st.logs) ? st.logs : [];
        logsBox.textContent = ls.length ? ls.join('\n') : 'ยังไม่มี Log จาก Tunnel';
      }
    }
    const rtEl = document.getElementById('proxyRoutesList');
    if (rtEl) {
      const routes = st.routes || [];
      if (!routes.length) {
        rtEl.innerHTML = '<div style="font-size:12px;color:var(--text-3)">ยังไม่มี Reverse Proxy Route — เพิ่มแอปหรือ Webhook อื่นในเครื่องได้เลยด้านบน (เช่น <code>/proxy/n8n</code> → <code>http://127.0.0.1:5678</code>)</div>';
      } else {
        rtEl.innerHTML = `<table><tr><th>Route</th><th>Prefix</th><th>Target (Local)</th><th>Public URL</th><th>Actions</th></tr>` +
          routes.map(r => `<tr>
            <td><b>${escapeHtml(r.name)}</b>${r.description ? `<div style="font-size:11px;color:var(--text-3)">${escapeHtml(r.description)}</div>` : ''}</td>
            <td><code>${escapeHtml(r.path_prefix)}</code> ${r.strip_prefix ? '<span class="badge">strip</span>' : ''}</td>
            <td><code>${escapeHtml(r.target_url)}</code></td>
            <td><code>${escapeHtml(r.public_url)}</code> <button class="btn btn-ghost btn-xs" onclick="copyText('${escapeHtml(r.public_url)}')">คัดลอก</button></td>
            <td style="white-space:nowrap">
              <button class="btn btn-success btn-xs" onclick="testProxyRoute('${escapeHtml(r.name)}')">ทดสอบ</button>
              <button class="btn btn-ghost btn-xs" style="color:#f87171" onclick="deleteProxyRoute('${escapeHtml(r.name)}')">ลบ</button>
            </td>
          </tr>`).join('') + `</table>`;
      }
    }
    if (typeof window.syncSmartFormVisibility === 'function') window.syncSmartFormVisibility();
  } catch (e) { /* ignore if tab hidden */ }
}
async function saveTunnelConfig() {
  try {
    const payload = {
      mode: document.getElementById('tunnelMode').value,
      provider: document.getElementById('tunnelProvider').value,
      public_base_url: document.getElementById('tunnelPublicUrl').value.trim(),
      ngrok_domain: document.getElementById('tunnelNgrokDomain').value.trim(),
      standalone_port: parseInt(document.getElementById('tunnelStandalonePort').value || '8000', 10),
      hide_prisma_web_on_hub: !!(document.getElementById('tunnelHidePrismaWeb') && document.getElementById('tunnelHidePrismaWeb').checked),
    };
    const cfTok = document.getElementById('tunnelCfToken').value.trim();
    if (cfTok) payload.cloudflared_token = cfTok;
    const ngTokEl = document.getElementById('tunnelNgrokToken');
    const ngTok = ngTokEl ? ngTokEl.value.trim() : '';
    if (ngTok) payload.ngrok_authtoken = ngTok;
    await api('/api/tunnel', { method: 'PUT', body: JSON.stringify(payload) });
    document.getElementById('tunnelCfToken').value = '';
    if (ngTokEl) ngTokEl.value = '';
    toast('Saved Tunnel & Reverse Proxy settings', 'ok');
    loadTunnelHub();
  } catch (e) { toast(e.message, 'err'); }
}
async function startManagedTunnel(replaceExisting = false) {
  try {
    await saveTunnelConfig();
    toast(replaceExisting ? 'Replacing existing ngrok tunnel...' : 'Starting Tunnel...', 'info');
    const r = await api('/api/tunnel/start', { method: 'POST', body: JSON.stringify({ replace_existing: !!replaceExisting }) });
    toast(r.message || 'Tunnel started', 'ok');
    loadTunnelHub();
  } catch (e) { toast(e.message, 'err'); loadTunnelHub(); }
}
async function testProxyRoute(name) {
  try {
    toast('Testing route ' + name + '...', 'info');
    const r = await api('/api/tunnel/test-route', { method: 'POST', body: JSON.stringify({ name }) });
    const tSt = r.target_status ? `Target HTTP ${r.target_status}` : `Target Error (${r.target_error || 'unreachable'})`;
    const hSt = r.hub_status ? ` · Hub HTTP ${r.hub_status}` : '';
    toast(`Route ${name} ready (${tSt}${hSt} · ${r.latency_ms}ms)`, 'ok');
  } catch (e) { toast('Route test failed: ' + e.message, 'err'); }
}
async function stopManagedTunnel() {
  try {
    const r = await api('/api/tunnel/stop', { method: 'POST', body: '{}' });
    toast(r.message || 'Tunnel stopped', 'ok');
    loadTunnelHub();
  } catch (e) { toast(e.message, 'err'); }
}
async function bindAllTelegramWebhooks() {
  try {
    const pub = (document.getElementById('tunnelPublicUrl').value || '').trim();
    const r = await api('/api/tunnel/bind-webhooks', { method: 'POST', body: JSON.stringify({ public_base_url: pub }) });
    const okCount = (r.results || []).filter(x => x.ok).length;
    toast(`Bound Webhook for ${okCount}/${(r.results || []).length} Telegram bot(s)`, 'ok');
    loadBots();
  } catch (e) { toast(e.message, 'err'); }
}
async function addProxyRoute() {
  try {
    const name = document.getElementById('proxyRouteName').value.trim();
    const path_prefix = document.getElementById('proxyRoutePrefix').value.trim();
    const target_url = document.getElementById('proxyRouteTarget').value.trim();
    const description = document.getElementById('proxyRouteDesc').value.trim();
    const strip_prefix = document.getElementById('proxyStripPrefix').checked;
    const r = await api('/api/tunnel/routes', { method: 'POST', body: JSON.stringify({ name, path_prefix, target_url, description, strip_prefix, enabled: true }) });
    toast(r.message || 'Added Reverse Proxy route', 'ok');
    document.getElementById('proxyRouteName').value = '';
    document.getElementById('proxyRoutePrefix').value = '';
    document.getElementById('proxyRouteTarget').value = '';
    document.getElementById('proxyRouteDesc').value = '';
    loadTunnelHub();
  } catch (e) { toast(e.message, 'err'); }
}
async function deleteProxyRoute(name) {
  if (!(await prismaDialogConfirm('ลบ Reverse Proxy Route "' + name + '" ใช่ไหม?', { danger: true, okText: 'ลบ Route' }))) return;
  try {
    await api('/api/tunnel/routes/' + encodeURIComponent(name), { method: 'DELETE' });
    toast('Deleted route ' + name, 'ok');
    loadTunnelHub();
  } catch (e) { toast(e.message, 'err'); }
}
async function loadAutostartConfig() {
  try {
    const st = await api('/api/autostart');
    const f = st.flags || {};
    if (st.evolution) {
      const em = document.getElementById('evoModeSelect'); if (em && st.evolution.self_evolution_mode) em.value = st.evolution.self_evolution_mode;
      const ei = document.getElementById('evoIntervalInput'); if (ei && st.evolution.self_evolution_interval) ei.value = st.evolution.self_evolution_interval;
      const eg = document.getElementById('evoGroupSelect'); if (eg && st.evolution.group_room_evolution) eg.value = st.evolution.group_room_evolution;
    }
    const setChk = (id, v) => { const el = document.getElementById(id); if (el) el.checked = !!v; };
    setChk('asTelegram', f.auto_start_telegram);
    setChk('asCron', f.auto_start_cron);
    setChk('asHotReload', f.auto_start_hot_reload);
    setChk('asTunnel', f.auto_start_tunnel);
    setChk('asAutoBindWh', f.auto_bind_webhooks);
    setChk('asStandaloneHub', f.auto_start_standalone_hub);

    const osInfo = st.os_autostart || {};
    const badge = document.getElementById('autostartOsBadge');
    if (badge) badge.textContent = 'OS: ' + (osInfo.os || 'unknown');
    const box = document.getElementById('osAutostartBox');
    if (box) {
      const svcs = osInfo.services || {};
      const pw = svcs.prisma_web || {};
      const th = svcs.tunnel_hub || {};
      box.innerHTML =
        `<div class="os-boot-item">` +
          `<div class="os-boot-meta"><span class="os-boot-name"><i class="ri-window-line"></i> Prisma Web</span><span class="badge ${pw.installed ? 'ok' : 'disabled'}">${pw.installed ? 'เปิดตอนบูตแล้ว' : 'ปิดอยู่'}</span></div>` +
          `<button class="btn ${pw.installed ? 'btn-danger' : 'btn-success'} btn-sm" onclick="toggleOsAutostart('prisma_web', ${pw.installed ? 'false' : 'true'})">${pw.installed ? 'ยกเลิก Auto-Boot' : 'เปิด Auto-Boot'}</button>` +
        `</div>` +
        `<div class="os-boot-item">` +
          `<div class="os-boot-meta"><span class="os-boot-name"><i class="ri-global-line"></i> Standalone Tunnel Hub</span><span class="badge ${th.installed ? 'ok' : 'disabled'}">${th.installed ? 'เปิดตอนบูตแล้ว' : 'ปิดอยู่'}</span></div>` +
          `<button class="btn ${th.installed ? 'btn-danger' : 'btn-success'} btn-sm" onclick="toggleOsAutostart('tunnel_hub', ${th.installed ? 'false' : 'true'})">${th.installed ? 'ยกเลิก Auto-Boot' : 'เปิด Auto-Boot'}</button>` +
        `</div>`;
    }
  } catch (e) { /* ignore */ }
}
async function saveSelfEvolutionSettings() {
  try {
    const mode = document.getElementById('evoModeSelect').value;
    const interval = Math.max(1, parseInt(document.getElementById('evoIntervalInput').value || '3', 10));
    const grp = document.getElementById('evoGroupSelect').value;
    await api('/api/evolution-config', { method: 'PUT', body: JSON.stringify({ self_evolution_mode: mode, self_evolution_interval: interval, group_room_evolution: grp }) });
    toast(`Saved self-evolution mode (${mode})`, 'ok');
  } catch (e) { toast(e.message, 'err'); }
}
async function saveAutostartFlags() {
  try {
    const payload = {
      auto_start_telegram: !!document.getElementById('asTelegram').checked,
      auto_start_cron: !!document.getElementById('asCron').checked,
      auto_start_hot_reload: !!document.getElementById('asHotReload').checked,
      auto_start_tunnel: !!document.getElementById('asTunnel').checked,
      auto_bind_webhooks: !!document.getElementById('asAutoBindWh').checked,
      auto_start_standalone_hub: !!document.getElementById('asStandaloneHub').checked,
    };
    await api('/api/autostart', { method: 'PUT', body: JSON.stringify(payload) });
    toast('Saved Auto-Start settings', 'ok');
    loadAutostartConfig();
  } catch (e) { toast(e.message, 'err'); }
}
async function restartTelegramBot(name) {
  try {
    toast('Restarting Telegram bot (' + name + ')...', 'info');
    const r = await api('/api/channels/' + encodeURIComponent(name) + '/restart', { method: 'POST', body: '{}' });
    toast(r.message || 'Bot restarted', 'ok');
    loadBots();
  } catch (e) { toast(e.message, 'err'); }
}
async function restartManagedTunnel() {
  try {
    toast('Restarting Tunnel...', 'info');
    const r = await api('/api/tunnel/restart', { method: 'POST', body: '{}' });
    toast(r.message || 'Tunnel restarted', 'ok');
    loadTunnelHub();
  } catch (e) { toast(e.message, 'err'); loadTunnelHub(); }
}
async function restartPrismaServer() {
  if (!(await prismaDialogConfirm('รีสตาร์ทเซิร์ฟเวอร์ Prisma ตอนนี้เลยใช่ไหม? (ใช้เวลาประมาณ 2-3 วินาที)', { okText: 'รีสตาร์ท' }))) return;
  try {
    const r = await api('/api/server/restart', { method: 'POST', body: '{}' });
    toast(r.message || 'Restarting server...', 'info');
    setTimeout(() => location.reload(), 3200);
  } catch (e) { toast(e.message, 'err'); }
}
async function toggleOsAutostart(service, enable) {
  try {
    const r = await api('/api/autostart/os', { method: 'POST', body: JSON.stringify({ service, enabled: enable }) });
    toast(r.message || 'Updated OS Auto-Boot', 'ok');
    loadAutostartConfig();
  } catch (e) { toast(e.message, 'err'); }
}
async function toggleTelegramPolling(name, enable) {
  try {
    const r = await api('/api/channels/' + encodeURIComponent(name) + '/toggle-polling', { method: 'POST', body: JSON.stringify({ enabled: enable }) });
    toast(r.message || 'Updated Polling', 'ok');
    loadBots();
  } catch (e) { toast(e.message, 'err'); }
}
async function bindTelegramWebhook(name, currentBase) {
  const base = await prismaDialogPrompt('ใส่ URL ของ Tunnel / ngrok เดิมที่มีอยู่', currentBase || '', { placeholder: 'https://abc.ngrok-free.app' });
  if (!base || !base.trim()) return;
  try {
    const r = await api('/api/channels/' + encodeURIComponent(name) + '/set-webhook', { method: 'POST', body: JSON.stringify({ public_base_url: base.trim() }) });
    toast(r.message || 'Webhook bound', 'ok');
    loadBots();
  } catch (e) { toast(e.message, 'err'); }
}
async function saveBotChannel() {
  try {
    const name = document.getElementById('botChannelName').value.trim();
    if (!name) { toast('Please enter a channel name before saving', 'err'); return; }
    const type = document.getElementById('botType').value;
    const default_role = document.getElementById('botDefaultRole').value;
    const bot_token = document.getElementById('botToken').value.trim();
    const secret = document.getElementById('botSecret').value.trim();
    const mode = (document.getElementById('botMode') || {}).value || 'polling';
    const public_base_url = ((document.getElementById('botPublicUrl') || {}).value || '').trim();
    const enabled = document.getElementById('botEnabled').checked;
    const payload = { type, enabled, default_role, mode, public_base_url };
    if (bot_token) payload.bot_token = bot_token;
    if (secret && type === 'line') payload.channel_secret = secret;
    if (secret && type === 'facebook') payload.verify_token = secret;
    await api('/api/channels/' + encodeURIComponent(name), { method: 'PUT', body: JSON.stringify(payload) });
    toast('Saved bot ' + name, 'ok'); loadBots();
  } catch (e) { toast(e.message, 'err'); }
}
async function runSmartUpdate(dryRun) {
  const box = document.getElementById('updateResultBox');
  const fileEl = document.getElementById('updateZipFile');
  const pathEl = document.getElementById('updateSourcePath');
  const payload = { dry_run: !!dryRun };
  try {
    if (fileEl && fileEl.files && fileEl.files.length > 0) {
      const f = fileEl.files[0];
      payload.zip_base64 = await new Promise((resolve, reject) => {
        const rd = new FileReader();
        rd.onload = () => resolve(String(rd.result || ''));
        rd.onerror = () => reject(new Error('อ่านไฟล์ ZIP ไม่สำเร็จ'));
        rd.readAsDataURL(f);
      });
    } else if (pathEl && pathEl.value.trim()) {
      payload.source_path = pathEl.value.trim();
    } else {
      toast('Please select a .zip file or enter the new version folder path', 'err');
      return;
    }
    box.style.display = 'block';
    box.textContent = dryRun ? 'กำลังตรวจสอบไฟล์ที่จะอัปเดต...' : 'กำลังสำรองข้อมูลและอัปเดตโค้ดอย่างปลอดภัย...';
    let _sp = 15;
    if (typeof _setUpdateProgressUI === 'function') _setUpdateProgressUI('smartUpdate', _sp, dryRun ? 'กำลังตรวจสอบไฟล์ (Dry-Run)...' : 'กำลังสำรองข้อมูลและอัปเดตโค้ด...', true);
    const _sTimer = setInterval(() => {
      if (_sp < 88) {
        _sp = Math.min(88, _sp + 12);
        if (typeof _setUpdateProgressUI === 'function') _setUpdateProgressUI('smartUpdate', _sp, dryRun ? 'กำลังสแกนรายการไฟล์...' : 'กำลังนำเข้าไฟล์โค้ดใหม่...', true);
      }
    }, 350);
    let res;
    try {
      res = await api('/api/system/update', { method: 'POST', body: JSON.stringify(payload) });
    } finally {
      clearInterval(_sTimer);
    }
    if (typeof _setUpdateProgressUI === 'function') _setUpdateProgressUI('smartUpdate', 100, dryRun ? 'ตรวจสอบเสร็จสมบูรณ์' : 'อัปเดตโค้ดเสร็จสมบูรณ์', true);
    toast(res.message || 'Update applied', 'ok');
    box.textContent = [
      res.message,
      res.backup_path ? ('Backup: ' + res.backup_path) : '',
      'Protected user data: ' + (res.preserved_user_data || []).join(', '),
      'Updated files (' + (res.updated_count || 0) + '):',
      ...(res.updated_files || []).map(f => '  • ' + f),
      (res.deleted_count > 0) ? ('Removed / migrated obsolete files (' + res.deleted_count + '):') : '',
      ...((res.deleted_count > 0) ? (res.deleted_files || []).map(f => '  - ' + f) : []),
    ].filter(Boolean).join('\n');
  } catch (e) {
    toast(e.message, 'err');
    if (box) { box.style.display = 'block'; box.textContent = 'Error: ' + e.message; }
  }
}

let providerDetailsCache = {};
