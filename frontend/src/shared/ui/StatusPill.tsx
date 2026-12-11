import type { ReactNode } from 'react';

export type Tono = 'green' | 'blue' | 'orange' | 'red' | 'purple' | 'gold' | 'neutral';

const ALIAS: Record<string, Tono> = {
  default: 'neutral',
  cyan: 'blue',
  geekblue: 'blue',
};

/** Pill neutro con punto de color, al estilo de los estados de deploy de Vercel. */
export function StatusPill({ tono = 'neutral', children }: { tono?: string; children: ReactNode }) {
  const t = (ALIAS[tono] ?? tono) as Tono;
  return (
    <span className={`pill pill--${t}`}>
      <span className="pill__dot" aria-hidden />
      {children}
    </span>
  );
}
