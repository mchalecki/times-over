import { useEffect, useState } from 'react';
import QRCode from 'qrcode';
import { useI18n } from '../i18n/I18nContext';

interface RoomShareCardProps {
  code: string;
}

export function RoomShareCard({ code }: RoomShareCardProps) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  const [showQr, setShowQr] = useState(false);
  const [qrSvg, setQrSvg] = useState<string>('');

  const shareUrl = `${window.location.origin}/room/${code}`;

  useEffect(() => {
    if (!showQr) return;
    let active = true;
    QRCode.toString(shareUrl, { type: 'svg', margin: 1, color: { dark: '#23283e', light: '#ffffff' } })
      .then((svg) => {
        if (active) setQrSvg(svg);
      })
      .catch(() => {
        if (active) setQrSvg('');
      });
    return () => {
      active = false;
    };
  }, [showQr, shareUrl]);

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      window.prompt(t('lobby.roomCode'), shareUrl);
    }
  };

  return (
    <section className="card">
      <div className="room-code-box">
        <div>
          <div className="eyebrow">{t('lobby.roomCode')}</div>
          <div className="room-code-value">{code}</div>
        </div>
        <div className="pair" style={{ flex: '0 0 auto' }}>
          <button type="button" className="btn-small" onClick={copyLink}>
            {copied ? t('common.copied') : t('common.copy')}
          </button>
          <button type="button" className="btn-small alt" onClick={() => setShowQr((v) => !v)}>
            {showQr ? t('common.hideQr') : t('common.showQr')}
          </button>
        </div>
      </div>
      <p className="muted" style={{ marginBottom: 0 }}>
        {t('lobby.shareHint')}
      </p>
      {showQr && qrSvg ? (
        <div className="qr-wrap">
          <div dangerouslySetInnerHTML={{ __html: qrSvg }} aria-label={`QR ${code}`} />
          <span className="muted">{shareUrl}</span>
        </div>
      ) : null}
    </section>
  );
}
