import { defaultSettings, type GameSettings, type StoredPlayerSession } from '../types/api';

const SESSIONS_KEY = 'times-over-room-sessions';
const LAST_ROOM_KEY = 'times-over-last-room';
const PREFERRED_NAME_KEY = 'times-over-display-name';
const DEFAULT_SETTINGS_KEY = 'times-over-default-settings';

function readSessions(): Record<string, StoredPlayerSession> {
  try {
    const raw = localStorage.getItem(SESSIONS_KEY);
    return raw ? (JSON.parse(raw) as Record<string, StoredPlayerSession>) : {};
  } catch {
    return {};
  }
}

export function getRoomSession(code: string): StoredPlayerSession | null {
  const norm = code.trim().toUpperCase();
  const sessions = readSessions();
  return sessions[norm] ?? null;
}

export function saveRoomSession(session: StoredPlayerSession): void {
  const norm = session.roomCode.trim().toUpperCase();
  const sessions = readSessions();
  sessions[norm] = { ...session, roomCode: norm };
  localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions));
  localStorage.setItem(LAST_ROOM_KEY, norm);
  localStorage.setItem(PREFERRED_NAME_KEY, session.displayName);
}

export function clearRoomSession(code: string): void {
  const norm = code.trim().toUpperCase();
  const sessions = readSessions();
  delete sessions[norm];
  localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions));
  if (localStorage.getItem(LAST_ROOM_KEY) === norm) {
    localStorage.removeItem(LAST_ROOM_KEY);
  }
}

export function getLastRoomCode(): string | null {
  const code = localStorage.getItem(LAST_ROOM_KEY);
  if (!code) return null;
  return getRoomSession(code) ? code : null;
}

export function getPreferredDisplayName(): string {
  return localStorage.getItem(PREFERRED_NAME_KEY) ?? '';
}

export function getLocalDefaultSettings(): GameSettings {
  try {
    const raw = localStorage.getItem(DEFAULT_SETTINGS_KEY);
    if (!raw) return defaultSettings;
    return { ...defaultSettings, ...(JSON.parse(raw) as Partial<GameSettings>) };
  } catch {
    return defaultSettings;
  }
}

export function saveLocalDefaultSettings(settings: GameSettings): void {
  localStorage.setItem(DEFAULT_SETTINGS_KEY, JSON.stringify(settings));
}
