import { useId, useState } from 'react';
import { api } from '../api/client';
import { HostTransferPanel } from '../components/HostTransferPanel';
import { useI18n } from '../i18n/I18nContext';
import type { RoomSnapshot } from '../types/api';

interface ScoreboardPageProps {
  snapshot: RoomSnapshot;
  token: string;
  onSnapshot: (next: RoomSnapshot) => void;
}

export function ScoreboardPage({ snapshot, token, onSnapshot }: ScoreboardPageProps) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const captionId = useId();

  const isLastRound = snapshot.currentRound >= snapshot.settings.numberOfRounds;
  const hostPlayer = snapshot.players.find((p) => p.isHost);

  const handleNextRound = async () => {
    setBusy(true);
    try {
      const next = await api.advanceRound(snapshot.code, token);
      onSnapshot(next);
    } finally {
      setBusy(false);
    }
  };

  const handleReviewLastTurn = async () => {
    setBusy(true);
    try {
      const next = await api.reopenPreviousTurn(snapshot.code, token);
      onSnapshot(next);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="hero">
      <h1 className="top">{t('scores.title', { number: snapshot.currentRound })}</h1>

      <div
        className="card score-scroll"
        tabIndex={0}
        role="region"
        aria-labelledby={captionId}
      >
        <table className="scores">
          <caption id={captionId} className="sr-only">
            {t('scores.tableCaption')}
          </caption>
          <thead>
            <tr>
              <th scope="col" />
              {snapshot.teams.map((team) => (
                <th scope="col" key={team.id}>
                  {team.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {snapshot.scores.map((roundRow, roundIdx) => (
              <tr key={roundIdx}>
                <th scope="row">{t('game.round', { number: roundIdx + 1 })}</th>
                {roundRow.map((score, teamIdx) => (
                  <td key={teamIdx}>{score !== null ? score : '-'}</td>
                ))}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">{t('scores.total')}</th>
              {snapshot.totals.map((total, idx) => (
                <td key={idx}>{total}</td>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>

      <div className="push">
        {snapshot.me.isHost ? (
          <button
            type="button"
            className="primary"
            disabled={busy}
            onClick={() => void handleNextRound()}
          >
            {t(isLastRound ? 'scores.end' : 'scores.next')}
          </button>
        ) : (
          <p className="muted" style={{ color: '#23283e', textAlign: 'center' }}>
            {t('scores.waitingForHost', { host: hostPlayer?.displayName ?? t('common.host') })}
          </p>
        )}

        {snapshot.canReviewPreviousTurn ? (
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleReviewLastTurn()}
          >
            {t('scores.reviewLastTurn')}
          </button>
        ) : null}

        <HostTransferPanel snapshot={snapshot} token={token} onSnapshot={onSnapshot} />
      </div>
    </main>
  );
}
