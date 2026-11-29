import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { clearRoomSession, getRoomSession, saveRoomSession } from '../api/storage';
import { useRoomStream } from '../api/useRoomStream';
import { BrandHeader } from '../components/BrandHeader';
import { useI18n } from '../i18n/I18nContext';
import type { StoredPlayerSession } from '../types/api';
import { GamePage } from './GamePage';
import { JoinRoomPage } from './JoinRoomPage';
import { LobbyPage } from './LobbyPage';
import { ScoreboardPage } from './ScoreboardPage';
import { StatsPage } from './StatsPage';
import { TeamSetupPage } from './TeamSetupPage';

export function RoomPage() {
  const { code: rawCode = '' } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const code = rawCode.trim().toUpperCase();
  const stayOnStats = searchParams.get('stay') === '1';
  const { t } = useI18n();

  const [session, setSession] = useState<StoredPlayerSession | null>(() =>
    code ? getRoomSession(code) : null,
  );
  const [claimingHost, setClaimingHost] = useState(false);

  useEffect(() => {
    setSession(code ? getRoomSession(code) : null);
  }, [code]);

  const stream = useRoomStream(code, session?.playerToken ?? null);

  useEffect(() => {
    if (stream.authInvalid && code) {
      clearRoomSession(code);
      setSession(null);
    }
  }, [stream.authInvalid, code]);

  // Instant Rematch: automatically move all connected phones into the new rematch room
  // carrying over their existing playerToken (no QR rescan or name re-entry!).
  const rematchCode = stream.snapshot?.rematchRoomCode ?? null;
  useEffect(() => {
    if (!rematchCode || !session || stayOnStats) return;
    saveRoomSession({
      roomCode: rematchCode,
      playerId: session.playerId,
      playerToken: session.playerToken,
      displayName: session.displayName,
    });
    navigate(`/room/${rematchCode}`, { replace: true });
  }, [rematchCode, session, stayOnStats, navigate]);

  const handleClaimHost = async () => {
    if (!session || !stream.snapshot) return;
    setClaimingHost(true);
    try {
      const next = await api.claimHost(stream.snapshot.code, session.playerToken);
      stream.applySnapshot(next);
    } finally {
      setClaimingHost(false);
    }
  };

  if (!code) {
    return (
      <>
        <BrandHeader />
        <main>
          <h1 className="top">{t('home.roomNotFound')}</h1>
          <div className="push">
            <Link className="action primary" to="/">
              {t('common.backHome')}
            </Link>
          </div>
        </main>
      </>
    );
  }

  if (!session) {
    return (
      <>
        <BrandHeader roomCode={code} />
        <JoinRoomPage code={code} onJoined={setSession} />
      </>
    );
  }

  if (stream.loading || !stream.snapshot) {
    return (
      <>
        <BrandHeader roomCode={code} />
        <main>
          <h1 className="top">{t('common.loading')}</h1>
          {stream.error ? <p className="error">{stream.error}</p> : null}
        </main>
      </>
    );
  }

  const snap = stream.snapshot;

  return (
    <>
      <BrandHeader roomCode={snap.code} />

      {snap.canClaimHost ? (
        <div
          style={{
            position: 'fixed',
            bottom: 12,
            left: '50%',
            transform: 'translateX(-50%)',
            width: 'min(480px, calc(100vw - 32px))',
            zIndex: 12,
          }}
        >
          <div className="card banner-card" style={{ marginBottom: 0, padding: 14 }}>
            <span style={{ fontWeight: 700, fontSize: 14 }}>{t('common.claimHostPrompt')}</span>
            <button
              type="button"
              className="primary btn-small"
              style={{ width: '100%' }}
              disabled={claimingHost}
              onClick={() => void handleClaimHost()}
            >
              {t('common.claimHostButton')}
            </button>
          </div>
        </div>
      ) : null}

      {!stream.connected ? (
        <div
          style={{
            position: 'fixed',
            bottom: snap.canClaimHost ? 112 : 12,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 10,
          }}
        >
          <div className="status-banner">{t('common.reconnecting')}</div>
        </div>
      ) : null}

      {snap.phase === 'LOBBY' ? (
        <LobbyPage
          snapshot={snap}
          token={session.playerToken}
          onSnapshot={stream.applySnapshot}
        />
      ) : null}

      {snap.phase === 'TEAMS' ? (
        <TeamSetupPage
          snapshot={snap}
          token={session.playerToken}
          onSnapshot={stream.applySnapshot}
        />
      ) : null}

      {snap.phase === 'PLAYING' ? (
        <GamePage
          snapshot={snap}
          token={session.playerToken}
          clockOffsetMs={stream.clockOffsetMs}
          onSnapshot={stream.applySnapshot}
          onRefresh={stream.refreshNow}
        />
      ) : null}

      {snap.phase === 'ROUND_SUMMARY' ? (
        <ScoreboardPage
          snapshot={snap}
          token={session.playerToken}
          onSnapshot={stream.applySnapshot}
        />
      ) : null}

      {snap.phase === 'FINISHED' ? (
        <StatsPage
          snapshot={snap}
          token={session.playerToken}
          session={session}
          onSnapshot={stream.applySnapshot}
        />
      ) : null}
    </>
  );
}
