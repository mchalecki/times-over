import { useId } from 'react';
import { useI18n } from '../i18n/I18nContext';
import type { DuplicatePolicy, GameSettings } from '../types/api';

interface SettingsFormProps {
  settings: GameSettings;
  onChange: (next: GameSettings) => void;
  includeLanguage?: boolean;
  disabled?: boolean;
}

export function SettingsForm({
  settings,
  onChange,
  includeLanguage = false,
  disabled = false,
}: SettingsFormProps) {
  const { t, lang, options, selectLanguage } = useI18n();
  const idPrefix = useId();

  const updateNum = (field: keyof GameSettings, raw: string, min: number, max: number) => {
    const parsed = Number.parseInt(raw, 10);
    if (Number.isNaN(parsed)) return;
    const clamped = Math.min(max, Math.max(min, parsed));
    onChange({ ...settings, [field]: clamped });
  };

  return (
    <div>
      {includeLanguage ? (
        <>
          <label htmlFor={`${idPrefix}-lang`}>{t('settings.language')}</label>
          <select
            id={`${idPrefix}-lang`}
            name="language"
            className="field select"
            value={lang}
            onChange={(e) => selectLanguage(e.target.value)}
          >
            {options.map((opt) => (
              <option key={opt.code} value={opt.code} lang={opt.code}>
                {opt.name}
              </option>
            ))}
          </select>
        </>
      ) : null}

      <label htmlFor={`${idPrefix}-teams`}>{t('settings.teams')}</label>
      <input
        id={`${idPrefix}-teams`}
        className="field"
        type="number"
        min={2}
        max={12}
        disabled={disabled}
        value={settings.numberOfTeams}
        onChange={(e) => updateNum('numberOfTeams', e.target.value, 2, 12)}
      />

      <label htmlFor={`${idPrefix}-rounds`}>{t('settings.rounds')}</label>
      <input
        id={`${idPrefix}-rounds`}
        className="field"
        type="number"
        min={1}
        max={10}
        disabled={disabled}
        value={settings.numberOfRounds}
        onChange={(e) => updateNum('numberOfRounds', e.target.value, 1, 10)}
      />

      <label htmlFor={`${idPrefix}-seconds`}>{t('settings.seconds')}</label>
      <input
        id={`${idPrefix}-seconds`}
        className="field"
        type="number"
        min={5}
        max={300}
        disabled={disabled}
        value={settings.secondsPerTry}
        onChange={(e) => updateNum('secondsPerTry', e.target.value, 5, 300)}
      />

      <label htmlFor={`${idPrefix}-penalty`}>{t('settings.skipPenalty')}</label>
      <input
        id={`${idPrefix}-penalty`}
        className="field"
        type="number"
        min={0}
        max={60}
        disabled={disabled}
        value={settings.secondsSubtractedForSkip}
        onChange={(e) => updateNum('secondsSubtractedForSkip', e.target.value, 0, 60)}
      />

      <label htmlFor={`${idPrefix}-suggested`}>{t('settings.suggestedEntries')}</label>
      <input
        id={`${idPrefix}-suggested`}
        className="field"
        type="number"
        min={1}
        max={50}
        disabled={disabled}
        value={settings.suggestedEntriesPerPlayer ?? ''}
        onChange={(e) => {
          if (!e.target.value.trim()) {
            onChange({ ...settings, suggestedEntriesPerPlayer: null });
            return;
          }
          updateNum('suggestedEntriesPerPlayer', e.target.value, 1, 50);
        }}
      />

      <label htmlFor={`${idPrefix}-policy`}>{t('settings.duplicates')}</label>
      <select
        id={`${idPrefix}-policy`}
        name="duplicatePolicy"
        className="field select"
        disabled={disabled}
        value={settings.duplicatePolicy}
        onChange={(e) =>
          onChange({ ...settings, duplicatePolicy: e.target.value as DuplicatePolicy })
        }
      >
        <option value="dont_allow">{t('settings.reject')}</option>
        <option value="remove_silently">{t('settings.remove')}</option>
      </select>
    </div>
  );
}
