import { useState } from 'react';
import { App, Button, DatePicker, Table, Tooltip } from 'antd';
import type { TableProps } from 'antd';
import { QuestionCircleOutlined, SyncOutlined } from '@ant-design/icons';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { Dayjs } from 'dayjs';

import { iniciarSincronizacion, listarSincronizaciones, type Sincronizacion } from './api';
import { ApiError } from '../../shared/api/client';
import { PageHeader } from '../../shared/ui/PageHeader';
import { StatusPill } from '../../shared/ui/StatusPill';
import { ComoFuncionaSincronizacionModal } from './ComoFuncionaSincronizacionModal';

const EN_CURSO = new Set(['pendiente', 'en_curso']);

const TONO: Record<string, string> = {
  ok: 'green',
  error: 'red',
  pendiente: 'orange',
  en_curso: 'blue',
};

function fecha(valor?: string | null): string {
  return valor
    ? new Date(valor).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' })
    : '—';
}

function dia(valor: string): string {
  return new Date(`${valor}T00:00:00`).toLocaleDateString('es-CO', { day: 'numeric', month: 'short' });
}

function conAyuda(titulo: string, ayuda: string) {
  return (
    <Tooltip title={ayuda}>
      <span className="th-ayuda">
        {titulo} <QuestionCircleOutlined />
      </span>
    </Tooltip>
  );
}

const columns: TableProps<Sincronizacion>['columns'] = [
  { title: 'Inicio', dataIndex: 'inicio', render: (v: string | null) => <span className="nowrap">{fecha(v)}</span> },
  { title: 'Fin', dataIndex: 'fin', render: (v: string | null) => <span className="nowrap">{fecha(v)}</span> },
  {
    title: conAyuda('Ventana', 'Rango de fechas consultado en SECOP'),
    render: (_, fila) =>
      fila.ventanaDesde && fila.ventanaHasta ? (
        <span className="nowrap">
          {dia(fila.ventanaDesde)} → {dia(fila.ventanaHasta)}
        </span>
      ) : (
        '—'
      ),
  },
  {
    title: 'Estado',
    dataIndex: 'estado',
    width: 130,
    render: (estado: string) => <StatusPill tono={TONO[estado] ?? 'neutral'}>{estado}</StatusPill>,
  },
  { title: conAyuda('Leídas', 'Procesos que devolvió SECOP para esa ventana'), dataIndex: 'filasLeidas', align: 'right', width: 100 },
  { title: conAyuda('Nuevas', 'Procesos que no existían y se crearon'), dataIndex: 'filasInsertadas', align: 'right', width: 100 },
  { title: conAyuda('Actualizadas', 'Procesos que ya existían y se refrescaron'), dataIndex: 'filasActualizadas', align: 'right', width: 120 },
  { title: conAyuda('Errores', 'Filas que no se pudieron guardar; ver Mensaje'), dataIndex: 'errores', align: 'right', width: 90 },
  { title: 'Mensaje', dataIndex: 'mensaje', render: (valor: string | null) => valor ?? '—' },
];

export function SincronizacionPage() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [ventana, setVentana] = useState<[Dayjs | null, Dayjs | null] | null>(null);
  const [verAyuda, setVerAyuda] = useState(false);

  const historial = useQuery({
    queryKey: ['admin', 'sincronizacion', page],
    queryFn: () => listarSincronizaciones(page, 20),
    placeholderData: keepPreviousData,
    // Mientras el worker trabaja, se refresca solo.
    refetchInterval: (consulta) =>
      consulta.state.data?.items.some((fila) => EN_CURSO.has(fila.estado)) ? 3000 : false,
  });

  const iniciar = useMutation({
    mutationFn: () =>
      iniciarSincronizacion(
        ventana?.[0]?.format('YYYY-MM-DD'),
        ventana?.[1]?.format('YYYY-MM-DD'),
      ),
    onSuccess: () => {
      message.success('Sincronización encolada: la toma el worker de ingesta');
      setPage(1);
      void queryClient.invalidateQueries({ queryKey: ['admin', 'sincronizacion'] });
    },
    onError: (caught) =>
      message.error(caught instanceof ApiError ? caught.message : 'No fue posible encolar'),
  });

  const ocupada = historial.data?.items.some((fila) => EN_CURSO.has(fila.estado)) ?? false;

  return (
    <div className="page page--wide">
      <PageHeader
        title="Sincronización con SECOP"
        description="Mantiene la plataforma al día con SECOP II: corre sola cada 24 horas sobre los últimos 2 días. Para recuperar días perdidos, elige un rango y sincroniza a mano."
        actions={
          <Button icon={<QuestionCircleOutlined />} onClick={() => setVerAyuda(true)}>
            Cómo funciona
          </Button>
        }
      />

      <div className="table-toolbar">
        <DatePicker.RangePicker
          allowEmpty={[true, true]}
          placeholder={['Desde (opcional)', 'Hasta (opcional)']}
          onChange={(valor) => setVentana(valor)}
          disabledDate={(dia) => dia.isAfter(new Date(), 'day')}
        />
        <div className="sync-acciones">
          <Button
            type="primary"
            icon={<SyncOutlined />}
            loading={iniciar.isPending}
            disabled={ocupada}
            onClick={() => iniciar.mutate()}
          >
            Sincronizar ahora
          </Button>
          {ocupada ? (
            <span className="cell-subtitle">Hay una sincronización en curso</span>
          ) : (
            <span className="cell-subtitle">Sin fechas, usa los últimos 2 días.</span>
          )}
        </div>
      </div>

      <div className="panel">
        <Table
          rowKey="id"
          size="middle"
          loading={historial.isLoading}
          dataSource={historial.data?.items ?? []}
          columns={columns}
          locale={{
            emptyText: historial.isError ? (historial.error as Error).message : 'Sin sincronizaciones',
          }}
          pagination={{
            current: page,
            pageSize: 20,
            total: historial.data?.totalRecords ?? 0,
            showSizeChanger: false,
            onChange: setPage,
          }}
        />
      </div>
      <ComoFuncionaSincronizacionModal abierto={verAyuda} onCerrar={() => setVerAyuda(false)} />
    </div>
  );
}
