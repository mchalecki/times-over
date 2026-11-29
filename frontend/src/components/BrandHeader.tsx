import { Link } from 'react-router-dom';
import { useI18n } from '../i18n/I18nContext';

interface BrandHeaderProps {
  roomCode?: string;
}

export function BrandHeader({ roomCode }: BrandHeaderProps) {
  const { t } = useI18n();
  return (
    <header className="brand">
      <Link to="/" className="brand-link">
        <img src="/assets/hourglass.svg" alt="" />
        <span>{t('brand.name')}</span>
      </Link>
      {roomCode ? <span className="brand-meta">#{roomCode}</span> : null}
    </header>
  );
}
