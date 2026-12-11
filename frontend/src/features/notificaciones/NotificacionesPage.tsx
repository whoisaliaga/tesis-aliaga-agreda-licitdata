import { useState } from 'react';
import { App, Button, Card, Table, Tag } from 'antd';
import type { TableProps } from 'antd';
import { useNavigate } from 'react-router-dom';

import { ApiError } from '../../shared/api/client';
import type { Notificacion } from './api';
import { useMarcarLeida, useMarcarTodas, useNotificaciones } from './queries';
import { PageHeader } from '../../shared/ui/PageHeader';



function formatearFecha(valor: string): string {
  return new Date(valor).toLocaleString('es-CO', {
    timeZone: 'America/Bogota',
    dateStyle: 'short',
    timeStyle: 'short',
  });
}

export function NotificacionesPage() {
  const [page, setPage] = useState(1);
  const { data, isLoading } = useNotificaciones(page);
  const marcarLeida = useMarcarLeida();
  const marcarTodas = useMarcarTodas();
  const { message } = App.useApp();
  const navigate = useNavigate();

  const abrir = async (notificacion: Notificacion) => {
    try {
      if (!notificacion.leida) await marcarLeida.mutateAsync(notificacion.id);
      if (notificacion.licitacionCodigo) {
        navigate(`/licitaciones?search=${encodeURIComponent(notificacion.licitacionCodigo)}`);
      }
    } catch (caught) {
      message.error(caught instanceof ApiError ? caught.message : 'No fue posible abrir');
    }
  };

  const columns: TableProps<Notificacion>['columns'] = [
    {
      title: 'Notificación',
      dataIndex: 'titulo',
      render: (valor: string, registro) => (
        <div>
          <div className="cell-title">{valor}</div>
          <div className="cell-subtitle">{registro.mensaje ?? ''}</div>
        </div>
      ),
    },
    {
      title: 'Código',
      dataIndex: 'licitacionCodigo',
      width: 170,
      render: (valor: string | null) => (valor ? <Tag>{valor}</Tag> : '—'),
    },
    {
      title: 'Fecha',
      dataIndex: 'createdAt',
      width: 170,
      render: (valor: string) => formatearFecha(valor),
    },
    {
      title: 'Estado',
      dataIndex: 'leida',
      width: 110,
      render: (leida: boolean) =>
        leida ? <Tag color="default">Leída</Tag> : <Tag color="red">Nueva</Tag>,
    },
  ];

  return (
    <div className="page page--wide">
      <PageHeader
        title="Notificaciones"
        description="Alertas de cierre de los procesos que sigues o en los que participas."
        actions={
          <>
<Button
          onClick={() => marcarTodas.mutate()}
          loading={marcarTodas.isPending}
         
        >
          Marcar todas como leídas
        </Button>
          </>
        }
      />

      <Card className="table-card" size="small">
        <Table<Notificacion>
          rowKey="id"
          size="middle"
          loading={isLoading}
          dataSource={data?.items ?? []}
          columns={columns}
          onRow={(registro) => ({
            onClick: () => void abrir(registro),
            className: 'row-click',
          })}
          pagination={{
            current: page,
            pageSize: 20,
            total: data?.totalRecords ?? 0,
            showSizeChanger: false,
            onChange: setPage,
          }}
          locale={{ emptyText: 'Sin notificaciones' }}
        />
      </Card>
    </div>
  );
}
