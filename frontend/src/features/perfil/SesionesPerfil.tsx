import { App, Button, Popconfirm, Table, Tag, Typography } from 'antd';
import type { TableProps } from 'antd';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { ApiError } from '../../shared/api/client';
import {
  describirDispositivo,
  listarSesiones,
  revocarOtrasSesiones,
  revocarSesion,
  type SesionActiva,
} from './sesionesApi';

const { Text, Paragraph } = Typography;

function fecha(valor: string): string {
  return new Date(valor).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
}

function duracion(segundos: number): string {
  if (!segundos || segundos < 60) return 'menos de un minuto';
  const minutos = Math.floor(segundos / 60);
  if (minutos < 60) return `${minutos} min`;
  const horas = Math.floor(minutos / 60);
  const resto = minutos % 60;
  return resto ? `${horas} h ${resto} min` : `${horas} h`;
}

export function SesionesPerfil() {
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const consulta = useQuery({ queryKey: ['auth', 'sesiones'], queryFn: listarSesiones });

  const refrescar = () => queryClient.invalidateQueries({ queryKey: ['auth', 'sesiones'] });
  const alFallar = (error: unknown) =>
    message.error(error instanceof ApiError ? error.message : 'No fue posible cerrar la sesión');

  const cerrar = useMutation({
    mutationFn: revocarSesion,
    onSuccess: () => {
      message.success('Sesión cerrada');
      void refrescar();
    },
    onError: alFallar,
  });
  const cerrarOtras = useMutation({
    mutationFn: revocarOtrasSesiones,
    onSuccess: ({ cerradas }) => {
      message.success(cerradas === 1 ? 'Se cerró 1 sesión' : `Se cerraron ${cerradas} sesiones`);
      void refrescar();
    },
    onError: alFallar,
  });

  const sesiones = consulta.data ?? [];
  const hayOtras = sesiones.some((sesion) => !sesion.actual);

  const columnas: TableProps<SesionActiva>['columns'] = [
    {
      title: 'Dispositivo',
      render: (_, sesion) => (
        <>
          {describirDispositivo(sesion.userAgent)}{' '}
          {sesion.actual && <Tag color="green">Esta sesión</Tag>}
        </>
      ),
    },
    { title: 'IP', dataIndex: 'ip', width: 140, render: (ip: string | null) => ip ?? '—' },
    { title: 'Iniciada', dataIndex: 'createdAt', width: 150, render: fecha },
    {
      title: 'Última actividad',
      dataIndex: 'ultimaActividad',
      width: 170,
      render: (valor: string | null | undefined) => (valor ? fecha(valor) : '—'),
    },
    {
      title: 'Tiempo',
      dataIndex: 'duracionSegundos',
      width: 130,
      render: (segundos: number) => duracion(segundos),
    },
    { title: 'Vence', dataIndex: 'expiresAt', width: 150, render: fecha },
    {
      title: '',
      width: 110,
      render: (_, sesion) =>
        sesion.actual ? null : (
          <Popconfirm
            title="Cerrar esta sesión"
            okText="Cerrar"
            cancelText="Cancelar"
            onConfirm={() => cerrar.mutate(sesion.id)}
          >
            <Button size="small" danger>
              Cerrar
            </Button>
          </Popconfirm>
        ),
    },
  ];

  return (
    <div className="session-zone" style={{ display: 'block' }} data-testid="sesiones">
      <Text strong>Sesiones activas</Text>
      <Paragraph type="secondary">
        Los dispositivos donde tu cuenta tiene la sesión abierta. Cerrar una no interrumpe de
        inmediato a quien la usa: su acceso termina en cuanto vence el token que ya tiene.
      </Paragraph>
      <Table
        rowKey="id"
        size="small"
        loading={consulta.isLoading}
        dataSource={sesiones}
        columns={columnas}
        pagination={false}
        scroll={{ x: 'max-content' }}
        locale={{
          emptyText: consulta.isError ? (consulta.error as Error).message : 'Sin sesiones activas',
        }}
      />
      {hayOtras && (
        <Popconfirm
          title="Cerrar las demás sesiones"
          description="Se cierran todas menos esta."
          okText="Cerrar"
          cancelText="Cancelar"
          onConfirm={() => cerrarOtras.mutate()}
        >
          <Button danger loading={cerrarOtras.isPending} style={{ marginTop: 12 }}>
            Cerrar las demás sesiones
          </Button>
        </Popconfirm>
      )}
    </div>
  );
}
