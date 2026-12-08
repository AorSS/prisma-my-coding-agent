/**
 * Reusable UI Component: Online Hot Backup & Restore Panel wired to /api/ops/backups + PrismaI18n
 */
(function (global) {
  'use strict';
  global.PrismaUI = global.PrismaUI || {};

  const _t = (key, params, fallback) =>
    global.PrismaI18n && typeof global.PrismaI18n.t === 'function'
      ? global.PrismaI18n.t(key, params, fallback)
      : fallback;

  let _lastListId = 'prismaBackupList';

  global.PrismaUI.BackupPanel = {
    async refresh(listId = _lastListId) {
      _lastListId = listId;
      const el = document.getElementById(listId);
      if (!el) return;
      try {
        const res = await fetch('/api/ops/backups');
        const data = await res.json();
        const items = data.backups || [];
        if (!items.length) {
          el.innerHTML = global.PrismaUI.EmptyState
            ? global.PrismaUI.EmptyState({
                icon: 'ri-archive-line',
                title: _t('backup.empty_title', null, 'ยังไม่มีชุดสำรองข้อมูล'),
                description: _t('backup.empty_desc', null, 'กดปุ่ม "สร้าง Backup ทันที" เพื่อสำรองฐานข้อมูลและตั้งค่า'),
              })
            : `<div style="font-size:12px;color:var(--text-3)">${_t('backup.empty_title', null, 'ยังไม่มีชุดสำรองข้อมูล')}</div>`;
          return;
        }
        const restoreLabel = _t('backup.restore', null, 'กู้คืน');
        el.innerHTML = items.slice(0, 8).map((b) => {
          const kb = Math.max(1, Math.round((b.size_bytes || 0) / 1024));
          const safeName = String(b.filename || '').replace(/['"<>]/g, '');
          return `<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding:7px 10px;border:1px solid var(--border);border-radius:10px;margin-bottom:6px;font-size:12px">
            <div style="min-width:0">
              <div style="font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${safeName}</div>
              <div style="font-size:11px;color:var(--text-3)">${kb} KB · SHA256: ${String(b.sha256 || '').slice(0, 12)}…</div>
            </div>
            <button type="button" class="btn btn-ghost btn-xs" onclick="window.PrismaUI.BackupPanel.restore('${safeName}')"><i class="ri-history-line"></i> ${restoreLabel}</button>
          </div>`;
        }).join('');
      } catch (e) {
        el.innerHTML = `<div style="font-size:12px;color:#ef4444">${_t('backup.load_error', null, 'โหลดรายการ Backup ไม่สำเร็จ')}</div>`;
      }
    },

    async createNow() {
      const res = await fetch('/api/ops/backups', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ label: 'ui' }),
      });
      const data = await res.json();
      if (data.ok && typeof global.toast === 'function') {
        global.toast(_t('backup.created_ok', { count: data.file_count }, `Backup created (${data.file_count} files)`), 'success');
      }
      await this.refresh();
    },

    async restore(filename) {
      const confirmMsg = _t('backup.confirm_restore', { filename }, `ต้องการกู้คืนข้อมูลจาก ${filename} ใช่ไหม?`);
      const confirmFn = global.prismaDialogConfirm || global.prismaConfirm;
      const ok = typeof confirmFn === 'function'
        ? await confirmFn(confirmMsg, { danger: true, okText: 'กู้คืนข้อมูล' })
        : true;
      if (!ok) return;
      const res = await fetch('/api/ops/backups/restore', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename }),
      });
      const data = await res.json();
      if (typeof global.toast === 'function') {
        global.toast(
          data.ok
            ? _t('backup.restored_ok', { count: data.restored_count }, `Restored (${data.restored_count} files)`)
            : (data.error || _t('backup.restore_fail', null, 'กู้คืนไม่สำเร็จ')),
          data.ok ? 'success' : 'error'
        );
      }
    },
  };

  if (global.PrismaI18n && typeof global.PrismaI18n.onChange === 'function') {
    global.PrismaI18n.onChange(() => {
      if (document.getElementById(_lastListId)) {
        global.PrismaUI.BackupPanel.refresh(_lastListId);
      }
    });
  }
})(window);
