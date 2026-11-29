import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import en from './en.json';
import pl from './pl.json';

const catalogs = { pl, en } as const;
export type LanguageCode = keyof typeof catalogs;

const STORAGE_KEY = 'times-over-language';
const DEFAULT_LANGUAGE: LanguageCode = 'pl';

interface I18nContextValue {
  lang: LanguageCode;
  options: Array<{ code: LanguageCode; name: string }>;
  selectLanguage: (code: string) => void;
  t: (key: string, params?: Record<string, string | number>) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

function resolveKey(obj: Record<string, unknown>, path: string): string {
  const parts = path.split('.');
  let current: unknown = obj;
  for (const part of parts) {
    if (current && typeof current === 'object' && part in current) {
      current = (current as Record<string, unknown>)[part];
    } else {
      return path;
    }
  }
  return typeof current === 'string' ? current : path;
}

export function translate(
  lang: LanguageCode,
  key: string,
  params?: Record<string, string | number>,
): string {
  let template = resolveKey(catalogs[lang] as unknown as Record<string, unknown>, key);
  if (template === key && lang !== DEFAULT_LANGUAGE) {
    template = resolveKey(catalogs[DEFAULT_LANGUAGE] as unknown as Record<string, unknown>, key);
  }
  if (!params) {
    return template;
  }
  return template.replace(/\{\{(\w+)\}\}/g, (_, token: string) =>
    token in params ? String(params[token]) : `{{${token}}}`,
  );
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<LanguageCode>(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    return stored && stored in catalogs ? (stored as LanguageCode) : DEFAULT_LANGUAGE;
  });

  useEffect(() => {
    document.documentElement.lang = lang;
    localStorage.setItem(STORAGE_KEY, lang);
  }, [lang]);

  const value = useMemo<I18nContextValue>(() => {
    const options = (Object.keys(catalogs) as LanguageCode[]).map((code) => ({
      code,
      name: catalogs[code].languageName,
    }));
    return {
      lang,
      options,
      selectLanguage: (code: string) => {
        setLang(code in catalogs ? (code as LanguageCode) : DEFAULT_LANGUAGE);
      },
      t: (key, params) => translate(lang, key, params),
    };
  }, [lang]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    throw new Error('useI18n must be used inside I18nProvider');
  }
  return ctx;
}
