import React from 'react';
import { X } from 'lucide-react';
import { useI18n } from '../i18n/I18nContext';
import { Badge, BackupManagerPanel, Card, LanguageSwitcher } from './ui';

export default function SettingsPanel({ open, state, onClose, apiBaseUrl = '' }) {
  const { t, dir } = useI18n();
  if (!open) return null;
  return (
    <div dir={dir} className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-2xl max-h-[85vh] overflow-y-auto rounded-2xl border border-zinc-800 bg-zinc-900 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <h2 className="text-base font-semibold text-zinc-100">
              {t('settings.title', undefined, 'Prisma System Settings')}
            </h2>
            <Badge tone="accent">{state?.server_version || 'v208'}</Badge>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close', undefined, 'Close')}
            className="p-1.5 rounded-lg hover:bg-zinc-800 text-zinc-400"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <Card title={t('settings.runtime_info', undefined, 'Runtime Info')}>
          <div className="space-y-2 text-xs text-zinc-300">
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">{t('settings.active_profile', undefined, 'Active Profile')}</span>
              <span>@{state?.active_profile || 'prisma'}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-zinc-800">
              <span className="text-zinc-400">{t('settings.active_model', undefined, 'Active Model')}</span>
              <span>{state?.model || 'default'}</span>
            </div>
            <div className="flex items-center justify-between py-1.5">
              <span className="text-zinc-400">{t('settings.language', undefined, 'Language')}</span>
              <LanguageSwitcher apiBaseUrl={apiBaseUrl} />
            </div>
          </div>
        </Card>

        <BackupManagerPanel apiBaseUrl={apiBaseUrl} />
      </div>
    </div>
  );
}
