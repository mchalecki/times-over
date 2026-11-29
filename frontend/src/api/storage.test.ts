import { beforeEach, describe, expect, it } from 'vitest';
import {
  clearRoomSession,
  getLastRoomCode,
  getPreferredDisplayName,
  getRoomSession,
  saveRoomSession,
} from './storage';

describe('room session storage', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('persists and restores per-room sessions case-insensitively', () => {
    saveRoomSession({
      roomCode: 'k7mp',
      playerId: 'p1',
      playerToken: 'secret-tok',
      displayName: 'Ania',
    });

    expect(getRoomSession('K7MP')?.playerToken).toBe('secret-tok');
    expect(getLastRoomCode()).toBe('K7MP');
    expect(getPreferredDisplayName()).toBe('Ania');

    clearRoomSession('k7mp');
    expect(getRoomSession('K7MP')).toBeNull();
    expect(getLastRoomCode()).toBeNull();
  });
});
