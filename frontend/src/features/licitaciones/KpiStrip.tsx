import { formatNumber } from './formato';
import { CountUp } from '../../shared/ui/CountUp';
import { StatCard } from '../../shared/ui/StatCard';
import { useConteo } from './queries';

export type VistaKpi = 'abiertas' | 'en_curso' | 'seguidas' | 'participadas';

interface KpiStripProps {
  activa?: VistaKpi | null;
  onSelect: (vista: VistaKpi) => void;
}

export function KpiStrip({ activa, onSelect }: KpiStripProps) {
  const abiertas = useConteo({ soloAbiertas: true });
  const enCurso = useConteo({ soloAbiertas: false, soloEnCurso: true });
  const seguidas = useConteo({ soloSeguidas: true });
  const participadas = useConteo({ soloParticipadas: true });

  const tarjetas: { key: VistaKpi; label: string; hint: string; info: string; q: typeof abiertas }[] = [
    { key: 'abiertas', label: 'Abiertas', hint: 'Cierre futuro', info: 'Procesos no cancelados cuya fecha de cierre es hoy o posterior: aún puedes presentar oferta.', q: abiertas },
    { key: 'en_curso', label: 'En curso', hint: 'Activas últimos 30 días', info: 'Procesos no cancelados con alguna publicación en los últimos 30 días. Pueden estar ya cerrados pero con actividad reciente.', q: enCurso },
    { key: 'seguidas', label: 'Seguidas', hint: 'Con alerta de cierre', info: 'Los procesos que sigues con la estrella. Recibes alertas de cierre a 5, 3 y 1 día.', q: seguidas },
    { key: 'participadas', label: 'Con oferta propia', hint: 'Ofertas presentadas por la empresa', info: 'Procesos donde la empresa ya presentó oferta (no significa que hayan sido analizados).', q: participadas },
  ];

  return (
    <div className="kpi-strip">
      {tarjetas.map((t) => (
        <StatCard
          key={t.key}
          label={t.label}
          hint={t.hint}
          info={t.info}
          value={<CountUp valor={t.q.data} formato={formatNumber} />}
          loading={t.q.isLoading}
          active={activa === t.key}
          onClick={() => onSelect(t.key)}
        />
      ))}
    </div>
  );
}
