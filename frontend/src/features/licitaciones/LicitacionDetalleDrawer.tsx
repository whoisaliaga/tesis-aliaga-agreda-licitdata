import {
  BarChartOutlined,
  ExportOutlined,
  StarFilled,
  StarOutlined,
  DownOutlined,
  UpOutlined,
} from '@ant-design/icons';
import {
  App,
  Button,
  Descriptions,
  Drawer,
  Empty,
  Skeleton,
  Space,
  Tag,
  Tooltip,
  Typography,
} from 'antd';
import { StatusPill } from '../../shared/ui/StatusPill';

import { useNavigate } from 'react-router-dom';

import { useCatalogos } from '../catalogos/queries';
import { useAhora } from '../../shared/hooks/useAhora';
import { ApiError } from '../../shared/api/client';
import {
  diasParaCierre,
  estadoColor,
  etiquetaCierre,
  tonoCierre,
  formatDate,
  formatMoney,
  formatNumber,
} from './formato';
import {
  useLicitacion,
  useSeguimiento,
} from './queries';

const { Paragraph, Title } = Typography;

function Timeline({
  publicacion,
  cierre,
  abierta,
}: {
  publicacion?: string | null;
  cierre?: string | null;
  abierta: boolean;
}) {
  const ahora = useAhora();
  if (!publicacion || !cierre) return null;
  const inicio = Date.parse(publicacion);
  const fin = Date.parse(cierre);
  if (!(fin > inicio)) return null;
  const progreso = Math.min(1, Math.max(0, (ahora - inicio) / (fin - inicio)));
  return (
    <div className="timeline" data-testid="timeline" aria-label="Línea de tiempo del proceso">
      <div className="timeline__bar">
        <div
          className={`timeline__fill${abierta ? '' : ' is-closed'}`}
          style={{ width: `${Math.round(progreso * 100)}%` }}
        />
      </div>
      <div className="timeline__labels">
        <span>
          <span className="cell-subtitle">Publicación</span>
          <br />
          {formatDate(publicacion)}
        </span>
        <span className="timeline__pct">{Math.round(progreso * 100)}% del plazo</span>
        <span style={{ textAlign: 'right' }}>
          <span className="cell-subtitle">Cierre</span>
          <br />
          {formatDate(cierre)}
        </span>
      </div>
    </div>
  );
}

interface Props {
  codigo: string | null;
  onClose: () => void;
  onPrev?: () => void;
  onNext?: () => void;
}

export function LicitacionDetalleDrawer({ codigo, onClose, onPrev, onNext }: Props) {
  const { data, isLoading, isError, error } = useLicitacion(codigo);
  const { data: catalogos } = useCatalogos();
  const navigate = useNavigate();
  const seguimiento = useSeguimiento();
  const { message } = App.useApp();

  const nombreTipo = (codigoTipo: string) =>
    catalogos?.tiposLicitacion.find((tipo) => tipo.codigo === codigoTipo)?.nombre ??
    codigoTipo;

  const toggleSeguimiento = async () => {
    if (!codigo || !data) return;
    try {
      await seguimiento.mutateAsync({ codigo, seguir: !data.seguida });
      message.success(
        data.seguida
          ? 'Dejaste de seguir este proceso'
          : 'Ahora sigues este proceso: recibirás alertas de cierre',
      );
    } catch (caught) {
      message.error(
        caught instanceof ApiError ? caught.message : 'No fue posible actualizar',
      );
    }
  };

  const dias = data ? diasParaCierre(data.fechaCierre) : null;
  const etiqueta = etiquetaCierre(dias);

  const adjudicacion = data
    ? [
        data.nombreProveedorAdjudicado,
        data.nombreAdjudicador,
        data.justificacionModalidad,
      ].some(Boolean)
    : false;
  const sinAdjudicar = data?.abierta ? 'Pendiente de adjudicación' : 'No informado por SECOP';
  const itemsOpcionales = data
    ? [
        ...(data.numeroLotes
          ? [
              {
                key: 'lotes',
                label: 'Lotes',
                children: data.numeroLotes === 1 ? 'Único' : formatNumber(data.numeroLotes),
              },
            ]
          : []),
        ...(data.duracion
          ? [
              {
                key: 'duracion',
                label: 'Duración',
                children: `${formatNumber(data.duracion)} ${data.unidadDuracion ?? ''}`.trim(),
              },
            ]
          : []),
        ...(adjudicacion
          ? [
              {
                key: 'adjudicado',
                label: 'Adjudicado a',
                children: data.nombreProveedorAdjudicado ?? '—',
                span: 2,
              },
              {
                key: 'adjudicador',
                label: 'Adjudicador',
                children: data.nombreAdjudicador ?? '—',
              },
              {
                key: 'justificacion',
                label: 'Justificación modalidad',
                children: data.justificacionModalidad ?? '—',
              },
            ]
          : [
              {
                key: 'adjudicacion',
                label: 'Adjudicación',
                children: sinAdjudicar,
                span: 2,
              },
            ]),
      ]
    : [];

  return (
    <Drawer
      open={Boolean(codigo)}
      onClose={onClose}
      width={780}
      title={
        <Space size={4}>
          <Button type="text" size="small" aria-label="Anterior" disabled={!onPrev} onClick={onPrev} icon={<UpOutlined />} />
          <Button type="text" size="small" aria-label="Siguiente" disabled={!onNext} onClick={onNext} icon={<DownOutlined />} />
          <span className="detail-title">{data ? data.codigoExterno : 'Detalle'}</span>
        </Space>
      }
      extra={
        data && (
          <Space>
            <Tooltip
              title={
                data.seguida
                  ? 'Dejar de seguir: dejarás de recibir alertas de cierre de este proceso.'
                  : 'Seguir este proceso para recibir alertas de cierre (5/3/1 días).'
              }
            >
              <Button
                icon={
                  data.seguida ? (
                    <StarFilled style={{ color: '#E30613' }} />
                  ) : (
                    <StarOutlined />
                  )
                }
                onClick={toggleSeguimiento}
                loading={seguimiento.isPending}
              >
                {data.seguida ? 'Siguiendo' : 'Seguir'}
              </Button>
            </Tooltip>
            <Button
              type="primary"
              icon={<BarChartOutlined />}
              onClick={() =>
                navigate(`/analisis?licitacion=${encodeURIComponent(data.codigoExterno)}`)
              }
            >
              Análisis
            </Button>
            {data.urlProceso && (
              <Button
                icon={<ExportOutlined />}
                href={data.urlProceso}
                target="_blank"
                rel="noreferrer"
              >
                Ver en SECOP
              </Button>
            )}
          </Space>
        )
      }
    >
      {isLoading && <Skeleton active paragraph={{ rows: 10 }} />}

      {isError && (
        <Empty
          description={
            error instanceof ApiError ? error.message : 'No fue posible cargar el detalle'
          }
        />
      )}

      {data && (
        <>
          <Title level={3} className="detail-name">
            {data.nombre}
          </Title>
          <Space size={8} wrap className="detail-tags">
            <StatusPill tono={estadoColor(data.estadoCodigo)}>{data.estadoNombre}</StatusPill>
            <Tag>{nombreTipo(data.tipoCodigo)}</Tag>
            {data.estadoProcedimiento && <StatusPill tono="blue">{data.estadoProcedimiento}</StatusPill>}
            {data.abierta && etiqueta && (
              <StatusPill tono={tonoCierre(dias)}>{etiqueta}</StatusPill>
            )}
            {data.participamos && <StatusPill tono="gold">Participamos</StatusPill>}
            {data.fase && data.fase !== data.estadoNombre && (
              <StatusPill tono="blue">{data.fase}</StatusPill>
            )}
          </Space>

          {data.descripcion && data.descripcion.trim().toLowerCase() !== data.nombre.trim().toLowerCase() && (
            <Paragraph className="detail-description">{data.descripcion}</Paragraph>
          )}

          <>
                    <Timeline publicacion={data.fechaPublicacion} cierre={data.fechaCierre} abierta={data.abierta} />
          <Descriptions
            column={2}
            size="small"
            bordered
            className="detail-descriptions"
            items={[
              {
                key: 'organismo',
                label: 'Entidad',
                children: data.organismo ?? '—',
                span: 2,
              },
              { key: 'nit', label: 'NIT', children: data.nitEntidad ?? '—' },
              {
                key: 'monto',
                label: 'Presupuesto',
                children: formatMoney(data.montoEstimado, data.monedaIso ?? 'COP'),
              },
              {
                key: 'departamento',
                label: 'Departamento',
                children: data.departamentoNombre ?? '—',
              },
              { key: 'ciudad', label: 'Ciudad', children: data.ciudad ?? '—' },
              {
                key: 'publicacion',
                label: 'Publicación',
                children: formatDate(data.fechaPublicacion),
              },
              {
                key: 'cierre',
                label: 'Cierre',
                children: formatDate(data.fechaCierre),
              },
              {
                key: 'respuestas',
                label: 'Respuestas',
                children: formatNumber(data.respuestasCount),
              },
              {
                key: 'proveedores',
                label: 'Proveedores únicos',
                children: formatNumber(data.proveedoresUnicosCount),
              },
              ...itemsOpcionales,
            ]}
          />

                  </>
        </>
      )}
    </Drawer>
  );
}
