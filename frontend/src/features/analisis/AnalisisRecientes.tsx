import { Card, Empty, List, Skeleton, Space, Tag, Typography } from 'antd';
import { BarChartOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

import { formatDate } from '../licitaciones/formato';
import type { Analisis } from './api';
import { useAnalisisRecientes } from './queries';
import { etiquetaDecision, etiquetaEstado } from './resumen';

const { Text } = Typography;

const TONO_ESTADO: Record<string, string> = {
  pendiente: 'neutral',
  recopilando: 'blue',
  analizando: 'blue',
  listo: 'green',
  error: 'red',
  sin_ia: 'orange',
};

export function AnalisisRecientes() {
  const navigate = useNavigate();
  const { data, isLoading } = useAnalisisRecientes();

  const abrir = (analisis: Analisis) =>
    navigate(`/analisis?licitacion=${encodeURIComponent(analisis.codigo)}`);

  if (isLoading) {
    return (
      <Card className="panel">
        <Skeleton active paragraph={{ rows: 5 }} />
      </Card>
    );
  }

  const items = data?.items ?? [];

  if (items.length === 0) {
    return (
      <Card className="panel">
        <Empty
          image={<BarChartOutlined className="empty-icon" />}
          description="Aún no hay análisis. Abre una licitación y pulsa “Análisis”."
        >
          <Text type="secondary">
            El análisis se inicia automáticamente y queda compartido para todo el equipo.
          </Text>
        </Empty>
      </Card>
    );
  }

  return (
    <Card className="panel" title="Análisis recientes">
      <List
        dataSource={items}
        renderItem={(analisis) => {
          const decision = etiquetaDecision(analisis.recomendacion);
          return (
            <List.Item
              style={{ cursor: 'pointer' }}
              onClick={() => abrir(analisis)}
              actions={[
                <Text key="fecha" type="secondary">
                  {formatDate(analisis.updatedAt)}
                </Text>,
              ]}
            >
              <Space direction="vertical" size={4} style={{ width: '100%' }}>
                <Space size={6} wrap>
                  <Text strong>{analisis.nombre}</Text>
                  <Tag>{analisis.codigo}</Tag>
                </Space>
                <Space size={6} wrap>
                  <Tag color={TONO_ESTADO[analisis.estado] ?? undefined}>
                    {etiquetaEstado(analisis.estado)}
                  </Tag>
                  {analisis.estado === 'listo' && (
                    <Tag color={decision.tono === 'neutral' ? undefined : decision.tono}>
                      {decision.label}
                    </Tag>
                  )}
                  {analisis.desactualizado && <Tag color="orange">Desactualizado</Tag>}
                </Space>
              </Space>
            </List.Item>
          );
        }}
      />
    </Card>
  );
}
