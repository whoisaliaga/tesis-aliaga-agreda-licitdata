import { useEffect, useRef } from 'react';
import {
  Alert,
  Button,
  Card,
  Collapse,
  Descriptions,
  Popconfirm,
  Skeleton,
  Space,
  Steps,
  Tag,
  Typography,
} from 'antd';
import { ExportOutlined, ReloadOutlined, SettingOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

import { useAuth } from '../auth/useAuth';
import { useAhora } from '../../shared/hooks/useAhora';
import { esAdministrador, esAnalista } from '../admin/roles';
import { formatDate, formatMoney } from '../licitaciones/formato';
import { DocumentosPanel, OferentesPanel } from '../licitaciones/DocumentosOferentes';
import { useLicitacion } from '../licitaciones/queries';
import { contextoDe, resultadoDe, type Analisis } from './api';
import { debeIniciar, esAnalisisAusente } from './inicio';
import { debeSondearProgreso } from './sondeo';
import { ContextoPanel } from './ContextoPanel';
import { CargaDocumentos } from './CargaDocumentos';
import { RevisionPanel } from './RevisionPanel';
import { ResultadoPanel } from './ResultadoPanel';
import {
  useAnalisis,
  useIniciarAnalisis,
  useProgreso,
  useRegenerarAnalisis,
} from './queries';
import { etiquetaEstado, pasoActual } from './resumen';

const { Text, Title } = Typography;

const TONO_ESTADO: Record<string, string> = {
  pendiente: 'neutral',
  recopilando: 'blue',
  analizando: 'blue',
  listo: 'green',
  error: 'red',
  sin_ia: 'orange',
};

const EN_CURSO = new Set(['pendiente', 'recopilando', 'analizando']);

export function PresenteWorkspace({ codigo }: { codigo: string }) {
  const navigate = useNavigate();
  const { usuario } = useAuth();
  const { data: licitacion, isLoading: cargandoLicitacion } = useLicitacion(codigo);
  const consulta = useAnalisis(codigo);
  const iniciar = useIniciarAnalisis(codigo);
  const regenerar = useRegenerarAnalisis(codigo);
  const arrancado = useRef<string | null>(null);
  const puedeAnalizar = esAnalista(usuario?.rol);

  useEffect(() => {
    if (arrancado.current === codigo) return;
    // El usuario base solo lee: no se le pide un análisis que la API no
    // aceptaría.
    if (!puedeAnalizar) return;
    // Primero se consulta: pedir el análisis a ciegas en cada visita recarga
    // el cuerpo completo sin necesidad (el backend reutiliza el existente).
    if (consulta.isLoading) return;
    // Un fallo transitorio (red, 5xx) no significa que no exista análisis:
    // no se pide nada y no se marca el código como arrancado, para que un
    // reintento de la consulta pueda pedirlo si el 404 llega después.
    if (!debeIniciar(consulta.data, consulta.error, consulta.isLoading)) {
      if (consulta.isError) return;
      arrancado.current = codigo;
      return;
    }
    arrancado.current = codigo;
    iniciar.mutate();
    // `iniciar` cambia de identidad en cada render; el guard por código evita repetir el POST.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [codigo, consulta.isLoading, consulta.isError, consulta.error, consulta.data, puedeAnalizar]);

  const analisis: Analisis | undefined = consulta.data ?? iniciar.data?.analisis;
  const contexto = contextoDe(analisis);
  const resultado = resultadoDe(analisis);
  const ahora = useAhora();
  const enCurso = Boolean(analisis && EN_CURSO.has(analisis.estado));
  // Sin latidos por más de 3 min: el proceso en segundo plano murió (p. ej. reinicio de la API).
  const estancado =
    enCurso && analisis?.updatedAt != null && ahora - Date.parse(analisis.updatedAt) > 3 * 60_000;
  // El progreso de extracción se sondea solo mientras se recopila: después el
  // dato ya viene en los totales del contexto.
  const progreso = useProgreso(codigo, debeSondearProgreso(analisis?.estado));
  const totalDocumentos = progreso.data?.total ?? contexto?.totales.documentos ?? 0;
  const conTexto = progreso.data?.conTexto ?? contexto?.totales.conTexto ?? 0;
  const regenerarBloqueado = enCurso && !estancado;

  if (!analisis && (consulta.isLoading || iniciar.isPending)) {
    return (
      <Card className="panel">
        <Skeleton active paragraph={{ rows: 8 }} />
      </Card>
    );
  }

  const revisionHumana =
    analisis && puedeAnalizar ? <RevisionPanel codigo={codigo} /> : null;

  const extrasFuentes = [
    {
      key: 'oferentes',
      label: 'Oferentes (traer desde SECOP)',
      children: <OferentesPanel codigo={codigo} puedeSincronizar={puedeAnalizar} />,
    },
    {
      key: 'documentos',
      label: 'Documentos del proceso',
      children: <DocumentosPanel codigo={codigo} puedeSincronizar={puedeAnalizar} />,
    },
  ];
  const fuentes = contexto ? (
    <ContextoPanel contexto={contexto} extras={extrasFuentes} />
  ) : (
    <Collapse className="analisis-fuentes" items={extrasFuentes} />
  );

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card className="panel">
        <Space direction="vertical" size={12} style={{ width: '100%' }}>
          <Space size={8} wrap>
            <Title level={4} style={{ margin: 0 }}>
              {licitacion?.nombre ?? analisis?.nombre ?? 'Cargando licitación…'}
            </Title>
            {analisis && (
              <Tag
                color={TONO_ESTADO[analisis.estado] ?? undefined}
                role="status"
                aria-live="polite"
              >
                {etiquetaEstado(analisis.estado)}
              </Tag>
            )}
            {analisis?.desactualizado && <Tag color="orange">Desactualizado</Tag>}
          </Space>

          <Space size={6} wrap>
            <Tag>{codigo}</Tag>
            {licitacion?.estadoNombre && <Tag>{licitacion.estadoNombre}</Tag>}
            {licitacion?.organismo && <Tag>{licitacion.organismo}</Tag>}
            {licitacion?.urlProceso && (
              <a href={licitacion.urlProceso} target="_blank" rel="noreferrer">
                Ver en SECOP
              </a>
            )}
          </Space>

          {licitacion && !cargandoLicitacion && (
            <Descriptions
              column={2}
              size="small"
              items={[
                {
                  key: 'monto',
                  label: 'Presupuesto',
                  children: formatMoney(licitacion.montoEstimado, licitacion.monedaIso ?? 'COP'),
                },
                {
                  key: 'cierre',
                  label: 'Cierre',
                  children: formatDate(licitacion.fechaCierre),
                },
                {
                  key: 'participamos',
                  label: 'Participamos',
                  children: licitacion.participamos ? 'Sí' : 'No',
                },
                {
                  key: 'solicitado',
                  label: 'Solicitado por',
                  children: analisis?.solicitadoPor ?? '—',
                },
              ]}
            />
          )}

          {analisis && (
            <Space size={8} wrap>
              {puedeAnalizar && (
                <Popconfirm
                  title="Regenerar análisis"
                  description="Se recopilan de nuevo documentos y oferentes."
                  okText="Regenerar"
                  cancelText="Cancelar"
                  onConfirm={() => regenerar.mutate()}
                  disabled={regenerarBloqueado}
                >
                  <Button icon={<ReloadOutlined />} loading={regenerar.isPending} disabled={regenerarBloqueado}>
                    Regenerar
                  </Button>
                </Popconfirm>
              )}
              <Button
                onClick={() =>
                  navigate(`/licitaciones?search=${encodeURIComponent(codigo)}`)
                }
              >
                Ver licitación
              </Button>
            </Space>
          )}
        </Space>
      </Card>

      {contexto && contexto.totales.documentos === 0 && (
        <Alert
          type="warning"
          showIcon
          message="SECOP no devolvió documentos para este proceso"
          description={
            <Space direction="vertical" size={8}>
              <span>
                El archivo oficial de SECOP aún no publica documentos de este proceso
                (es un volcado periódico y los procesos recientes tardan). Puedes
                descargarlos desde SECOP y subirlos aquí: el análisis los usará de
                inmediato.
              </span>
              {licitacion?.urlProceso && (
                <Button
                  size="small"
                  icon={<ExportOutlined />}
                  href={licitacion.urlProceso}
                  target="_blank"
                  rel="noreferrer"
                >
                  Abrir en SECOP
                </Button>
              )}
              <CargaDocumentos codigo={codigo} />
            </Space>
          }
        />
      )}

      {contexto && contexto.totales.oferentes === 0 && (
        <Alert
          type="info"
          showIcon
          message="Sin oferentes registrados"
          description="El conjunto oficial de proponentes no reporta oferentes para este proceso. En procesos abiertos, las ofertas pueden no publicarse hasta el cierre."
        />
      )}

      {consulta.isError &&
        !analisis &&
        !esAnalisisAusente(consulta.error) &&
        consulta.fetchStatus === 'idle' && (
          <Alert
            type="error"
            showIcon
            message="No se pudo cargar el análisis"
            description="La consulta falló por un problema de conexión o del servidor. Se reintenta automáticamente; si persiste, revisa que la API esté disponible."
          />
        )}

      {analisis?.desactualizado && (
        <Alert
          type="warning"
          showIcon
          message="Los insumos cambiaron desde este análisis"
          description="Hay documentos, oferentes o datos del proceso distintos a los que se analizaron. Regenera para actualizar el resultado."
        />
      )}

      {enCurso && (
        <Card className="panel">
          <Space direction="vertical" size={16} style={{ width: '100%' }}>
            <div role="status" aria-live="polite">
              <Steps
                size="small"
                current={Math.min(pasoActual(analisis?.estado ?? 'pendiente'), 2)}
                items={[
                  { title: 'Recopilando insumos' },
                  {
                    title: 'Extrayendo texto',
                    description: totalDocumentos
                      ? `${conTexto}/${totalDocumentos} documentos`
                      : undefined,
                  },
                  { title: 'Analizando' },
                ]}
              />
            </div>
            <Text type="secondary">
              {estancado
                ? 'El análisis lleva más de 3 minutos sin avanzar (el worker se interrumpió). Pulsa Regenerar para reintentarlo.'
                : 'El proceso se ejecuta una sola vez y queda disponible para todo el equipo.'}
            </Text>
          </Space>
        </Card>
      )}

      {analisis?.estado === 'sin_ia' && (
        <Alert
          type="info"
          showIcon
          message="Insumos recopilados; falta conectar la IA"
          description={
            <Space direction="vertical" size={8} style={{ width: '100%' }}>
              <span>
                {analisis.error ??
                  'La IA no está configurada. Los documentos y oferentes ya quedaron guardados y se reutilizarán cuando se conecte la API.'}
              </span>
              {esAdministrador(usuario?.rol) && (
                <Button
                  size="small"
                  icon={<SettingOutlined />}
                  onClick={() => navigate('/admin/config-ia')}
                >
                  Configurar IA
                </Button>
              )}
            </Space>
          }
        />
      )}

      {analisis?.estado === 'error' && (
        <Alert
          type="error"
          showIcon
          message="El análisis falló"
          description={analisis.error ?? 'Error desconocido'}
          action={
            <Button size="small" onClick={() => regenerar.mutate()}>
              Reintentar
            </Button>
          }
        />
      )}

      {analisis?.estado === 'listo' ? (
        <ResultadoPanel
          analisis={analisis}
          resultado={resultado}
          urlProceso={licitacion?.urlProceso}
          revision={revisionHumana}
          fuentes={fuentes}
        />
      ) : (
        fuentes
      )}
    </Space>
  );
}
