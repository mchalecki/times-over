import { useState } from 'react';
import { api } from '../api/client';
import { useI18n } from '../i18n/I18nContext';
import type { RoomSnapshot } from '../types/api';

interface HostTransferPanelProps {
  snapshot: RoomSnapshot;
  token: string;
  onSnapshot: (next: RoomSnapshot) => void;
}

export function HostTransferPanel({ snapshot, token, onSnapshot }: HostTransferPanelProps) {
  const { t } = useI18n();
  const [busyId, setBusyId] = useState<string | null>(null);

  const others = snapshot.players.filter((p) => p.id !== snapshot.me.id);
  if (!snapshot.me.isHost || others.length === 0) {
    return null;
  }

  const handleTransfer = async (playerId: string) => {
    setBusyId(playerId);
    try {
      const next = await api.transferHost(snapshot.code, token, playerId);
      onSnapshot(next);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <details className="card settings-disclosure" style={{ marginTop: 14 }}>
      <summary>{t('common.transferHostTitle')}</summary>
      <p className="muted" style={{ marginTop: 8 }}>
        {t('common.transferHostHint')}
      </p>
      <div className="chip-list">
        {others.map((p) => (
          <button
            key={p.id}
            type="button"
            className="chip-btn"
            disabled={busyId !== null}
            onClick={() => void handleTransfer(p.id)}
          >
            👑 {p.displayName}
          </button>
        ))}
      </div>
    </details>
  );
}
