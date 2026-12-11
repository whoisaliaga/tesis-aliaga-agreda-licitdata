import { useState } from 'react';
import { Segmented, Table } from 'antd';
import type { TableProps } from 'antd';
import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { listarLogs, type EventoAuth } from './api';
import { StatusPill } from '../../shared/ui/StatusPill';
import { PageHeader } from '../../shared/ui/PageHeader';



function formatearFecha(valor: string): string {
  return new Date(valor).toLocaleString('es-CO', {
    dateStyle: 'short',
    timeStyle: 'medium',
  });
}

const columns: TableProps<EventoAuth>['columns'] = [
  {
    title: 'Fecha',
    dataIndex: 'createdAt',
    width: 190,
    render: (valor: string) => formatearFecha(valor),
  },
  {
    title: 'Email',
    dataIndex: 'email',
    render: (valor: string | null) => valor ?? '—',
  },
  { title: 'Acción', dataIndex: 'accion', width: 190 },
  {
    title: 'Resultado',
    dataIndex: 'exito',
    width: 130,
    render: (exito: boolean) =>
      exito ? <StatusPill tono="green">Éxito</StatusPill> : <StatusPill tono="red">Fallido</StatusPill>,
  },
  { title: 'IP', dataIndex: 'ip', width: 150, render: (valor: string | null) => valor ?? '—' },
];

export function LogsPage() {
  const [page, setPage] = useState(1);
  const [resultado, setResultado] = useState<'todos' | 'exito' | 'fallido'>('todos');
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['admin', 'logs', page],
    queryFn: () => listarLogs(page, 50),
    placeholderData: keepPreviousData,
  });

  return (
    <div className="page page--wide">
      <PageHeader
        title="Auditoría de accesos"
        description="Inicios de sesión, recuperaciones y cambios administrativos."
      />

      <div className="table-toolbar">
        <Segmented
          value={resultado}
          onChange={(v) => setResultado(v as typeof resultado)}
          options={[
            { label: 'Todos', value: 'todos' },
            { label: 'Éxito', value: 'exito' },
            { label: 'Fallidos', value: 'fallido' },
          ]}
        />
        <span className="cell-subtitle">Filtra los eventos de la página actual</span>
      </div>

      <div className="panel">
        <Table
          rowKey="id"
          size="middle"
          loading={isLoading}
          dataSource={(data?.items ?? []).filter((e) =>
            resultado === 'todos' ? true : resultado === 'exito' ? e.exito : !e.exito,
          )}
          columns={columns}
          locale={{ emptyText: isError ? (error as Error)?.message : 'Sin eventos' }}
          pagination={{
            current: page,
            pageSize: 50,
            total: data?.totalRecords ?? 0,
            showSizeChanger: false,
            onChange: setPage,
          }}
        />
      </div>
    </div>
  );
}
