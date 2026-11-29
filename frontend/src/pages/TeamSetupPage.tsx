import { useState, type FormEvent } from 'react';
import { api } from '../api/client';
import { useI18n } from '../i18n/I18nContext';
import type { RoomSnapshot } from '../types/api';

interface TeamSetupPageProps {
  snapshot: RoomSnapshot;
  token: string;
  onSnapshot: (next: RoomSnapshot) => void;
}

export function TeamSetupPage({ snapshot, token, onSnapshot }: TeamSetupPageProps) {
  const { t } = useI18n();
  const teamCount = snapshot.settings.numberOfTeams;

  const [teamNames, setTeamNames] = useState<string[]>(() =>
    Array.from({ length: teamCount }, (_, i) => snapshot.teams[i]?.name ?? ''),
  );
  // Map playerId -> teamIndex (or null if unassigned)
  const [assignments, setAssignments] = useState<Record<string, number | null>>(() => {
    const initial: Record<string, number | null> = {};
    for (const p of snapshot.players) {
      const teamIdx = snapshot.teams.findIndex((tm) => tm.id === p.teamId);
      initial[p.id] = teamIdx >= 0 ? teamIdx : null;
    }
    return initial;
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const hostPlayer = snapshot.players.find((p) => p.isHost);

  const shufflePlayers = () => {
    const shuffled = [...snapshot.players];
    for (let i = shuffled.length - 1; i > 0; i -= 1) {
      const j = Math.floor(Math.random() * (i + 1));
      [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
    }
    const next: Record<string, number | null> = {};
    shuffled.forEach((p, idx) => {
      next[p.id] = idx % teamCount;
    });
    setAssignments(next);
  };

  const togglePlayerTeam = (playerId: string, teamIdx: number) => {
    setAssignments((prev) => ({
      ...prev,
      [playerId]: prev[playerId] === teamIdx ? null : teamIdx,
    }));
  };

  const handleBack = async () => {
    setBusy(true);
    try {
      const next = await api.setPhase(snapshot.code, token, 'LOBBY');
      onSnapshot(next);
    } finally {
      setBusy(false);
    }
  };

  const handleStart = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const payload = Array.from({ length: teamCount }, (_, idx) => ({
        name: teamNames[idx]?.trim() || t('teams.numbered', { number: idx + 1 }),
        playerIds: snapshot.players
          .filter((p) => assignments[p.id] === idx)
          .map((p) => p.id),
      }));
      const next = await api.startGame(snapshot.code, token, payload);
      onSnapshot(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.errorGeneric'));
    } finally {
      setBusy(false);
    }
  };

  if (!snapshot.me.isHost) {
    return (
      <main>
        <h1 className="top">{t('teams.title')}</h1>
        <section className="card">
          <p>{t('teams.waitingForHost', { host: hostPlayer?.displayName ?? t('common.host') })}</p>
          <div className="chip-list">
            {snapshot.players.map((p) => (
              <span className={`chip ${p.isHost ? 'chip-host' : ''}`} key={p.id}>
                {p.displayName}
              </span>
            ))}
          </div>
        </section>
      </main>
    );
  }

  return (
    <main>
      <h1 className="top">{t('teams.title')}</h1>
      <form id="team-names-form" className="card" onSubmit={handleStart} autoComplete="off">
        {snapshot.players.length > 1 ? (
          <div style={{ marginBottom: 16 }}>
            <p className="muted" style={{ marginTop: 0 }}>
              {t('teams.assignHint')}
            </p>
            <button type="button" className="btn-small alt" onClick={shufflePlayers}>
              {t('teams.shuffle')}
            </button>
          </div>
        ) : null}

        {Array.from({ length: teamCount }, (_, idx) => (
          <div className="team-field" key={idx}>
            <label htmlFor={`team-${idx}`}>{t('teams.numbered', { number: idx + 1 })}</label>
            <input
              id={`team-${idx}`}
              className="input"
              maxLength={40}
              placeholder={t('teams.numbered', { number: idx + 1 })}
              value={teamNames[idx] ?? ''}
              onChange={(e) => {
                const copy = [...teamNames];
                copy[idx] = e.target.value;
                setTeamNames(copy);
              }}
            />
            {snapshot.players.length > 1 ? (
              <div className="chip-list">
                {snapshot.players.map((p) => {
                  const selected = assignments[p.id] === idx;
                  return (
                    <button
                      type="button"
                      key={p.id}
                      className={`chip-btn ${selected ? 'active' : ''}`}
                      aria-pressed={selected}
                      onClick={() => togglePlayerTeam(p.id, idx)}
                    >
                      {p.displayName}
                    </button>
                  );
                })}
              </div>
            ) : null}
          </div>
        ))}
        {error ? (
          <p className="error" role="alert" style={{ marginTop: 12 }}>
            {error}
          </p>
        ) : null}
      </form>

      <div className="push">
        <button type="submit" form="team-names-form" className="primary" disabled={busy}>
          {t('teams.continue')}
        </button>
        <button type="button" onClick={() => void handleBack()} disabled={busy}>
          {t('teams.backToLobby')}
        </button>
      </div>
    </main>
  );
}
