import { Alert, Collapse, List, Progress, Space, Tag, Typography } from 'antd';
import type { CollapseProps } from 'antd';

import { formatNumber } from '../licitaciones/formato';
import type { ContextoAnalisis } from './api';
import { RecopilacionPanel } from './RecopilacionPanel';

const { Text } = Typography;

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="panel" style={{ padding: 16 }}>
      <div style={{ fontSize: 12, opacity: 0.65, textTransform: 'uppercase' }}>{label}</div>
      <div style={{ fontSize: 24, fontWeight: 600, lineHeight: 1.4 }}>{value}</div>
      {hint && <div style={{ fontSize: 12, opacity: 0.65 }}>{hint}</div>}
    </div>
  );
}

export function ContextoPanel({
  contexto,
  extras = [],
}: {
  contexto: ContextoAnalisis;
  extras?: NonNullable<CollapseProps['items']>;
}) {
  const { totales, documentos, oferentes, catalogo, faltantes } = contexto;

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <div
        style={{
          display: 'grid',
          gap: 12,
          gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
        }}
      >
        <Kpi label="Documentos" value={formatNumber(totales.documentos)} />
        <Kpi label="Con texto" value={formatNumber(totales.conTexto)} hint="Extraído u OCR" />
        <Kpi label="Oferentes" value={formatNumber(totales.oferentes)} />
        <Kpi
          label="Caracteres"
          value={formatNumber(totales.caracteresTexto)}
          hint="Texto analizable"
        />
      </div>

      <Progress
        percent={
          totales.documentos ? Math.round((totales.conTexto / totales.documentos) * 100) : 0
        }
        format={(pct) => `${pct}% con texto`}
        status={totales.conTexto === totales.documentos ? 'success' : 'normal'}
      />

      <Collapse
        className="analisis-fuentes"
        defaultActiveKey={faltantes.length ? ['faltantes'] : []}
        items={[
          ...(faltantes.length
            ? [
                {
                  key: 'faltantes',
                  label: `Faltantes que reducen la confianza (${faltantes.length})`,
                  children: (
                    <Alert
                      type="warning"
                      showIcon
                      message="Revisa estos puntos antes de decidir"
                      description={
                        <ul style={{ margin: 0, paddingLeft: 18 }}>
                          {faltantes.map((faltante) => (
                            <li key={faltante}>{faltante}</li>
                          ))}
                        </ul>
                      }
                    />
                  ),
                },
              ]
            : []),
          {
            key: 'insumos',
            label: `Insumos recopilados (${documentos.length})`,
            children: (
              <List
                size="small"
                dataSource={documentos}
                locale={{ emptyText: 'Sin documentos indexados' }}
                renderItem={(documento) => (
                  <List.Item>
                    <Space direction="vertical" size={2} style={{ width: '100%' }}>
                      <Space size={6} wrap>
                        <Text strong>{documento.nombre}</Text>
                        {documento.metodo && <Tag>{documento.metodo}</Tag>}
                        {documento.paginas != null && <Tag>{documento.paginas} pág.</Tag>}
                        {documento.caracteres != null && (
                          <Tag color="blue">{formatNumber(documento.caracteres)} car.</Tag>
                        )}
                        {documento.estado !== 'listo' && (
                          <Tag color="orange">{documento.estado}</Tag>
                        )}
                      </Space>
                      {documento.error && <Text type="secondary">{documento.error}</Text>}
                    </Space>
                  </List.Item>
                )}
              />
            ),
          },
          {
            key: 'senales',
            label: `Señales del catálogo de servicios (${catalogo.length})`,
            extra: (
              <Text type="secondary" style={{ fontSize: 12 }}>
                Coincidencias por palabra clave; la IA evalúa la pertinencia real
              </Text>
            ),
            children: (
              <List
                size="small"
                dataSource={catalogo}
                locale={{ emptyText: 'Sin coincidencias con el catálogo de servicios' }}
                renderItem={(coincidencia) => (
                  <List.Item>
                    <Space direction="vertical" size={4} style={{ width: '100%' }}>
                      <Space size={6} wrap>
                        <Tag color="geekblue">{coincidencia.linea}</Tag>
                        <Text strong>{coincidencia.nombre}</Text>
                        <Tag color="gold">score {coincidencia.puntaje}</Tag>
                      </Space>
                      <Space size={4} wrap>
                        {coincidencia.terminos.map((termino) => (
                          <Tag key={termino}>{termino}</Tag>
                        ))}
                      </Space>
                    </Space>
                  </List.Item>
                )}
              />
            ),
          },
          {
            key: 'recopilacion',
            label: 'Evidencia de recopilación',
            children: (
              <RecopilacionPanel
                recopilacion={contexto.recopilacion}
                generadoEn={contexto.generadoEn}
              />
            ),
          },
          ...(oferentes.length
            ? [
                {
                  key: 'oferentes-contexto',
                  label: `Oferentes en el contexto (${oferentes.length})`,
                  children: (
                    <List
                      size="small"
                      dataSource={oferentes}
                      renderItem={(oferente) => (
                        <List.Item>
                          <Space size={8} wrap>
                            <Text strong>{oferente.nombre ?? 'Sin nombre'}</Text>
                            <Text type="secondary">NIT {oferente.nit}</Text>
                          </Space>
                        </List.Item>
                      )}
                    />
                  ),
                },
              ]
            : []),
          ...extras,
        ]}
      />
    </Space>
  );
}
