import React, { useState } from 'react';
import { useI18n } from '../i18n/I18nContext';
import { Badge, Button, Card } from './ui';

export interface VoicePanelProps {
  apiBaseUrl?: string;
  activeProfile?: string;
}

export const VoicePanel: React.FC<VoicePanelProps> = ({
  apiBaseUrl = '',
  activeProfile = 'prisma',
}) => {
  const { t } = useI18n();
  const [status, setStatus] = useState<'idle' | 'connecting' | 'ready' | 'error'>('idle');
  const [modelName, setModelName] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string>('');

  const initVoiceSession = async () => {
    setStatus('connecting');
    setErrorMsg('');
    try {
      const res = await fetch(`${apiBaseUrl}/api/voice-session`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ profile_id: activeProfile }),
      });
      const data = await res.json();
      if (data?.ok) {
        setModelName(data.model || 'gemini-live');
        setStatus('ready');
      } else {
        setErrorMsg(data?.error || 'Unable to initialize voice session');
        setStatus('error');
      }
    } catch (err) {
      setErrorMsg(String(err));
      setStatus('error');
    }
  };

  return (
    <Card
      title={t('voice.mode', undefined, 'Prisma Voice Mode')}
      subtitle={`@${activeProfile} · Gemini Live & Hybrid`}
      actions={
        <Badge tone={status === 'ready' ? 'ok' : status === 'error' ? 'err' : 'info'}>
          {status === 'ready'
            ? t('status.ready', undefined, 'READY')
            : status === 'connecting'
              ? t('voice.connecting', undefined, 'CONNECTING')
              : status.toUpperCase()}
        </Badge>
      }
    >
      <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-300">
        <div>
          {modelName ? `${t('settings.active_model', undefined, 'Model')}: ${modelName}` : t('voice.ready', undefined, 'Voice ready')}
          {errorMsg && <p className="mt-1 text-rose-400">{errorMsg}</p>}
        </div>
        <Button variant="primary" size="sm" onClick={initVoiceSession} loading={status === 'connecting'}>
          {t('voice.start_session', undefined, 'Start Voice Session')}
        </Button>
      </div>
    </Card>
  );
};
