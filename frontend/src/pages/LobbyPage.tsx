import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ApiError, api } from '../api/client';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { RoomShareCard } from '../components/RoomShareCard';
import { SettingsForm } from '../components/SettingsForm';
import { useI18n } from '../i18n/I18nContext';
import type { GameSettings, PlayerSummary, RoomSnapshot } from '../types/api';

interface LobbyPageProps {
  snapshot: RoomSnapshot;
  token: string;
  onSnapshot: (next: RoomSnapshot) => void;
}

export function LobbyPage({ snapshot, token, onSnapshot }: LobbyPageProps) {
  const { t } = useI18n();
  const [entryText, setEntryText] = useState('');
  const [entryError, setEntryError] = useState<string | null>(null);
  const [nearDuplicateText, setNearDuplicateText] = useState<string | null>(null);
  const [editingEntryId, setEditingEntryId] = useState<string | null>(null);
  const [editingEntryText, setEditingEntryText] = useState('');
  const [selectedPlayerId, setSelectedPlayerId] = useState<string | null>(null);
  const [kickCandidate, setKickCandidate] = useState<PlayerSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);

  const hostPlayer = snapshot.players.find((p) => p.isHost);
  const suggested = snapshot.settings.suggestedEntriesPerPlayer;
  const selectedPlayer =
    snapshot.players.find((p) => p.id === selectedPlayerId && p.id !== snapshot.me.id) ?? null;

  const submitEntry = async (textToSubmit: string, allowSimilar: boolean) => {
    const clean = textToSubmit.trim();
    if (!clean) return;
    setBusy(true);
    setEntryError(null);
    setNearDuplicateText(null);
    try {
      const next = await api.addEntry(snapshot.code, token, clean, allowSimilar);
      onSnapshot(next);
      setEntryText((current) => (current.trim() === clean ? '' : current));
    } catch (err) {
      if (err instanceof ApiError && err.code === 'DUPLICATE_ENTRY') {
        setEntryError(t('lobby.duplicate'));
      } else if (err instanceof ApiError && err.code === 'NEAR_DUPLICATE_ENTRY') {
        setNearDuplicateText(clean);
      } else {
        setEntryError(err instanceof Error ? err.message : t('common.errorGeneric'));
      }
    } finally {
      setBusy(false);
    }
  };

  const handleAddEntry = async (e: FormEvent) => {
    e.preventDefault();
    await submitEntry(entryText, false);
  };

  const handleSaveEntryEdit = async (e: FormEvent, entryId: string) => {
    e.preventDefault();
    const clean = editingEntryText.trim();
    if (!clean) return;
    setBusy(true);
    setEntryError(null);
    try {
      const next = await api.updateEntry(snapshot.code, token, entryId, clean);
      onSnapshot(next);
      setEditingEntryId(null);
      setEditingEntryText('');
    } catch (err) {
      if (err instanceof ApiError && err.code === 'DUPLICATE_ENTRY') {
        setEntryError(t('lobby.duplicate'));
      } else {
        setEntryError(err instanceof Error ? err.message : t('common.errorGeneric'));
      }
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteEntry = async (entryId: string) => {
    try {
      const next = await api.deleteEntry(snapshot.code, token, entryId);
      onSnapshot(next);
    } catch {
      // Handled via stream refresh
    }
  };

  const handleClearAll = async () => {
    setConfirmClearOpen(false);
    try {
      const next = await api.clearEntries(snapshot.code, token);
      onSnapshot(next);
    } catch {
      // Ignore
    }
  };

  const handleSettingsChange = async (nextSettings: GameSettings) => {
    try {
      const next = await api.updateSettings(snapshot.code, token, nextSettings);
      onSnapshot(next);
    } catch {
      // Ignore
    }
  };

  const handleTransferHost = async (playerId: string) => {
    setBusy(true);
    try {
      const next = await api.transferHost(snapshot.code, token, playerId);
      onSnapshot(next);
      setSelectedPlayerId(null);
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmKick = async () => {
    const target = kickCandidate;
    setKickCandidate(null);
    if (!target) return;
    setBusy(true);
    try {
      const next = await api.kickPlayer(snapshot.code, token, target.id, true);
      onSnapshot(next);
      setSelectedPlayerId(null);
    } finally {
      setBusy(false);
    }
  };

  const handleContinueToTeams = async () => {
    setBusy(true);
    try {
      const next = await api.setPhase(snapshot.code, token, 'TEAMS');
      onSnapshot(next);
    } catch (err) {
      setEntryError(err instanceof Error ? err.message : t('common.errorGeneric'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <main>
      <h1 className="top">{t('lobby.entriesTitle')}</h1>

      {snapshot.parentRoomCode ? (
        <div style={{ marginBottom: 14 }}>
          <Link
            className="action btn-small"
            to={`/room/${snapshot.parentRoomCode}?stay=1`}
            style={{ width: '100%' }}
          >
            {t('lobby.previousStats', { code: snapshot.parentRoomCode })}
          </Link>
        </div>
      ) : null}

      <RoomShareCard code={snapshot.code} />

      <form className="card" onSubmit={handleAddEntry} autoComplete="off">
        <div className="counter">
          <div>
            <div className="eyebrow">{t('lobby.poolCount')}</div>
            <div className="muted" style={{ margin: '4px 0 0' }}>
              {suggested
                ? t('lobby.yourProgressTarget', {
                    count: snapshot.me.entryCount,
                    target: suggested,
                  })
                : t('lobby.yourProgress', { count: snapshot.me.entryCount })}
            </div>
          </div>
          <span className="num">{snapshot.activeEntriesCount}</span>
        </div>

        <label htmlFor="entry-input">{t('lobby.label')}</label>
        <input
          id="entry-input"
          className={`input ${entryError || nearDuplicateText ? 'invalid' : ''}`}
          aria-invalid={Boolean(entryError || nearDuplicateText)}
          aria-describedby={entryError ? 'entry-error' : undefined}
          maxLength={120}
          value={entryText}
          onChange={(e) => {
            setEntryText(e.target.value);
            if (entryError) setEntryError(null);
            if (nearDuplicateText) setNearDuplicateText(null);
          }}
        />
        {entryError ? (
          <p className="error" id="entry-error" role="alert">
            {entryError}
          </p>
        ) : null}
        {nearDuplicateText ? (
          <div className="warning-box" role="alert">
            <p>{t('lobby.nearDuplicate')}</p>
            <button
              type="button"
              className="btn-small alt"
              disabled={busy}
              onClick={() => void submitEntry(nearDuplicateText, true)}
            >
              {t('lobby.addAnyway')}
            </button>
          </div>
        ) : null}

        <button type="submit" className="primary" disabled={busy || !entryText.trim()}>
          {t('lobby.save')}
        </button>

        {snapshot.myEntries.length > 0 ? (
          <div style={{ marginTop: 18, paddingTop: 14, borderTop: '1px dashed #8f8b81' }}>
            <div className="eyebrow" style={{ marginBottom: 6 }}>
              {t('lobby.myEntriesTitle')}
            </div>
            {snapshot.myEntries.map((entry) => (
              <div className="own-entry-row" key={entry.id}>
                {editingEntryId === entry.id ? (
                  <div className="inline-edit-form">
                    <input
                      className="input"
                      maxLength={120}
                      value={editingEntryText}
                      onChange={(e) => setEditingEntryText(e.target.value)}
                      autoFocus
                    />
                    <div className="pair">
                      <button
                        type="button"
                        className="btn-small"
                        onClick={() => {
                          setEditingEntryId(null);
                          setEditingEntryText('');
                        }}
                      >
                        {t('common.cancel')}
                      </button>
                      <button
                        type="button"
                        className="btn-small primary"
                        disabled={busy || !editingEntryText.trim()}
                        onClick={(ev) => void handleSaveEntryEdit(ev, entry.id)}
                      >
                        {t('common.save')}
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <span>{entry.text}</span>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="icon-btn"
                        aria-label={t('lobby.editEntry', { entry: entry.text })}
                        onClick={() => {
                          setEditingEntryId(entry.id);
                          setEditingEntryText(entry.text);
                        }}
                      >
                        ✎
                      </button>
                      <button
                        type="button"
                        className="icon-btn"
                        aria-label={t('lobby.deleteEntry', { entry: entry.text })}
                        onClick={() => void handleDeleteEntry(entry.id)}
                      >
                        ×
                      </button>
                    </div>
                  </>
                )}
              </div>
            ))}
          </div>
        ) : null}
      </form>

      <section className="card">
        <div className="eyebrow">{t('lobby.playersTitle', { count: snapshot.players.length })}</div>
        {snapshot.me.isHost && snapshot.players.length > 1 ? (
          <p className="muted" style={{ marginBottom: 4 }}>
            {t('lobby.hostActionsHint')}
          </p>
        ) : null}
        <div className="chip-list">
          {snapshot.players.map((p) => {
            const canManage = snapshot.me.isHost && p.id !== snapshot.me.id;
            if (canManage) {
              const isSelected = selectedPlayer?.id === p.id;
              return (
                <button
                  type="button"
                  key={p.id}
                  className={`chip-interactive ${isSelected ? 'selected' : ''}`}
                  aria-expanded={isSelected}
                  onClick={() => setSelectedPlayerId(isSelected ? null : p.id)}
                >
                  <span>{p.displayName}</span>
                  <span className="chip-badge">{p.entryCount}</span>
                </button>
              );
            }
            return (
              <span className={`chip ${p.isHost ? 'chip-host' : ''}`} key={p.id}>
                <span>
                  {p.isHost ? '👑 ' : ''}
                  {p.displayName}
                  {p.id === snapshot.me.id ? ` (${t('common.you')})` : ''}
                </span>
                <span className="chip-badge">{p.entryCount}</span>
              </span>
            );
          })}
        </div>

        {selectedPlayer ? (
          <div className="player-action-bar">
            <strong>{selectedPlayer.displayName}</strong>
            <div className="row-actions">
              <button
                type="button"
                className="btn-small alt"
                disabled={busy}
                aria-label={t('lobby.makeHost', { name: selectedPlayer.displayName })}
                onClick={() => void handleTransferHost(selectedPlayer.id)}
              >
                👑 {t('common.transferHost')}
              </button>
              <button
                type="button"
                className="btn-small"
                disabled={busy}
                aria-label={t('lobby.kickPlayer', { name: selectedPlayer.displayName })}
                onClick={() => setKickCandidate(selectedPlayer)}
              >
                ×
              </button>
            </div>
          </div>
        ) : null}
      </section>

      {snapshot.me.isHost ? (
        <details className="card settings-disclosure">
          <summary>{t('lobby.roomSettings')}</summary>
          <div style={{ marginTop: 12 }}>
            <SettingsForm
              settings={snapshot.settings}
              onChange={(next) => void handleSettingsChange(next)}
              includeLanguage
            />
          </div>
        </details>
      ) : null}

      <div className="push">
        {snapshot.me.isHost ? (
          snapshot.activeEntriesCount > 0 ? (
            <>
              <button
                type="button"
                className="alt"
                disabled={busy}
                onClick={() => void handleContinueToTeams()}
              >
                {t('lobby.done')}
              </button>
              <button
                type="button"
                className="link"
                onClick={() => setConfirmClearOpen(true)}
              >
                {t('lobby.clear')}
              </button>
            </>
          ) : null
        ) : (
          <p className="muted" style={{ textAlign: 'center' }}>
            {t('lobby.waitingForHost', { host: hostPlayer?.displayName ?? t('common.host') })}
          </p>
        )}
      </div>

      <ConfirmDialog
        open={confirmClearOpen}
        title={t('lobby.confirmClear')}
        cancelLabel={t('lobby.cancelClear')}
        confirmLabel={t('lobby.acceptClear')}
        onCancel={() => setConfirmClearOpen(false)}
        onConfirm={() => void handleClearAll()}
      />

      <ConfirmDialog
        open={kickCandidate !== null}
        title={t('lobby.confirmKick', { name: kickCandidate?.displayName ?? '' })}
        cancelLabel={t('lobby.cancelKick')}
        confirmLabel={t('lobby.acceptKick')}
        onCancel={() => setKickCandidate(null)}
        onConfirm={() => void handleConfirmKick()}
      />
    </main>
  );
}
