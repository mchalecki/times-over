import { useState } from 'react';
import { Link } from 'react-router-dom';
import { getLocalDefaultSettings, saveLocalDefaultSettings } from '../api/storage';
import { BrandHeader } from '../components/BrandHeader';
import { SettingsForm } from '../components/SettingsForm';
import { useI18n } from '../i18n/I18nContext';
import type { GameSettings } from '../types/api';

export function LocalSettingsPage() {
  const { t } = useI18n();
  const [settings, setSettings] = useState<GameSettings>(() => getLocalDefaultSettings());

  const handleChange = (next: GameSettings) => {
    setSettings(next);
    saveLocalDefaultSettings(next);
  };

  return (
    <>
      <BrandHeader />
      <main>
        <h1 className="top">{t('settings.title')}</h1>
        <SettingsForm settings={settings} onChange={handleChange} includeLanguage />
        <div className="push">
          <Link className="action primary" to="/">
            {t('settings.home')}
          </Link>
        </div>
      </main>
    </>
  );
}
