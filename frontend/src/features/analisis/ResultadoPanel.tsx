import { useMemo, type ReactNode } from 'react';
import {
  BankOutlined,
  FileSearchOutlined,
  QuestionCircleOutlined,
  SafetyCertificateOutlined,
  TeamOutlined,
  WarningOutlined,
} from '@ant-design/icons';
import { App, Button, Card, Empty, Progress, Space, Table, Tabs, Tag, Typography } from 'antd';
import type { TableProps } from 'antd';

import { ApiError } from '../../shared/api/client';
import { descargarDocumento } from '../licitaciones/documentos';
import { contextoDe, type Analisis, type ResultadoAnalisis } from './api';
import { PreguntasPanel } from './PreguntasPanel';
import { etiquetaDecision, porcentajeConfianza } from './resumen';

const { Paragraph, Text, Title } = Typography;

type Severidad = 'alta' | 'media' | 'baja';

const COLOR_SEVERIDAD: Record<Severidad, string> = {
  alta: 'red',
  media: 'orange',
  baja: 'blue',
};

/** Heurística sobre el texto: la IA aún no entrega severidad estructurada. */
function severidadDe(texto: string): Severidad {
  const t = texto.toLowerCase();
  if (/eliminatori|inviable|inminente|cr[ií]tic|no es viable|ilegible|inhabilit/.test(t)) {
    return 'alta';
  }
  if (/inconsisten|diferencia|incompleta|insuficiente|exposici|erosion|comercial|plazo/.test(t)) {
    return 'media';
  }
  return 'baja';
}

/** Separa "Categoría: detalle" cuando el prefijo es corto. */
function partirCategoria(texto: string): { categoria: string | null; detalle: string } {
  const indice = texto.indexOf(':');
  if (indice > 2 && indice <= 40) {
    return { categoria: texto.slice(0, indice).trim(), detalle: texto.slice(indice + 1).trim() };
  }
  return { categoria: null, detalle: texto };
}

function normalizar(texto: string): string {
  return texto
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

function Tarjetas({
  items,
  conSeveridad = false,
  vacio,
}: {
  items: string[] | undefined;
  conSeveridad?: boolean;
  vacio: string;
}) {
  // El orden y la severidad se calculan una vez por lista: se recalculaban en
  // cada render (y con ellas las expresiones regulares de severidad).
  const tarjetas = useMemo(() => {
    const lista = items ?? [];
    const preparadas = lista.map((item) => ({
      item,
      ...partirCategoria(item),
      severidad: conSeveridad ? severidadDe(item) : null,
    }));
    if (!conSeveridad) return preparadas;
    return [...preparadas].sort(
      (a, b) => ORDEN[a.severidad ?? 'baja'] - ORDEN[b.severidad ?? 'baja'],
    );
  }, [items, conSeveridad]);

  if (!items?.length) {
    return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={vacio} />;
  }
  return (
    <div className="analisis-grid">
      {tarjetas.map(({ item, categoria, detalle, severidad }, indice) => (
        <div
          key={item}
          className="analisis-tarjeta"
          data-severidad={severidad ?? undefined}
          style={{ animationDelay: `${Math.min(indice, 10) * 30}ms` }}
        >
          <Space size={6} wrap>
            {severidad && <Tag color={COLOR_SEVERIDAD[severidad]}>{severidad.toUpperCase()}</Tag>}
            {categoria && <Text strong>{categoria}</Text>}
          </Space>
          <Paragraph style={{ margin: 0 }}>{detalle}</Paragraph>
        </div>
      ))}
    </div>
  );
}

const ORDEN: Record<Severidad, number> = { alta: 0, media: 1, baja: 2 };

function Evidencia({
  analisis,
  resultado,
}: {
  analisis: Analisis;
  resultado: ResultadoAnalisis | null;
}) {
  const { message } = App.useApp();
  const contexto = contextoDe(analisis);
  const documentos = useMemo(() => contexto?.documentos ?? [], [contexto]);
  const grupos = useMemo(() => {
    const mapa = new Map<string, NonNullable<ResultadoAnalisis['evidencia']>>();
    for (const evidencia of resultado?.evidencia ?? []) {
      const nombre = evidencia.documento ?? 'Documento';
      mapa.set(nombre, [...(mapa.get(nombre) ?? []), evidencia]);
    }
    return [...mapa.entries()];
  }, [resultado]);
  // Los nombres se normalizan una vez: antes se repetía la normalización en
  // cada clic sobre una cita.
  const documentosNormalizados = useMemo(
    () =>
      documentos.map((documento) => ({
        id: documento.id,
        nombre: documento.nombre,
        clave: normalizar(documento.nombre),
      })),
    [documentos],
  );

  const abrir = async (nombre: string, pagina: number | null | undefined) => {
    const buscado = normalizar(nombre);
    const documento = documentosNormalizados.find((d) => {
      const actual = d.clave;
      return actual === buscado || actual.includes(buscado) || buscado.includes(actual);
    });
    if (!documento) {
      message.warning('No se encontró el archivo de esta cita');
      return;
    }
    try {
      const blob = await descargarDocumento(analisis.codigo, documento.id);
      const enlace = document.createElement('a');
      enlace.href = `${URL.createObjectURL(blob)}${pagina ? `#page=${pagina}` : ''}`;
      enlace.target = '_blank';
      enlace.rel = 'noreferrer';
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
    } catch (caught) {
      message.error(caught instanceof ApiError ? caught.message : 'No fue posible abrir el documento');
    }
  };

  if (!grupos.length) {
    return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Sin evidencia citada" />;
  }
  return (
    <div className="analisis-grid">
      {grupos.map(([nombre, citas]) => (
        <Card key={nombre} size="small" title={nombre} className="analisis-tarjeta-card">
          <Space direction="vertical" size={10} style={{ width: '100%' }}>
            {citas.map((cita, indice) => (
              <div key={`${nombre}-${indice}`} className="analisis-cita">
                <Text type="secondary">“{cita.cita}”</Text>
                {cita.pagina != null && (
                  <Button size="small" type="link" onClick={() => abrir(nombre, cita.pagina)}>
                    Abrir pág. {cita.pagina}
                  </Button>
                )}
              </div>
            ))}
          </Space>
        </Card>
      ))}
    </div>
  );
}

type FilaMatriz = NonNullable<ResultadoAnalisis['relacionEmpresa']>[number];

/** Columnas de la matriz de la empresa: son fijas, no cambian con los datos. */
const COLUMNAS_MATRIZ: TableProps<FilaMatriz>['columns'] = [
  { title: 'Servicio', dataIndex: 'servicio', width: 200 },
  { title: 'Brecha', dataIndex: 'brecha' },
  { title: 'Acción', dataIndex: 'accion' },
];

function Mercado({ resultado }: { resultado: ResultadoAnalisis | null }) {
  const matriz = resultado?.relacionEmpresa ?? [];
  return (
    <Space direction="vertical" size={20} style={{ width: '100%' }}>
      <section>
        <Title level={5}>Competencia conocida</Title>
        <Tarjetas items={resultado?.competencia} vacio="Sin información de competencia" />
      </section>
      <section>
        <Title level={5}>Matriz de la empresa vs requisitos</Title>
        {matriz.length ? (
          <Table<FilaMatriz>
            size="small"
            rowKey={(fila) => fila.servicio ?? ''}
            pagination={false}
            dataSource={matriz}
            columns={COLUMNAS_MATRIZ}
            expandable={{
              expandedRowRender: (fila) => (
                <Text type="secondary">
                  <strong>Evidencia:</strong> {fila.evidencia ?? '—'}
                </Text>
              ),
            }}
          />
        ) : (
          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Sin matriz generada" />
        )}
      </section>
    </Space>
  );
}

interface Props {
  analisis: Analisis;
  resultado: ResultadoAnalisis | null;
  revision: ReactNode;
  fuentes: ReactNode;
  urlProceso?: string | null;
}

export function ResultadoPanel({ analisis, resultado, revision, fuentes, urlProceso }: Props) {
  const decision = etiquetaDecision(resultado?.recomendacion?.decision ?? analisis.recomendacion);
  const confianza = porcentajeConfianza(resultado?.recomendacion?.confianza ?? analisis.confianza);
  const riesgos = resultado?.riesgos ?? [];
  const preguntas = resultado?.preguntasEntidad ?? [];
  const evidencia = resultado?.evidencia ?? [];

  if (!resultado) {
    return (
      <Card size="small">
        <Title level={5} style={{ marginTop: 0 }}>
          Resultado sin estructura
        </Title>
        <Text type="secondary">
          El análisis quedó registrado, pero sin el contrato estructurado de la IA.
        </Text>
        <div style={{ marginTop: 16 }}>{fuentes}</div>
      </Card>
    );
  }

  return (
    <div className="analisis-shell">
      <div className="analisis-decision" data-tono={decision.tono}>
        <Progress
          type="circle"
          size={64}
          percent={confianza}
          strokeColor={
            decision.tono === 'green' ? '#16a34a' : decision.tono === 'red' ? '#dc2626' : '#d97706'
          }
        />
        <div className="analisis-decision__texto">
          <Text type="secondary">Recomendación de la IA · confianza {confianza}%</Text>
          <Title level={3} style={{ margin: 0 }}>
            {decision.label}
          </Title>
        </div>
        {urlProceso && (
          <Button type="primary" href={urlProceso} target="_blank" rel="noreferrer">
            Ver oferta en SECOP
          </Button>
        )}
      </div>

      <Tabs
        className="analisis-tabs"
        items={[
          {
            key: 'resumen',
            label: (
              <span>
                <SafetyCertificateOutlined /> Resumen
              </span>
            ),
            children: (
              <Space direction="vertical" size={16} style={{ width: '100%' }}>
                {resultado.recomendacion?.justificacion && (
                  <Card size="small" title="Por qué">
                    <Paragraph style={{ marginBottom: 0 }}>
                      {resultado.recomendacion.justificacion}
                    </Paragraph>
                  </Card>
                )}
                {resultado.recomendacion?.condiciones?.length ? (
                  <Card size="small" title="Condiciones para reconsiderar">
                    <ul className="analisis-condiciones">
                      {resultado.recomendacion.condiciones.map((condicion) => (
                        <li key={condicion}>{condicion}</li>
                      ))}
                    </ul>
                  </Card>
                ) : null}
                <Card size="small" title="Resumen ejecutivo">
                  <Paragraph style={{ marginBottom: 0, whiteSpace: 'pre-line' }}>
                    {resultado.resumenEjecutivo ?? analisis.resumen ?? 'Sin resumen generado.'}
                  </Paragraph>
                </Card>
                <section>
                  <Title level={5}>Información clave</Title>
                  <Tarjetas items={resultado.informacionClave} vacio="Sin información clave" />
                </section>
                {revision}
              </Space>
            ),
          },
          {
            key: 'riesgos',
            label: (
              <span role="status" aria-live="polite">
                <WarningOutlined /> Riesgos ({riesgos.length})
              </span>
            ),
            children: <Tarjetas items={riesgos} conSeveridad vacio="Sin riesgos identificados" />,
          },
          {
            key: 'preguntas',
            label: (
              <span role="status" aria-live="polite">
                <QuestionCircleOutlined /> Preguntas ({preguntas.length})
              </span>
            ),
            children: <PreguntasPanel codigo={analisis.codigo} />,
          },
          {
            key: 'mercado',
            label: (
              <span>
                <TeamOutlined /> Mercado
              </span>
            ),
            children: <Mercado resultado={resultado} />,
          },
          {
            key: 'evidencia',
            label: (
              <span role="status" aria-live="polite">
                <FileSearchOutlined /> Evidencia ({evidencia.length})
              </span>
            ),
            children: <Evidencia analisis={analisis} resultado={resultado} />,
          },
          {
            key: 'fuentes',
            label: (
              <span>
                <BankOutlined /> Fuentes
              </span>
            ),
            children: fuentes,
          },
        ]}
      />
    </div>
  );
}
