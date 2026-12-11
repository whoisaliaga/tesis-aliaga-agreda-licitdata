import { useMemo, useState } from 'react';
import { Button, DatePicker, Input, Select, Space, Table, Tooltip } from 'antd';
import { QuestionCircleOutlined } from '@ant-design/icons';
import type { TableProps } from 'antd';
import type { Dayjs } from 'dayjs';
import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { listarAcciones, listarActividad, type Actividad } from './api';
import { StatusPill } from '../../shared/ui/StatusPill';
import { PageHeader } from '../../shared/ui/PageHeader';
import { infoAccion, opcionesAgrupadas } from './accionesActividad';
import { ComoFuncionaActividadModal } from './ComoFuncionaActividadModal';

const { RangePicker } = DatePicker;

function formatearFecha(valor: string | null | undefined): string {
  if (!valor) return '—';
  return new Date(valor).toLocaleString('es-CO', {
    dateStyle: 'short',
    timeStyle: 'medium',
  });
}

function descripcionDetalle(detalle: Record<string, unknown> | null): string {
  if (!detalle || Object.keys(detalle).length === 0) return '—';
  return Object.entries(detalle)
    .map(([clave, valor]) => `${clave}: ${String(valor)}`)
    .join(' · ');
}

const columns: TableProps<Actividad>['columns'] = [
  {
    title: 'Fecha',
    dataIndex: 'createdAt',
    width: 190,
    render: (valor: string) => formatearFecha(valor),
  },
  {
    title: 'Usuario',
    dataIndex: 'email',
    render: (valor: string | null) => valor ?? '—',
  },
  {
    title: 'Acción',
    dataIndex: 'accion',
    width: 300,
    render: (codigo: string) => (
      <Tooltip title={codigo}>
        <span>{infoAccion(codigo).etiqueta}</span>
      </Tooltip>
    ),
  },
  {
    title: 'Resultado',
    dataIndex: 'exito',
    width: 130,
    render: (exito: boolean) =>
      exito ? <StatusPill tono="green">Éxito</StatusPill> : <StatusPill tono="red">Fallido</StatusPill>,
  },
  { title: 'IP', dataIndex: 'ip', width: 150, render: (valor: string | null) => valor ?? '—' },
  {
    title: 'Detalle',
    dataIndex: 'detalle',
    render: (valor: Record<string, unknown> | null) => descripcionDetalle(valor),
  },
];

export function ActividadPage() {
  const [page, setPage] = useState(1);
  const [usuario, setUsuario] = useState('');
  const [accion, setAccion] = useState<string | undefined>(undefined);
  const [rango, setRango] = useState<[Dayjs | null, Dayjs | null] | null>(null);
  const [verAyuda, setVerAyuda] = useState(false);

  const filtros = useMemo(
    () => ({
      usuario: usuario.trim() || undefined,
      accion,
      desde: rango?.[0]?.startOf('day').toISOString(),
      hasta: rango?.[1]?.endOf('day').toISOString(),
    }),
    [usuario, accion, rango],
  );

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['admin', 'actividad', filtros, page],
    queryFn: () => listarActividad(filtros, page, 50),
    placeholderData: keepPreviousData,
  });

  const { data: acciones } = useQuery({
    queryKey: ['admin', 'actividad', 'acciones'],
    queryFn: listarAcciones,
    staleTime: 300_000,
  });

  return (
    <div className="page page--wide">
      <PageHeader
        title="Actividad de los usuarios"
        description="Bitácora de quién hizo qué y cuándo: procesos consultados, exportaciones, documentos, análisis con IA y cambios de administración. Se conserva 180 días."
        actions={
          <Button icon={<QuestionCircleOutlined />} onClick={() => setVerAyuda(true)}>
            Cómo funciona
          </Button>
        }
      />

      <div className="table-toolbar">
        <Space wrap>
          <Input
            allowClear
            placeholder="Buscar por correo"
            value={usuario}
            onChange={(e) => {
              setUsuario(e.target.value);
              setPage(1);
            }}
            style={{ width: 220 }}
          />
          <Select
            allowClear
            showSearch
            placeholder="Todas las acciones"
            value={accion}
            onChange={(valor) => {
              setAccion(valor);
              setPage(1);
            }}
            options={opcionesAgrupadas(acciones?.acciones ?? [])}
            optionFilterProp="label"
            style={{ minWidth: 240 }}
          />
          <RangePicker
            onChange={(valores) => {
              setRango(valores as [Dayjs | null, Dayjs | null] | null);
              setPage(1);
            }}
          />
        </Space>
      </div>

      <div className="panel">
        <Table
          rowKey="id"
          size="middle"
          loading={isLoading}
          dataSource={data?.items ?? []}
          columns={columns}
          locale={{ emptyText: isError ? (error as Error)?.message : 'Sin actividad' }}
          pagination={{
            current: page,
            pageSize: 50,
            total: data?.totalRecords ?? 0,
            showSizeChanger: false,
            onChange: setPage,
          }}
        />
      </div>
      <ComoFuncionaActividadModal abierto={verAyuda} onCerrar={() => setVerAyuda(false)} />
    </div>
  );
}
