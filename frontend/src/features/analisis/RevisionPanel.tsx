import { useState } from 'react';
import { App, Button, Card, Input, Segmented, Space, Tag, Timeline, Typography } from 'antd';

import { ApiError } from '../../shared/api/client';
import { formatDate } from '../licitaciones/formato';
import type { AcuerdoRevision } from './api';
import { useRevisarAnalisis, useRevisiones } from './queries';

const { Text } = Typography;

const ETIQUETA: Record<AcuerdoRevision, { label: string; color: string }> = {
  de_acuerdo: { label: 'De acuerdo con la IA', color: 'green' },
  parcial: { label: 'Parcialmente de acuerdo', color: 'orange' },
  en_desacuerdo: { label: 'En desacuerdo', color: 'red' },
};

export function RevisionPanel({ codigo }: { codigo: string }) {
  const { message } = App.useApp();
  const revisar = useRevisarAnalisis(codigo);
  const historial = useRevisiones(codigo);
  const [notas, setNotas] = useState('');
  const [acuerdo, setAcuerdo] = useState<AcuerdoRevision | null>(null);
  const revisiones = historial.data ?? [];

  const enviar = () =>
    revisar.mutate(
      { notas: notas.trim() || null, acuerdo },
      {
        onSuccess: () => {
          setNotas('');
          setAcuerdo(null);
          message.success('Revisión registrada');
        },
        onError: (caught) =>
          message.error(
            caught instanceof ApiError ? caught.message : 'No fue posible registrar la revisión',
          ),
      },
    );

  return (
    <Card
      title={`Revisión humana${revisiones.length ? ` (${revisiones.length})` : ' · pendiente'}`}
      size="small"
    >
      <Space direction="vertical" size={12} style={{ width: '100%' }}>
        <Text type="secondary">
          La IA no decide sola: indica si estás de acuerdo y deja tus notas. Puedes revisar de
          nuevo cuando cambie la información; el historial se conserva.
        </Text>
        <Segmented<AcuerdoRevision>
          value={acuerdo ?? undefined}
          onChange={setAcuerdo}
          options={(Object.keys(ETIQUETA) as AcuerdoRevision[]).map((clave) => ({
            value: clave,
            label: ETIQUETA[clave].label,
          }))}
        />
        <Input.TextArea
          rows={3}
          maxLength={2000}
          value={notas}
          onChange={(evento) => setNotas(evento.target.value)}
          placeholder="Notas de revisión (opcional)"
        />
        <Button type="primary" loading={revisar.isPending} onClick={enviar}>
          {revisiones.length ? 'Registrar nueva revisión' : 'Marcar como revisado'}
        </Button>
        {revisiones.length > 0 && (
          <Timeline
            items={revisiones.map((rev) => ({
              key: rev.id,
              color: rev.acuerdo ? ETIQUETA[rev.acuerdo].color : 'gray',
              children: (
                <Space direction="vertical" size={2}>
                  <Space size={6} wrap>
                    <Text strong>{rev.revisadoPor ?? 'Usuario eliminado'}</Text>
                    <Text type="secondary">{formatDate(rev.revisadoEn)}</Text>
                    {rev.acuerdo && (
                      <Tag color={ETIQUETA[rev.acuerdo].color}>{ETIQUETA[rev.acuerdo].label}</Tag>
                    )}
                    {rev.decisionIa && <Tag>IA: {rev.decisionIa}</Tag>}
                  </Space>
                  {rev.notas && <Text type="secondary">{rev.notas}</Text>}
                </Space>
              ),
            }))}
          />
        )}
      </Space>
    </Card>
  );
}
