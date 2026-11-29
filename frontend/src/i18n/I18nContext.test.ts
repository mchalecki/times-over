import { describe, expect, it } from 'vitest';
import { translate } from './I18nContext';

describe('i18n translate', () => {
  it('interpolates named placeholders in Polish and English', () => {
    expect(translate('pl', 'game.round', { number: 2 })).toBe('Runda 2');
    expect(translate('en', 'game.round', { number: 2 })).toBe('Round 2');
    expect(translate('pl', 'game.turnSummary', { team: 'Alfa' })).toBe('Koniec tury · Alfa');
  });

  it('returns the key if missing', () => {
    expect(translate('pl', 'non.existent.key')).toBe('non.existent.key');
  });
});
