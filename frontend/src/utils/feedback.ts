const SOUND_STORAGE_KEY = 'times-over-sound-enabled';

let sharedAudioCtx: AudioContext | null = null;

function getAudioContext(): AudioContext | null {
  if (typeof window === 'undefined') return null;
  const Ctor =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  if (!sharedAudioCtx) {
    try {
      sharedAudioCtx = new Ctor();
    } catch {
      return null;
    }
  }
  return sharedAudioCtx;
}

export function getSoundEnabled(): boolean {
  try {
    const raw = localStorage.getItem(SOUND_STORAGE_KEY);
    return raw === null ? true : raw === 'true';
  } catch {
    return true;
  }
}

export function setSoundEnabled(enabled: boolean): void {
  try {
    localStorage.setItem(SOUND_STORAGE_KEY, String(enabled));
  } catch {
    // Ignore storage errors
  }
}

export function unlockAudio(): void {
  if (!getSoundEnabled()) return;
  const ctx = getAudioContext();
  if (ctx && ctx.state === 'suspended') {
    void ctx.resume().catch(() => {});
  }
}

function safeVibrate(pattern: number | number[]): void {
  try {
    if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') {
      navigator.vibrate(pattern);
    }
  } catch {
    // Ignore unsupported or blocked vibration
  }
}

function playTone(
  frequency: number,
  durationSec: number,
  options: {
    type?: OscillatorType;
    gain?: number;
    delaySec?: number;
    endFrequency?: number;
  } = {},
): void {
  if (!getSoundEnabled()) return;
  const ctx = getAudioContext();
  if (!ctx) return;
  try {
    if (ctx.state === 'suspended') {
      void ctx.resume().catch(() => {});
    }
    const start = ctx.currentTime + (options.delaySec ?? 0);
    const osc = ctx.createOscillator();
    const gainNode = ctx.createGain();

    osc.type = options.type ?? 'triangle';
    osc.frequency.setValueAtTime(frequency, start);
    if (options.endFrequency !== undefined) {
      osc.frequency.exponentialRampToValueAtTime(options.endFrequency, start + durationSec);
    }

    const peak = options.gain ?? 0.14;
    gainNode.gain.setValueAtTime(0.0001, start);
    gainNode.gain.exponentialRampToValueAtTime(peak, start + 0.015);
    gainNode.gain.exponentialRampToValueAtTime(0.0001, start + durationSec);

    osc.connect(gainNode);
    gainNode.connect(ctx.destination);
    osc.start(start);
    osc.stop(start + durationSec + 0.02);
  } catch {
    // Ignore audio errors
  }
}

export function playGuessFeedback(): void {
  playTone(587.33, 0.08, { type: 'sine', gain: 0.13 });
  playTone(880, 0.12, { type: 'sine', gain: 0.15, delaySec: 0.07 });
  safeVibrate(25);
}

export function playSkipFeedback(): void {
  playTone(340, 0.11, { type: 'triangle', gain: 0.12, endFrequency: 230 });
  safeVibrate([18, 28, 18]);
}

export function playCountdownTick(secondsLeft: number): void {
  const freq = secondsLeft <= 1 ? 1046.5 : 880;
  playTone(freq, 0.06, { type: 'sine', gain: 0.11 });
  safeVibrate(15);
}

export function playTimeoutBuzzer(): void {
  playTone(260, 0.24, { type: 'sawtooth', gain: 0.14, endFrequency: 210 });
  playTone(210, 0.32, { type: 'sawtooth', gain: 0.16, delaySec: 0.22, endFrequency: 165 });
  safeVibrate([180, 75, 220]);
}
