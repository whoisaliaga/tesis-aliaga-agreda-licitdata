import type { ReactNode } from 'react';
import { Tooltip } from 'antd';

interface StatCardProps {
  label: string;
  value: ReactNode;
  hint?: string;
  info?: string;
  active?: boolean;
  loading?: boolean;
  onClick?: () => void;
}

export function StatCard({ label, value, hint, info, active, loading, onClick }: StatCardProps) {
  const Tag = onClick ? 'button' : 'div';
  const tarjeta = (
    <Tag
      type={onClick ? 'button' : undefined}
      data-testid={`kpi-${label.toLowerCase().replace(/\s+/g, '-')}`}
      aria-pressed={onClick ? Boolean(active) : undefined}
      className={`kpi${active ? ' is-active' : ''}${onClick ? ' is-clickable' : ''}`}
      onClick={onClick}
    >
      <span className="kpi__label">{label}</span>
      <span className="kpi__value">{loading ? '—' : value}</span>
      {hint && <span className="kpi__hint">{hint}</span>}
    </Tag>
  );
  return info ? <Tooltip title={info}>{tarjeta}</Tooltip> : tarjeta;
}
