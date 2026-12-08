import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';

export interface LocaleItem {
  code: string;
  name: string;
  dir: 'ltr' | 'rtl';
}

export const DEFAULT_LOCALES: LocaleItem[] = [
  { code: 'th', name: 'ไทย (Thai)', dir: 'ltr' },
  { code: 'en', name: 'English', dir: 'ltr' },
  { code: 'ja', name: '日本語 (Japanese)', dir: 'ltr' },
  { code: 'zh', name: '中文 (Chinese)', dir: 'ltr' },
  { code: 'ko', name: '한국어 (Korean)', dir: 'ltr' },
  { code: 'es', name: 'Español (Spanish)', dir: 'ltr' },
  { code: 'fr', name: 'Français (French)', dir: 'ltr' },
  { code: 'de', name: 'Deutsch (German)', dir: 'ltr' },
  { code: 'vi', name: 'Tiếng Việt (Vietnamese)', dir: 'ltr' },
  { code: 'ar', name: 'العربية (Arabic)', dir: 'rtl' },
];

const RTL_SET = new Set(['ar', 'he', 'fa', 'ur']);

export interface I18nContextValue {
  locale: string;
  dir: 'ltr' | 'rtl';
  locales: LocaleItem[];
  messages: Record<string, string>;
  setLocale: (next: string) => Promise<void>;
  t: (key: string, params?: Record<string, string | number>, fallback?: string) => string;
}

const fallbackTranslate = (
  messages: Record<string, string>,
  key: string,
  params?: Record<string, string | number>,
  fallback?: string
): string => {
  let out = messages[key] || fallback || key;
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      out = out.replaceAll(`{${k}}`, String(v));
    }
  }
  return out;
};

const I18nContext = createContext<I18nContextValue>({
  locale: 'th',
  dir: 'ltr',
  locales: DEFAULT_LOCALES,
  messages: {},
  setLocale: async () => {},
  t: (key, params, fallback) => fallbackTranslate({}, key, params, fallback),
});

export interface I18nProviderProps {
  apiBaseUrl?: string;
  initialLocale?: string;
  children: React.ReactNode;
}

export const I18nProvider: React.FC<I18nProviderProps> = ({
  apiBaseUrl = '',
  initialLocale = 'th',
  children,
}) => {
  const [locales, setLocales] = useState<LocaleItem[]>(DEFAULT_LOCALES);
  const [locale, setLocaleState] = useState<string>(initialLocale);
  const [messages, setMessages] = useState<Record<string, string>>({});
  const dir: 'ltr' | 'rtl' =
    (messages['meta.dir'] as 'ltr' | 'rtl') || (RTL_SET.has(locale.split('-')[0]) ? 'rtl' : 'ltr');

  const setLocale = useCallback(
    async (next: string) => {
      const code = String(next || 'th').toLowerCase().split('-')[0];
      setLocaleState(code);
      try {
        const res = await fetch(`${apiBaseUrl}/api/i18n/${encodeURIComponent(code)}`);
        if (res.ok) {
          const data = await res.json();
          const bundle = (data?.messages || data?.bundle || {}) as Record<string, string>;
          setMessages(bundle);
        }
      } catch {}
      try {
        localStorage.setItem('prisma_locale', code);
      } catch {}
    },
    [apiBaseUrl]
  );

  useEffect(() => {
    let active = true;
    fetch(`${apiBaseUrl}/api/i18n/locales`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && Array.isArray(data?.locales) && data.locales.length > 0) {
          setLocales(data.locales);
        }
      })
      .catch(() => {});
    void setLocale(initialLocale);
    return () => {
      active = false;
    };
  }, [apiBaseUrl, initialLocale, setLocale]);

  useEffect(() => {
    if (typeof document !== 'undefined' && document.documentElement) {
      document.documentElement.lang = locale;
      document.documentElement.dir = dir;
    }
  }, [locale, dir]);

  const t = useCallback(
    (key: string, params?: Record<string, string | number>, fallback?: string) =>
      fallbackTranslate(messages, key, params, fallback),
    [messages]
  );

  return (
    <I18nContext.Provider value={{ locale, dir, locales, messages, setLocale, t }}>
      {children}
    </I18nContext.Provider>
  );
};

export function useI18n(): I18nContextValue {
  return useContext(I18nContext);
}
