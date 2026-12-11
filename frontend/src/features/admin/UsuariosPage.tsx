import { useState } from 'react';
import {
  App,
  Avatar,
  Button,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Switch,
  Table,
} from 'antd';
import type { TableProps } from 'antd';
import { CopyOutlined, KeyOutlined, LinkOutlined, PlusOutlined, SearchOutlined } from '@ant-design/icons';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { ApiError } from '../../shared/api/client';
import { useAuth } from '../auth/useAuth';
import {
  cambiarEstado,
  cambiarRol,
  crearResetLink,
  crearUsuario,
  restablecerPasswordAdmin,
  listarUsuarios,
  type CrearUsuarioPayload,
  type ResetLink,
  type UsuarioAdmin,
} from './api';
import { usePoliticaPassword } from '../auth/usePoliticaPassword';
import { ROL_LABEL, rolesGestionables } from './roles';
import { StatusPill } from '../../shared/ui/StatusPill';

interface ResetForm {
  nuevaPassword: string;
  confirmacion: string;
}
import { PageHeader } from '../../shared/ui/PageHeader';



function formatearFecha(valor: string | null | undefined): string {
  if (!valor) return '—';
  return new Date(valor).toLocaleString('es-CO', { dateStyle: 'short', timeStyle: 'short' });
}

export function UsuariosPage() {
  const { reglas: reglasPassword } = usePoliticaPassword();
  const { usuario: actor } = useAuth();
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [creando, setCreando] = useState(false);
  const [resetLink, setResetLink] = useState<ResetLink | null>(null);
  const [resetUsuario, setResetUsuario] = useState<UsuarioAdmin | null>(null);
  const [form] = Form.useForm<CrearUsuarioPayload>();
  const [resetForm] = Form.useForm<ResetForm>();

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['admin', 'usuarios', search, page],
    queryFn: () => listarUsuarios(search, page, 20),
    placeholderData: keepPreviousData,
  });

  const invalidar = () =>
    queryClient.invalidateQueries({ queryKey: ['admin', 'usuarios'] });

  const mutacionCrear = useMutation({
    mutationFn: crearUsuario,
    onSuccess: (creado) => {
      message.success(`Usuario ${creado.email} creado`);
      setCreando(false);
      form.resetFields();
      invalidar();
    },
    onError: (caught) =>
      message.error(caught instanceof ApiError ? caught.message : 'No fue posible crear'),
  });

  const mutacionEstado = useMutation({
    mutationFn: ({ id, activo }: { id: string; activo: boolean }) => cambiarEstado(id, activo),
    onSuccess: (actualizado) => {
      message.success(actualizado.activo ? 'Usuario activado' : 'Usuario desactivado');
      invalidar();
    },
    onError: (caught) =>
      message.error(caught instanceof ApiError ? caught.message : 'No fue posible actualizar'),
  });

  const mutacionReset = useMutation({
    mutationFn: (id: string) => crearResetLink(id),
    onSuccess: (link) => setResetLink(link),
    onError: (caught) =>
      message.error(
        caught instanceof ApiError ? caught.message : 'No fue posible generar el enlace',
      ),
  });

  const mutacionPassword = useMutation({
    mutationFn: ({ id, password }: { id: string; password: string }) =>
      restablecerPasswordAdmin(id, password),
    onSuccess: () => {
      message.success(
        'Contraseña temporal actualizada. Compártela por un canal seguro.',
      );
      setResetUsuario(null);
      setResetLink(null);
      resetForm.resetFields();
      invalidar();
    },
    onError: (caught) =>
      message.error(
        caught instanceof ApiError
          ? caught.message
          : 'No fue posible restablecer la contraseña',
      ),
  });

  const mutacionRol = useMutation({
    mutationFn: ({ id, rol }: { id: string; rol: string }) => cambiarRol(id, rol),
    onSuccess: (actualizado) => {
      message.success(`Rol actualizado a ${ROL_LABEL[actualizado.rol]}`);
      invalidar();
    },
    onError: (caught) =>
      message.error(caught instanceof ApiError ? caught.message : 'No fue posible actualizar'),
  });

  const opcionesRol = rolesGestionables(actor?.rol ?? 'analista').map((rol) => ({
    value: rol,
    label: ROL_LABEL[rol],
  }));

  const columns: TableProps<UsuarioAdmin>['columns'] = [
    {
      title: 'Email',
      dataIndex: 'email',
      render: (valor: string, registro) => (
        <div className="user-cell">
          <Avatar size={32} className="user-chip__avatar">
            {registro.nombre.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join('')}
          </Avatar>
          <div>
            <div className="cell-title">{valor}</div>
            <div className="cell-subtitle">{registro.nombre}</div>
          </div>
        </div>
      ),
    },
    {
      title: 'Rol',
      dataIndex: 'rol',
      width: 190,
      render: (rol: string, registro) => {
        const esPropio = registro.id === actor?.id;
        return (
          <Select
            size="small"
            aria-label={`Rol de ${registro.email}`}
            value={rol}
            disabled={esPropio || mutacionRol.isPending}
            options={opcionesRol}
            style={{ width: 140 }}
            onChange={(nuevo) => mutacionRol.mutate({ id: registro.id, rol: nuevo })}
          />
        );
      },
    },
    {
      title: 'Estado',
      dataIndex: 'activo',
      width: 170,
      render: (activo: boolean, registro) => {
        const esPropio = registro.id === actor?.id;
        return (
          <Space>
            <Switch
              size="small"
              aria-label={`${activo ? 'Desactivar' : 'Activar'} a ${registro.email}`}
              checked={activo}
              disabled={esPropio || mutacionEstado.isPending}
              onChange={(siguiente) =>
                mutacionEstado.mutate({ id: registro.id, activo: siguiente })
              }
            />
            <StatusPill tono={activo ? 'green' : 'neutral'}>{activo ? 'Activo' : 'Inactivo'}</StatusPill>
          </Space>
        );
      },
    },
    {
      title: 'Último acceso',
      dataIndex: 'ultimoLogin',
      width: 170,
      render: (valor: string | null) => formatearFecha(valor),
    },
    {
      title: 'Última actividad',
      dataIndex: 'ultimaActividad',
      width: 170,
      render: (valor: string | null | undefined) =>
        valor ? formatearFecha(valor) : '—',
    },
    {
      title: 'Acciones',
      width: 220,
      render: (_, registro) => {
        const esPropio = registro.id === actor?.id;
        return (
          <Button
            size="small"
            icon={<KeyOutlined />}
            disabled={esPropio}
            onClick={() => {
              setResetUsuario(registro);
              setResetLink(null);
              resetForm.resetFields();
            }}
          >
            Restablecer contraseña
          </Button>
        );
      },
    },
  ];

  return (
    <div className="page page--wide">
      <PageHeader
        title="Usuarios"
        description="Altas, roles y estado de acceso. La jerarquía se valida en el backend."
      />

      <div className="table-toolbar">
        <Input.Search
          allowClear
          prefix={<SearchOutlined />}
          placeholder="Buscar por email o nombre"
          onSearch={(valor) => {
            setSearch(valor);
            setPage(1);
          }}
          style={{ maxWidth: 360 }}
        />
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreando(true)}>
          Nuevo usuario
        </Button>
      </div>

      <div className="panel">
        <Table
          rowKey="id"
          size="middle"
          loading={isLoading}
          dataSource={data?.items ?? []}
          columns={columns}
          locale={{
            emptyText: isError
              ? (error as Error)?.message
              : 'No hay usuarios que coincidan',
          }}
          pagination={{
            current: page,
            pageSize: 20,
            total: data?.totalRecords ?? 0,
            showSizeChanger: false,
            onChange: setPage,
          }}
        />
      </div>

      <Modal
        open={Boolean(resetUsuario)}
        title="Restablecer contraseña"
        onCancel={() => {
          setResetUsuario(null);
          setResetLink(null);
          resetForm.resetFields();
        }}
        footer={[
          <Button
            key="cancelar"
            onClick={() => {
              setResetUsuario(null);
              setResetLink(null);
              resetForm.resetFields();
            }}
          >
            Cancelar
          </Button>,
          <Button
            key="guardar"
            type="primary"
            loading={mutacionPassword.isPending}
            onClick={() => resetForm.submit()}
          >
            Guardar contraseña
          </Button>,
        ]}
      >
        <Space direction="vertical" size={12} style={{ width: '100%' }}>
          <p style={{ margin: 0 }}>
            Usuario: <strong>{resetUsuario?.email}</strong>
          </p>
          <p style={{ margin: 0, opacity: 0.75 }}>
            Al guardar, se cerrarán todas las sesiones del usuario. Comparte la
            contraseña temporal por un canal seguro.
          </p>

          <Form<ResetForm>
            form={resetForm}
            layout="vertical"
            requiredMark={false}
            onFinish={(valores) =>
              resetUsuario &&
              mutacionPassword.mutate({
                id: resetUsuario.id,
                password: valores.nuevaPassword,
              })
            }
          >
            <Form.Item
              name="nuevaPassword"
              label="Nueva contraseña temporal"
              rules={reglasPassword}
            >
              <Input.Password autoComplete="new-password" />
            </Form.Item>
            <Form.Item
              name="confirmacion"
              label="Confirmar contraseña"
              dependencies={['nuevaPassword']}
              rules={[
                { required: true, message: 'Confirma la contraseña' },
                ({ getFieldValue }) => ({
                  validator(_, value) {
                    if (!value || getFieldValue('nuevaPassword') === value) {
                      return Promise.resolve();
                    }
                    return Promise.reject(new Error('Las contraseñas no coinciden'));
                  },
                }),
              ]}
            >
              <Input.Password autoComplete="new-password" />
            </Form.Item>
          </Form>

          <div style={{ borderTop: '1px solid rgba(0,0,0,0.08)', paddingTop: 12 }}>
            <p style={{ marginTop: 0 }}>
              También puedes generar un enlace de recuperación de un solo uso.
            </p>
            <Button
              icon={<LinkOutlined />}
              loading={mutacionReset.isPending}
              onClick={() => resetUsuario && mutacionReset.mutate(resetUsuario.id)}
            >
              Generar enlace de recuperación
            </Button>
            {resetLink && (
              <Space direction="vertical" size={8} style={{ width: '100%', marginTop: 12 }}>
                <Input value={resetLink.url} readOnly />
                <Button
                  icon={<CopyOutlined />}
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(resetLink.url);
                      message.success('Enlace copiado');
                    } catch {
                      message.error('No fue posible copiar; selecciona el enlace manualmente');
                    }
                  }}
                >
                  Copiar enlace
                </Button>
                <span style={{ fontSize: 12, opacity: 0.7 }}>
                  Expira en {resetLink.expiraMinutos} minutos: {formatearFecha(resetLink.expiresAt)}
                </span>
              </Space>
            )}
          </div>
        </Space>
      </Modal>

      <Modal
        open={creando}
        title="Nuevo usuario"
        okText="Crear"
        cancelText="Cancelar"
        confirmLoading={mutacionCrear.isPending}
        onCancel={() => setCreando(false)}
        onOk={() => form.submit()}
        destroyOnHidden
      >
        <Form<CrearUsuarioPayload>
          form={form}
          layout="vertical"
          requiredMark={false}
          onFinish={(values) => mutacionCrear.mutate(values)}
        >
          <Form.Item
            name="email"
            label="Email"
            rules={[
              { required: true, message: 'El email es obligatorio' },
              { type: 'email', message: 'Email inválido' },
            ]}
          >
            <Input placeholder="nombre@empresa.com" />
          </Form.Item>
          <Form.Item
            name="nombre"
            label="Nombre"
            rules={[{ required: true, message: 'El nombre es obligatorio' }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="password"
            label="Contraseña temporal"
            rules={reglasPassword}
          >
            <Input.Password autoComplete="new-password" />
          </Form.Item>
          <Form.Item name="rol" label="Rol" rules={[{ required: true, message: 'Elige un rol' }]}>
            <Select options={opcionesRol} placeholder="Selecciona un rol" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
