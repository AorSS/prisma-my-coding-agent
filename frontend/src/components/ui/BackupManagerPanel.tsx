import React, { useCallback, useEffect, useState } from 'react';
import { useI18n } from '../../i18n/I18nContext';
import { Button } from './Button';
import { Card } from './Card';
import { Badge } from './Badge';
import { EmptyState } from './EmptyState';

export interface BackupEntry {
  backup_id?: string;
  filename?: string;
  created_at?: string;
  size_bytes?: number;
  sha256?: string;
  label?: string;
}

export interface BackupManagerPanelProps {
  apiBaseUrl?: string;
}

export const BackupManagerPanel: React.FC<BackupManagerPanelProps> = ({ apiBaseUrl = '' }) => {
  const { t } = useI18n();
  const [backups, setBackups] = useState<BackupEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string>('');

  const loadBackups = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetch(`${apiBaseUrl}/api/ops/backups`);
      const data = await res.json();
      setBackups(Array.isArray(data?.backups) ? data.backups : []);
    } catch {
      setStatusMsg(t('backup.load_error', undefined, 'Failed to load backups'));
    } finally {
      setLoading(false);
    }
  }, [apiBaseUrl, t]);

  useEffect(() => {
    void loadBackups();
  }, [loadBackups]);

  const createBackup = async () => {
    setLoading(true);
    setStatusMsg('');
    try {
      const res = await fetch(`${apiBaseUrl}/api/ops/backups`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ label: 'spa-manual' }),
      });
      const data = await res.json();
      if (data?.ok) {
        setStatusMsg(t('backup.created_ok', { count: data.file_count || 1 }, 'Backup created'));
        await loadBackups();
      } else {
        setStatusMsg(data?.error || t('backup.restore_fail', undefined, 'Backup failed'));
      }
    } finally {
      setLoading(false);
    }
  };

  const restoreBackup = async (filename: string) => {
    setLoading(true);
    try {
      const res = await fetch(`${apiBaseUrl}/api/ops/backups/restore`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename }),
      });
      const data = await res.json();
      setStatusMsg(
        data?.ok
          ? t('backup.restored_ok', { count: data.restored_count || 1 }, 'Restored successfully')
          : data?.error || t('backup.restore_fail', undefined, 'Restore failed')
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <Card
      title={t('backup.title', undefined, 'Online Hot Backup & Restore')}
      subtitle={t('backup.subtitle', undefined, 'Online SQLite snapshots with SHA-256 verification')}
      actions={
        <div className="flex items-center gap-2">
          <Button size="xs" variant="secondary" onClick={loadBackups} loading={loading}>
            {t('backup.refresh', undefined, 'Refresh')}
          </Button>
          <Button size="xs" variant="primary" onClick={createBackup} loading={loading}>
            + {t('backup.create_now', undefined, 'Create Backup Now')}
          </Button>
        </div>
      }
    >
      {statusMsg && <p className="mb-3 text-xs text-indigo-300">{statusMsg}</p>}
      {backups.length === 0 ? (
        <EmptyState
          title={t('backup.empty_title', undefined, 'No backups yet')}
          description={t('backup.empty_desc', undefined, 'Click Create Backup Now to snapshot your database.')}
        />
      ) : (
        <ul className="space-y-2">
          {backups.map((b) => {
            const key = b.filename || b.backup_id || 'snapshot';
            return (
              <li
                key={key}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs"
              >
                <div>
                  <div className="font-mono font-medium text-slate-100">{key}</div>
                  <div className="text-slate-400">
                    {b.created_at || 'Snapshot'} · {Math.round((b.size_bytes || 0) / 1024)} KB
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {b.sha256 && <Badge tone="ok">SHA-256</Badge>}
                  <Button size="xs" variant="info" onClick={() => restoreBackup(key)}>
                    {t('backup.restore', undefined, 'Restore')}
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
};
