import { beforeEach, describe, expect, it } from 'vitest';
import { getSoundEnabled, playGuessFeedback, playTimeoutBuzzer, setSoundEnabled } from './feedback';

describe('audio & haptic feedback utilities', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('persists sound mute preference and defaults to enabled', () => {
    expect(getSoundEnabled()).toBe(true);
    setSoundEnabled(false);
    expect(getSoundEnabled()).toBe(false);
    setSoundEnabled(true);
    expect(getSoundEnabled()).toBe(true);
  });

  it('safely no-ops when AudioContext or vibrate are absent in jsdom', () => {
    expect(() => playGuessFeedback()).not.toThrow();
    expect(() => playTimeoutBuzzer()).not.toThrow();
  });
});
