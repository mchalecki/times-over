import { useCallback, useEffect, useRef, useState } from 'react';
import type { RoomSnapshot } from '../types/api';
import { ApiError, api } from './client';

export interface RoomStreamState {
  snapshot: RoomSnapshot | null;
  clockOffsetMs: number;
  connected: boolean;
  loading: boolean;
  authInvalid: boolean;
  error: string | null;
  applySnapshot: (next: RoomSnapshot) => void;
  refreshNow: () => Promise<void>;
}

export function useRoomStream(code: string, token: string | null): RoomStreamState {
  const [snapshot, setSnapshot] = useState<RoomSnapshot | null>(null);
  const [clockOffsetMs, setClockOffsetMs] = useState(0);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(Boolean(token));
  const [authInvalid, setAuthInvalid] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const esRef = useRef<EventSource | null>(null);

  const applySnapshot = useCallback((next: RoomSnapshot) => {
    setSnapshot(next);
    setClockOffsetMs(next.serverNow - Date.now());
    setLoading(false);
    setError(null);
  }, []);

  const refreshNow = useCallback(async () => {
    if (!token) return;
    try {
      const fresh = await api.getState(code, token);
      applySnapshot(fresh);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 404)) {
        setAuthInvalid(true);
        setLoading(false);
      } else {
        setError(err instanceof Error ? err.message : 'Error');
        setLoading(false);
      }
    }
  }, [code, token, applySnapshot]);

  useEffect(() => {
    if (!token) {
      setSnapshot(null);
      setLoading(false);
      setConnected(false);
      return;
    }

    setLoading(true);
    setAuthInvalid(false);
    let cancelled = false;
    let reconnectTimer: number | null = null;

    void refreshNow();

    const connect = () => {
      if (cancelled) return;
      const url = `/api/rooms/${encodeURIComponent(code)}/stream?token=${encodeURIComponent(token)}`;
      const es = new EventSource(url);
      esRef.current = es;

      es.addEventListener('open', () => {
        if (!cancelled) setConnected(true);
      });

      es.addEventListener('state', (event: MessageEvent<string>) => {
        if (cancelled) return;
        try {
          const parsed = JSON.parse(event.data) as RoomSnapshot;
          applySnapshot(parsed);
          setConnected(true);
        } catch {
          // Ignore malformed frame
        }
      });

      es.addEventListener('kicked', () => {
        if (cancelled) return;
        es.close();
        esRef.current = null;
        setAuthInvalid(true);
        setConnected(false);
      });

      es.addEventListener('error', () => {
        if (cancelled) return;
        setConnected(false);
        es.close();
        esRef.current = null;
        if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
        reconnectTimer = window.setTimeout(() => {
          void refreshNow();
          connect();
        }, 1500);
      });
    };

    connect();

    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        void refreshNow();
      }
    };
    document.addEventListener('visibilitychange', handleVisibility);

    return () => {
      cancelled = true;
      document.removeEventListener('visibilitychange', handleVisibility);
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      esRef.current?.close();
      esRef.current = null;
    };
  }, [code, token, applySnapshot, refreshNow]);

  return {
    snapshot,
    clockOffsetMs,
    connected,
    loading,
    authInvalid,
    error,
    applySnapshot,
    refreshNow,
  };
}
