import { ArrowRightOutlined, BellOutlined, DatabaseOutlined, InboxOutlined } from '@ant-design/icons';
import { Button, Skeleton } from 'antd';
import { useNavigate } from 'react-router-dom';

import { useAuth } from '../auth/useAuth';
import { construirParams, filtrosIniciales, type FiltrosLicitaciones, type LicitacionResumen } from '../licitaciones/api';
import { diasParaCierre, etiquetaCierre, formatMoney, tonoCierre } from '../licitaciones/formato';
import { KpiStrip, type VistaKpi } from '../licitaciones/KpiStrip';
import { useLicitaciones } from '../licitaciones/queries';
import { BrandLogos } from '../../shared/ui/BrandLogos';
import { EmptyState } from '../../shared/ui/EmptyState';

const SIN_VISTA = { soloAbiertas: false, soloEnCurso: false, soloSeguidas: false, soloParticipadas: false };

function saludo(): string {
  const hora = new Date().getHours();
  if (hora < 12) return 'Buenos días';
  if (hora < 19) return 'Buenas tardes';
  return 'Buenas noches';
}

function ListaProcesos({
  titulo,
  filtros,
  vacio,
  verTodo,
}: {
  titulo: string;
  filtros: Partial<FiltrosLicitaciones>;
  vacio: string;
  verTodo: string;
}) {
  const navigate = useNavigate();
  const { data, isLoading } = useLicitaciones({ ...filtrosIniciales, ...filtros, page: 1 });
  const items: LicitacionResumen[] = data?.items ?? [];

  return (
    <section className="home-card">
      <header className="home-card__head">
        <h3>{titulo}</h3>
        <Button type="link" size="small" onClick={() => navigate(verTodo)}>
          Ver todo <ArrowRightOutlined />
        </Button>
      </header>
      {isLoading ? (
        <Skeleton active title={false} paragraph={{ rows: 4 }} />
      ) : items.length === 0 ? (
        <EmptyState icon={<InboxOutlined />} title={vacio} />
      ) : (
        <ul className="home-list">
          {items.map((item) => {
            const dias = diasParaCierre(item.fechaCierre);
            const etiqueta = etiquetaCierre(dias);
            return (
              <li key={item.id}>
                <button
                  type="button"
                  className="home-list__row"
                  onClick={() =>
                    navigate(
                      `/licitaciones?${construirParams({ ...filtrosIniciales, ...SIN_VISTA, search: item.codigoExterno })}`,
                    )
                  }
                >
                  <span className="home-list__main">
                    <span className="cell-title">{item.nombre}</span>
                    <span className="cell-subtitle">{item.organismo ?? 'Sin entidad'}</span>
                  </span>
                  <span className="home-list__side">
                    <span className="nowrap">{formatMoney(item.montoEstimado, item.monedaIso ?? 'COP')}</span>
                    {item.abierta && etiqueta && (
                      <span className={`cierre cierre--${tonoCierre(dias)}`}>{etiqueta}</span>
                    )}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

export function InicioPage() {
  const { usuario } = useAuth();
  const navigate = useNavigate();

  const irAVista = (vista: VistaKpi) =>
    navigate(
      `/licitaciones?${construirParams({
        ...filtrosIniciales,
        ...SIN_VISTA,
        soloAbiertas: vista === 'abiertas',
        soloEnCurso: vista === 'en_curso',
        soloSeguidas: vista === 'seguidas',
        soloParticipadas: vista === 'participadas',
      })}`,
    );

  const nombre = usuario?.nombre.split(' ')[0] ?? '';

  return (
    <div className="page page--wide">
      <div className="home-hero">
        <div className="home-hero__overlay" />
        <div className="home-hero__content">
          <BrandLogos withSecop height={26} />
          <h1>
            {saludo()}
            {nombre ? `, ${nombre}` : ''}
          </h1>
          <p>Estos son los procesos de SECOP II que requieren tu atención.</p>
        </div>
      </div>

      <KpiStrip onSelect={irAVista} />

      <div className="home-grid">
        <ListaProcesos
          titulo="Cierran pronto"
          filtros={{ soloAbiertas: true, conFechaCierre: true, sortBy: 'fecha_cierre', sortDir: 'asc', pageSize: 6 }}
          vacio="No hay procesos por cerrar"
          verTodo="/licitaciones"
        />
        <ListaProcesos
          titulo="Mis seguidas"
          filtros={{ ...SIN_VISTA, soloSeguidas: true, pageSize: 6 }}
          vacio="Aún no sigues ningún proceso"
          verTodo={`/licitaciones?${construirParams({ ...filtrosIniciales, ...SIN_VISTA, soloSeguidas: true })}`}
        />
      </div>

      <div className="home-links">
        <Button icon={<BellOutlined />} onClick={() => navigate('/notificaciones')}>
          Notificaciones
        </Button>
        <Button icon={<DatabaseOutlined />} onClick={() => navigate('/catalogos')}>
          Catálogos
        </Button>
      </div>
    </div>
  );
}
