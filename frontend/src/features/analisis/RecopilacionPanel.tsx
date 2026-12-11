import { Card, Table, Tag, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';

import { formatDate, formatNumber } from '../licitaciones/formato';
import type { ConsultaFuente } from './api';

const { Text } = Typography;

function formatDateTime(valor: string | null | undefined): string {
  if (!valor) return '—';
  return new Date(valor).toLocaleString('es-CO', {
    timeZone: 'America/Bogota',
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

const columnas: ColumnsType<ConsultaFuente> = [
  {
    title: 'Fuente',
    dataIndex: 'fuente',
    key: 'fuente',
    width: 190,
    render: (fuente: string, registro) => (
      <div>
        <div>{fuente}</div>
        {registro.detalle && (
          <Text type="secondary" style={{ fontSize: 12 }}>
            {registro.detalle}
          </Text>
        )}
      </div>
    ),
  },
  {
    title: 'Conjunto',
    dataIndex: 'dataset',
    key: 'dataset',
    width: 130,
    render: (dataset: string) =>
      dataset ? <Tag>{dataset}</Tag> : <Text type="secondary">—</Text>,
  },
  {
    title: 'Consulta',
    dataIndex: 'consulta',
    key: 'consulta',
    width: 230,
    render: (consulta: string) => (
      <Text code style={{ fontSize: 12 }}>
        {consulta || '—'}
      </Text>
    ),
  },
  {
    title: 'Filas',
    dataIndex: 'filas',
    key: 'filas',
    width: 90,
    align: 'right',
    render: (filas: number) => formatNumber(filas),
  },
  {
    title: 'Estado',
    dataIndex: 'estado',
    key: 'estado',
    width: 100,
    render: (estado: string) =>
      estado === 'error' ? (
        <Tag color="red">Error</Tag>
      ) : (
        <Tag color="green">OK</Tag>
      ),
  },
  {
    title: 'Conjunto actualizado',
    dataIndex: 'datasetActualizadoEn',
    key: 'datasetActualizadoEn',
    width: 170,
    render: (valor: string | null) => (
      <Text type="secondary" style={{ fontSize: 12 }}>
        {formatDate(valor)}
      </Text>
    ),
  },
];

export function RecopilacionPanel({
  recopilacion,
  generadoEn,
}: {
  recopilacion: ConsultaFuente[] | undefined;
  generadoEn: string;
}) {
  const filas = recopilacion ?? [];

  return (
    <Card
      title="Evidencia de recopilación"
      size="small"
      extra={
        <Text type="secondary" style={{ fontSize: 12 }}>
          Recopilado el {formatDateTime(generadoEn)}
        </Text>
      }
    >
      {filas.length === 0 ? (
        <Text type="secondary">
          Este análisis no registra la evidencia de recopilación. Regenera el análisis para
          verla.
        </Text>
      ) : (
        <>
          <Table
            size="small"
            rowKey={(registro, indice) =>
              `${registro.dataset}-${registro.consulta}-${indice}`
            }
            columns={columnas}
            dataSource={filas}
            pagination={false}
            scroll={{ x: 760 }}
          />
          <Text type="secondary" style={{ display: 'block', marginTop: 12, fontSize: 12 }}>
            Los conteos provienen de las consultas realizadas a los conjuntos oficiales de
            datos.gov.co. Cero filas significa que la fuente no reportó registros en ese
            momento, no un fallo del análisis.
          </Text>
        </>
      )}
    </Card>
  );
}
