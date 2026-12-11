import { useState } from 'react';
import { CheckCircleFilled, DownloadOutlined, HistoryOutlined } from '@ant-design/icons';
import { App, Button, Card, Empty, Input, Space, Tag, Typography } from 'antd';

import { ApiError } from '../../shared/api/client';
import { formatDate } from '../licitaciones/formato';
import { exportarPreguntas, type Pregunta, type RespuestaHistorial } from './api';
import { useHistorialPreguntas, usePreguntas, useResponderPregunta } from './queries';

const { Text } = Typography;

function PreguntaItem({
  pregunta,
  codigo,
  versiones,
}: {
  pregunta: Pregunta;
  codigo: string;
  versiones: RespuestaHistorial[];
}) {
  const { message } = App.useApp();
  const guardar = useResponderPregunta(codigo);
  const [texto, setTexto] = useState(pregunta.respuesta ?? '');
  const cambiado = texto.trim() !== (pregunta.respuesta ?? '');

  const onGuardar = () =>
    guardar.mutate(
      { pregunta: pregunta.pregunta, respuesta: texto },
      {
        onSuccess: () => message.success('Respuesta guardada'),
        onError: (caught) =>
          message.error(
            caught instanceof ApiError ? caught.message : 'No fue posible guardar la respuesta',
          ),
      },
    );

  return (
    <div className="pregunta" data-respondida={Boolean(pregunta.respuesta)}>
      <Space align="start" size={8}>
        {pregunta.respuesta ? (
          <CheckCircleFilled style={{ color: '#16a34a', marginTop: 4 }} />
        ) : (
          <Tag className="pregunta__pendiente">Pendiente</Tag>
        )}
        <Text strong>{pregunta.pregunta}</Text>
        {!pregunta.vigente && <Tag>Pregunta anterior</Tag>}
      </Space>
      <Input.TextArea
        rows={2}
        maxLength={4000}
        value={texto}
        onChange={(evento) => setTexto(evento.target.value)}
        placeholder="Escribe la respuesta de la entidad o tu aclaración"
        aria-label={`Respuesta a: ${pregunta.pregunta}`}
      />
      <Space size={12} className="pregunta__pie">
        <Button size="small" type="primary" disabled={!cambiado} loading={guardar.isPending} onClick={onGuardar}>
          Guardar
        </Button>
        {pregunta.respondidoPor && (
          <Text type="secondary">
            {pregunta.respondidoPor}
            {pregunta.respondidoEn ? ` · ${formatDate(pregunta.respondidoEn)}` : ''}
          </Text>
        )}
      </Space>
      {versiones.length > 0 && (
        <div className="pregunta__historial">
          <Text type="secondary">
            {versiones.length === 1
              ? '1 versión anterior'
              : `${versiones.length} versiones anteriores`}
          </Text>
          <ul className="pregunta__versiones">
            {versiones.map((version) => (
              <li key={version.id}>
                <Text type="secondary">
                  {version.respondidoPor ?? 'Sin autor'} · {formatDate(version.respondidoEn)} ·
                  versión {version.version}
                </Text>
                <div className="pregunta__version-texto">{version.respuesta}</div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function PreguntasPanel({ codigo }: { codigo: string }) {
  const { message } = App.useApp();
  const consulta = usePreguntas(codigo);
  const [verHistorial, setVerHistorial] = useState(false);
  const historial = useHistorialPreguntas(codigo, verHistorial);
  const preguntas = consulta.data ?? [];
  const respondidas = preguntas.filter((p) => p.respuesta).length;
  // El historial se agrupa por pregunta: cada versión anterior se muestra
  // junto a la respuesta vigente.
  const versionesPorPregunta = new Map<string, RespuestaHistorial[]>();
  for (const version of historial.data ?? []) {
    const lista = versionesPorPregunta.get(version.hash) ?? [];
    lista.push(version);
    versionesPorPregunta.set(version.hash, lista);
  }

  const onExportar = async () => {
    try {
      const blob = await exportarPreguntas(codigo);
      const url = URL.createObjectURL(blob);
      const enlace = document.createElement('a');
      enlace.href = url;
      enlace.download = `preguntas-${codigo}.csv`;
      document.body.appendChild(enlace);
      enlace.click();
      enlace.remove();
      URL.revokeObjectURL(url);
    } catch (caught) {
      message.error(caught instanceof ApiError ? caught.message : 'No fue posible exportar');
    }
  };

  return (
    <Card
      title={`Preguntas para la entidad (${respondidas}/${preguntas.length} respondidas)`}
      size="small"
      extra={
        <Space size={8}>
          <Button
            size="small"
            icon={<HistoryOutlined />}
            onClick={() => setVerHistorial((abierto) => !abierto)}
          >
            Historial
          </Button>
          <Button size="small" icon={<DownloadOutlined />} onClick={onExportar} disabled={!preguntas.length}>
            Exportar CSV
          </Button>
        </Space>
      }
    >
      {preguntas.length === 0 ? (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Sin preguntas" />
      ) : (
        <div className="preguntas">
          {preguntas.map((p) => (
            <PreguntaItem
              key={`${p.hash}-${p.respuesta ?? ''}`}
              pregunta={p}
              codigo={codigo}
              versiones={versionesPorPregunta.get(p.hash) ?? []}
            />
          ))}
        </div>
      )}
    </Card>
  );
}
