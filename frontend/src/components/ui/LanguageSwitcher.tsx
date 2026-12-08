import React from 'react';
import { DEFAULT_LOCALES, useI18n } from '../../i18n/I18nContext';
export type { LocaleItem } from '../../i18n/I18nContext';

export interface LanguageSwitcherProps {
  apiBaseUrl?: string;
  value?: string;
  onChange?: (locale: string, messages: Record<string, string>) => void;
}

export const LanguageSwitcher: React.FC<LanguageSwitcherProps> = ({
  apiBaseUrl = '',
  value,
  onChange,
}) => {
  const { locale, locales, messages, setLocale, t } = useI18n();
  const list = locales.length > 0 ? locales : DEFAULT_LOCALES;
  const activeLocale = value || locale;

  const handleSelect = async (nextLocale: string) => {
    await setLocale(nextLocale);
    if (onChange) {
      try {
        const res = await fetch(`${apiBaseUrl}/api/i18n/${encodeURIComponent(nextLocale)}`);
        const data = res.ok ? await res.json() : { messages };
        onChange(nextLocale, data.messages || {});
      } catch {
        onChange(nextLocale, {});
      }
    }
  };

  return (
    <label className="inline-flex items-center gap-2 text-xs text-slate-300">
      <span>{t('settings.language', undefined, 'Language')}</span>
      <select
        value={activeLocale}
        onChange={(e) => void handleSelect(e.target.value)}
        className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs text-slate-100"
      >
        {list.map((loc) => (
          <option key={loc.code} value={loc.code}>
            {loc.name}
          </option>
        ))}
      </select>
    </label>
  );
};
