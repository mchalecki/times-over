import { useEffect, useId, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { saveRoomSession } from '../api/storage';
import { useI18n } from '../i18n/I18nContext';
import type { RoomSnapshot, RoomStats, StoredPlayerSession } from '../types/api';

interface StatsPageProps {
  snapshot: RoomSnapshot;
  token: string;
  session: StoredPlayerSession;
  onSnapshot: (next: RoomSnapshot) => void;
}

function formatSeconds(ms: number | null): string {
  if (ms === null) return '—';
  return `${(ms / 1000).toFixed(1)}`;
}

export function StatsPage({ snapshot, token, session, onSnapshot }: StatsPageProps) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [stats, setStats] = useState<RoomStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [rematchBusy, setRematchBusy] = useState(false);
  const [recapCopied, setRecapCopied] = useState(false);
  const captionId = useId();

  useEffect(() => {
    let active = true;
    api
      .getStats(snapshot.code, token)
      .then((res) => {
        if (active) setStats(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : t('common.errorGeneric'));
      });
    return () => {
      active = false;
    };
  }, [snapshot.code, token, t]);

  const goToRematchRoom = (rematchCode: string) => {
    saveRoomSession({
      roomCode: rematchCode,
      playerId: session.playerId,
      playerToken: session.playerToken,
      displayName: session.displayName,
    });
    navigate(`/room/${rematchCode}`);
  };

  const handleRematch = async () => {
    setRematchBusy(true);
    try {
      const next = await api.createRematch(snapshot.code, token);
      onSnapshot(next);
      if (next.rematchRoomCode) {
        goToRematchRoom(next.rematchRoomCode);
      }
    } finally {
      setRematchBusy(false);
    }
  };

  const buildRecapText = (data: RoomStats): string => {
    const winnerText =
      data.winners.length > 1
        ? t('stats.winnerTie', { teams: data.winners.join(' & ') })
        : t('stats.winnerSingle', { team: data.winners[0] ?? '—' });

    const scoreSummary = data.teams
      .map((team, idx) => `${team.name}: ${data.totals[idx] ?? 0}`)
      .join(' | ');

    const lines = [
      t('stats.recapHeader', { code: data.roomCode }),
      `🏆 ${winnerText}`,
      `📊 ${scoreSummary}`,
    ];

    if (data.awards.length > 0) {
      lines.push('');
      for (const award of data.awards) {
        lines.push(
          `${t(`stats.award.${award.code}.title`)}: ${award.winnerName} (${award.metricValue})`,
        );
      }
    }
    return lines.join('\n');
  };

  const handleShareRecap = async () => {
    if (!stats) return;
    const text = buildRecapText(stats);
    try {
      if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
        await navigator.share({ title: t('brand.name'), text });
        return;
      }
    } catch {
      // User dismissed share sheet or share unavailable; fall back to clipboard
    }
    try {
      await navigator.clipboard.writeText(text);
      setRecapCopied(true);
      window.setTimeout(() => setRecapCopied(false), 2200);
    } catch {
      window.prompt(t('stats.shareRecap'), text);
    }
  };

  const downloadJson = () => {
    if (!stats) return;
    const blob = new Blob([JSON.stringify(stats, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `times-over-${stats.roomCode}-stats.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  if (error) {
    return (
      <main className="hero">
        <h1 className="top">{t('stats.title')}</h1>
        <p className="error">{error}</p>
        <div className="push">
          <Link className="action primary" to="/">
            {t('stats.playAgain')}
          </Link>
        </div>
      </main>
    );
  }

  if (!stats) {
    return (
      <main className="hero">
        <h1 className="top">{t('stats.title')}</h1>
        <p>{t('common.loading')}</p>
      </main>
    );
  }

  const hardestWithTrouble = stats.hardestEntries
    .filter((e) => e.skips + e.timeouts > 0)
    .slice(0, 6);
  const maxEntryTrouble = Math.max(1, ...hardestWithTrouble.map((e) => e.skips + e.timeouts));
  const maxAuthorAvg = Math.max(0.1, ...stats.authorStats.map((a) => a.avgSkipsPerEntry));
  const maxRoundAvg = Math.max(1, ...stats.roundStats.map((r) => r.avgGuessMs ?? 0));

  const winnerLine =
    stats.winners.length > 1
      ? t('stats.winnerTie', { teams: stats.winners.join(' & ') })
      : t('stats.winnerSingle', { team: stats.winners[0] ?? '—' });

  return (
    <main className="hero">
      <h1 className="top">{t('stats.title')}</h1>

      {snapshot.rematchRoomCode ? (
        <section className="card banner-card">
          <strong>{t('stats.rematchReady', { code: snapshot.rematchRoomCode })}</strong>
          <button
            type="button"
            className="primary"
            onClick={() => goToRematchRoom(snapshot.rematchRoomCode!)}
          >
            {t('stats.joinRematch', { code: snapshot.rematchRoomCode })}
          </button>
        </section>
      ) : null}

      <section className="card" style={{ background: '#ffe7bf' }}>
        <div className="eyebrow">#{stats.roomCode}</div>
        <h2 style={{ margin: '8px 0 0' }}>{winnerLine}</h2>
      </section>

      <div className="kpi-grid" style={{ marginTop: 16 }}>
        <div className="kpi-box">
          <span className="kpi-value">{stats.totalTurns}</span>
          <span className="eyebrow">{t('stats.overviewTurns')}</span>
        </div>
        <div className="kpi-box">
          <span className="kpi-value">{stats.totalSkips + stats.totalTimeouts}</span>
          <span className="eyebrow">{t('stats.overviewSkips')}</span>
        </div>
        <div className="kpi-box">
          <span className="kpi-value">{stats.totalCorrections}</span>
          <span className="eyebrow">{t('stats.overviewCorrections')}</span>
        </div>
      </div>

      {stats.awards.length > 0 ? (
        <section className="card">
          <h2 style={{ marginTop: 0 }}>{t('stats.awardsTitle')}</h2>
          <div className="award-grid">
            {stats.awards.map((award) => (
              <div className="award-item" key={award.code}>
                <div className="award-header">
                  <span>{t(`stats.award.${award.code}.title`)}</span>
                  <span className="eyebrow">{award.metricValue}</span>
                </div>
                <div className="award-winner">{award.winnerName}</div>
                <p className="award-desc">
                  {t(`stats.award.${award.code}.desc`, award.params)}
                </p>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section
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
              {stats.teams.map((team) => (
                <th scope="col" key={team.id}>
                  {team.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {stats.scores.map((row, idx) => (
              <tr key={idx}>
                <th scope="row">{t('game.round', { number: idx + 1 })}</th>
                {row.map((pts, tIdx) => (
                  <td key={tIdx}>{pts}</td>
                ))}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">{t('scores.total')}</th>
              {stats.totals.map((total, idx) => (
                <td key={idx}>{total}</td>
              ))}
            </tr>
          </tfoot>
        </table>
      </section>

      <section className="card">
        <h2 style={{ marginTop: 0 }}>{t('stats.hardestEntries')}</h2>
        {hardestWithTrouble.length === 0 ? (
          <p className="muted">{t('stats.hardestEntriesEmpty')}</p>
        ) : (
          hardestWithTrouble.map((item) => {
            const trouble = item.skips + item.timeouts;
            const widthPct = Math.round((trouble / maxEntryTrouble) * 100);
            return (
              <div className="bar-item" key={item.entryId}>
                <div className="bar-head">
                  <span>{item.text}</span>
                  <span className="eyebrow">
                    {t('stats.skipsLabel', { skips: item.skips })}
                    {item.timeouts > 0
                      ? ` · ${t('stats.timeoutsLabel', { count: item.timeouts })}`
                      : ''}
                  </span>
                </div>
                {item.authorName ? (
                  <div className="muted" style={{ margin: '2px 0 0' }}>
                    {t('stats.byAuthor', { name: item.authorName })}
                  </div>
                ) : null}
                <div className="bar-track" aria-hidden="true">
                  <div className="bar-fill" style={{ width: `${widthPct}%` }} />
                </div>
              </div>
            );
          })
        )}
      </section>

      {stats.authorStats.length > 0 ? (
        <section className="card">
          <h2 style={{ marginTop: 0 }}>{t('stats.hardestAuthors')}</h2>
          {stats.authorStats.map((author) => {
            const widthPct = Math.round((author.avgSkipsPerEntry / maxAuthorAvg) * 100);
            return (
              <div className="bar-item" key={author.playerId ?? author.displayName}>
                <div className="bar-head">
                  <span>{author.displayName}</span>
                  <span className="eyebrow">{author.avgSkipsPerEntry.toFixed(2)}</span>
                </div>
                <div className="muted" style={{ margin: '2px 0 0' }}>
                  {t('stats.authorMeta', {
                    entries: author.entriesCount,
                    avg: author.avgSkipsPerEntry.toFixed(2),
                  })}
                  {author.hardestEntryText ? ` · „${author.hardestEntryText}”` : ''}
                </div>
                <div className="bar-track" aria-hidden="true">
                  <div
                    className="bar-fill"
                    style={{ width: `${Math.max(4, widthPct)}%` }}
                  />
                </div>
              </div>
            );
          })}
        </section>
      ) : null}

      {stats.fastestGuesses.length > 0 ? (
        <section className="card">
          <h2 style={{ marginTop: 0 }}>{t('stats.fastestGuesses')}</h2>
          {stats.fastestGuesses.slice(0, 5).map((item, idx) => (
            <div className="listrow" key={`${item.entryId}-${idx}`}>
              <div className="listrow-text">
                <span>{item.text}</span>
                <span className="listrow-meta">
                  {t('game.round', { number: item.roundNumber })} · {item.teamName}
                  {item.presenterName ? ` · ${item.presenterName}` : ''}
                </span>
              </div>
              <span className="eyebrow">{formatSeconds(item.durationMs)} s</span>
            </div>
          ))}
        </section>
      ) : null}

      <section className="card">
        <h2 style={{ marginTop: 0 }}>{t('stats.roundComparison')}</h2>
        {stats.roundStats.map((r) => {
          const widthPct = r.avgGuessMs ? Math.round((r.avgGuessMs / maxRoundAvg) * 100) : 0;
          return (
            <div className="bar-item" key={r.roundNumber}>
              <div className="bar-head">
                <span>{t('game.round', { number: r.roundNumber })}</span>
                <span className="eyebrow">{formatSeconds(r.avgGuessMs)} s</span>
              </div>
              <div className="muted" style={{ margin: '2px 0 0' }}>
                {t('stats.roundMeta', {
                  avg: formatSeconds(r.avgGuessMs),
                  skips: r.totalSkips + r.totalTimeouts,
                })}
              </div>
              <div className="bar-track" aria-hidden="true">
                <div
                  className="bar-fill green-fill"
                  style={{ width: `${Math.max(6, widthPct)}%` }}
                />
              </div>
            </div>
          );
        })}
      </section>

      {stats.presenterStats.length > 0 ? (
        <section className="card">
          <h2 style={{ marginTop: 0 }}>{t('stats.presenters')}</h2>
          {stats.presenterStats.map((p) => (
            <div className="listrow" key={p.playerId}>
              <div className="listrow-text">
                <span>{p.displayName}</span>
                <span className="listrow-meta">
                  {t('stats.presenterMeta', { turns: p.turnsCount, guessed: p.guessedCount })}
                </span>
              </div>
              <span className="eyebrow">{formatSeconds(p.avgGuessMs)} s</span>
            </div>
          ))}
        </section>
      ) : null}

      <div className="push">
        {snapshot.me.isHost && !snapshot.rematchRoomCode ? (
          <button
            type="button"
            className="primary"
            disabled={rematchBusy}
            onClick={() => void handleRematch()}
          >
            {t('stats.rematch')}
          </button>
        ) : null}

        <button type="button" className="alt" onClick={() => void handleShareRecap()}>
          {recapCopied ? t('stats.recapCopied') : t('stats.shareRecap')}
        </button>

        <button type="button" onClick={downloadJson}>
          {t('stats.downloadJson')}
        </button>

        <Link className="action link" to="/">
          {t('stats.playAgain')}
        </Link>
      </div>
    </main>
  );
}
