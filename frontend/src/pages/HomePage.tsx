import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiError, api } from '../api/client';
import {
  getLastRoomCode,
  getLocalDefaultSettings,
  getPreferredDisplayName,
  saveRoomSession,
} from '../api/storage';
import { BrandHeader } from '../components/BrandHeader';
import { useI18n } from '../i18n/I18nContext';

type HomeMode = 'menu' | 'create' | 'join';

export function HomePage() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [mode, setMode] = useState<HomeMode>('menu');
  const [displayName, setDisplayName] = useState(() => getPreferredDisplayName());
  const [roomCode, setRoomCode] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const lastRoomCode = getLastRoomCode();

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = displayName.trim();
    if (!trimmed) {
      setError(t('home.nameRequired'));
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.createRoom(trimmed, getLocalDefaultSettings());
      saveRoomSession({
        roomCode: res.roomCode,
        playerId: res.playerId,
        playerToken: res.playerToken,
        displayName: res.displayName,
      });
      navigate(`/room/${res.roomCode}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.errorGeneric'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleJoin = async (e: FormEvent) => {
    e.preventDefault();
    const trimmedName = displayName.trim();
    const trimmedCode = roomCode.trim().toUpperCase();
    if (!trimmedName) {
      setError(t('home.nameRequired'));
      return;
    }
    if (!trimmedCode) {
      setError(t('home.roomNotFound'));
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.joinRoom(trimmedCode, trimmedName);
      saveRoomSession({
        roomCode: res.roomCode,
        playerId: res.playerId,
        playerToken: res.playerToken,
        displayName: res.displayName,
      });
      navigate(`/room/${res.roomCode}`);
    } catch (err) {
      if (err instanceof ApiError && err.code === 'ROOM_NOT_FOUND') {
        setError(t('home.roomNotFound'));
      } else {
        setError(err instanceof Error ? err.message : t('common.errorGeneric'));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <BrandHeader />
      <main className="hero">
        {mode === 'menu' ? (
          <>
            <div className="stack" aria-hidden="true">
              <div className="sheet back" />
              <div className="sheet mid" />
              <div className="sheet front">
                <img src="/assets/hourglass.svg" alt="" />
              </div>
            </div>
            <h1 className="title">
              {t('brand.firstLine')}
              <br />
              <i>{t('brand.secondLine')}</i>
            </h1>
            {lastRoomCode ? (
              <Link className="action alt" to={`/room/${lastRoomCode}`}>
                {t('home.rejoin', { code: lastRoomCode })}
              </Link>
            ) : null}
            <button
              type="button"
              className="primary"
              onClick={() => {
                setError(null);
                setMode('create');
              }}
            >
              {t('home.newGame')}
            </button>
            <button
              type="button"
              onClick={() => {
                setError(null);
                setMode('join');
              }}
            >
              {t('home.joinGame')}
            </button>
            <Link className="action link" to="/settings">
              {t('settings.title')}
            </Link>
          </>
        ) : null}

        {mode === 'create' ? (
          <>
            <h1 className="top">{t('home.newGame')}</h1>
            <form className="card" onSubmit={handleCreate} autoComplete="off">
              <label htmlFor="create-name">{t('home.yourName')}</label>
              <input
                id="create-name"
                className={`input ${error ? 'invalid' : ''}`}
                value={displayName}
                maxLength={40}
                placeholder={t('home.namePlaceholder')}
                onChange={(e) => setDisplayName(e.target.value)}
                autoFocus
              />
              {error ? (
                <p className="error" role="alert">
                  {error}
                </p>
              ) : null}
              <button type="submit" className="primary" disabled={submitting}>
                {t('home.createSubmit')}
              </button>
            </form>
            <div className="push">
              <button type="button" onClick={() => setMode('menu')}>
                {t('common.backHome')}
              </button>
            </div>
          </>
        ) : null}

        {mode === 'join' ? (
          <>
            <h1 className="top">{t('home.joinGame')}</h1>
            <form className="card" onSubmit={handleJoin} autoComplete="off">
              <label htmlFor="join-code">{t('home.roomCode')}</label>
              <input
                id="join-code"
                className="input"
                value={roomCode}
                maxLength={8}
                placeholder={t('home.roomCodePlaceholder')}
                onChange={(e) => setRoomCode(e.target.value.toUpperCase())}
                style={{ textTransform: 'uppercase', letterSpacing: '3px', fontWeight: 700 }}
                autoFocus
              />
              <label htmlFor="join-name">{t('home.yourName')}</label>
              <input
                id="join-name"
                className={`input ${error ? 'invalid' : ''}`}
                value={displayName}
                maxLength={40}
                placeholder={t('home.namePlaceholder')}
                onChange={(e) => setDisplayName(e.target.value)}
              />
              {error ? (
                <p className="error" role="alert">
                  {error}
                </p>
              ) : null}
              <button type="submit" className="primary" disabled={submitting}>
                {t('home.joinSubmit')}
              </button>
            </form>
            <div className="push">
              <button type="button" onClick={() => setMode('menu')}>
                {t('common.backHome')}
              </button>
            </div>
          </>
        ) : null}
      </main>
    </>
  );
}
