import { useState } from 'react';
import {
  App,
  Avatar,
  Button,
  Card,
  Checkbox,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Tabs,
  Tag,
  Typography,
  Upload,
} from 'antd';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { CameraOutlined, DeleteOutlined, EditOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

import { ApiError } from '../../shared/api/client';
import { etiquetaRol } from '../admin/roles';
import { useAuth } from '../auth/useAuth';
import { usePoliticaPassword } from '../auth/usePoliticaPassword';
import { useGuardarPreferencias, usePreferencias } from '../notificaciones/queries';
import {
  actualizarPerfil,
  cambiarPassword,
  quitarAvatar,
  subirAvatar,
  type PerfilPayload,
} from '../usuarios/api';
import { useAvatarUrl } from '../usuarios/useAvatar';
import { SesionesPerfil } from './SesionesPerfil';

const { Title, Paragraph, Text } = Typography;

function iniciales(nombre: string): string {
  return nombre
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase())
    .join('');
}

function AlertasPerfil() {
  const { data } = usePreferencias();
  const guardar = useGuardarPreferencias();
  const { message } = App.useApp();
  const [dias, setDias] = useState<number[]>([5, 3, 1]);
  const [alcance, setAlcance] = useState('ambas');

  // Las preferencias guardadas llenan el formulario cuando llegan.
  const [cargadas, setCargadas] = useState(data);
  if (cargadas !== data) {
    setCargadas(data);
    if (data) {
      setDias(data.diasAntes);
      setAlcance(data.alcance);
    }
  }

  const onGuardar = async () => {
    try {
      await guardar.mutateAsync({ diasAntes: dias, alcance });
      message.success('Alertas actualizadas');
    } catch (error) {
      message.error(error instanceof ApiError ? error.message : 'No fue posible guardar');
    }
  };

  return (
    <Card className="panel">
      <Paragraph type="secondary">
        Recibirás un aviso en la campana cuando un proceso que sigues o en el que participas
        esté por cerrar.
      </Paragraph>
      <div className="alert-field">
        <Text strong>Avisarme</Text>
        <Checkbox.Group
          value={dias}
          onChange={(valores) => setDias(valores as number[])}
          options={[
            { label: '7 días', value: 7 },
            { label: '5 días', value: 5 },
            { label: '3 días', value: 3 },
            { label: '1 día', value: 1 },
          ]}
        />
      </div>
      <div className="alert-field">
        <Text strong>Alcance</Text>
        <Select
          aria-label="Alcance de las alertas"
          value={alcance}
          onChange={setAlcance}
          style={{ width: 260 }}
          options={[
            { value: 'ambas', label: 'Seguidas y participadas' },
            { value: 'seguidas', label: 'Solo seguidas' },
            { value: 'participadas', label: 'Solo participadas' },
          ]}
        />
      </div>
      <Button type="primary" loading={guardar.isPending} onClick={onGuardar}>
        Guardar alertas
      </Button>
    </Card>
  );
}

function SeguridadPerfil() {
  const { reglas } = usePoliticaPassword();
  const { cerrarSesion } = useAuth();
  const { message } = App.useApp();
  const navigate = useNavigate();
  const [guardando, setGuardando] = useState(false);

  const onFinish = async (valores: {
    passwordActual: string;
    passwordNueva: string;
  }) => {
    setGuardando(true);
    try {
      await cambiarPassword(valores.passwordActual, valores.passwordNueva);
      message.success('Contraseña actualizada. Inicia sesión de nuevo.');
      await cerrarSesion();
      navigate('/login', { replace: true });
    } catch (error) {
      message.error(error instanceof ApiError ? error.message : 'No fue posible cambiar');
    } finally {
      setGuardando(false);
    }
  };

  return (
    <Card className="panel">
      <Form layout="vertical" onFinish={onFinish} requiredMark={false}>
        <Form.Item
          name="passwordActual"
          label="Contraseña actual"
          rules={[{ required: true, message: 'Ingresa tu contraseña actual' }]}
        >
          <Input.Password autoComplete="current-password" />
        </Form.Item>
        <Form.Item
          name="passwordNueva"
          label="Nueva contraseña"
          rules={reglas}
        >
          <Input.Password autoComplete="new-password" />
        </Form.Item>
        <Button type="primary" htmlType="submit" loading={guardando}>
          Cambiar contraseña
        </Button>
      </Form>
      <SesionesPerfil />
      <div className="session-zone">
        <div>
          <Text strong>Sesión</Text>
          <Paragraph type="secondary" style={{ margin: 0 }}>
            Cierra la sesión en este dispositivo.
          </Paragraph>
        </div>
        <Button danger onClick={() => void cerrarSesion().then(() => navigate('/login'))}>
          Cerrar sesión
        </Button>
      </div>
    </Card>
  );
}

export function PerfilPage() {
  const { usuario, actualizarUsuario } = useAuth();
  const { message } = App.useApp();
  const queryClient = useQueryClient();
  const [editarAbierto, setEditarAbierto] = useState(false);
  const [form] = Form.useForm<PerfilPayload>();
  const avatarUrl = useAvatarUrl(Boolean(usuario?.tieneAvatar));

  const guardarPerfil = useMutation({
    mutationFn: actualizarPerfil,
    onSuccess: (actualizado) => {
      actualizarUsuario(actualizado);
      setEditarAbierto(false);
      message.success('Perfil actualizado');
    },
    onError: (error) =>
      message.error(error instanceof ApiError ? error.message : 'No fue posible guardar'),
  });

  const subirFoto = useMutation({
    mutationFn: subirAvatar,
    onSuccess: (actualizado) => {
      actualizarUsuario(actualizado);
      queryClient.invalidateQueries({ queryKey: ['avatar'] });
      message.success('Foto actualizada');
    },
    onError: (error) =>
      message.error(error instanceof ApiError ? error.message : 'No fue posible subir la foto'),
  });

  const borrarFoto = useMutation({
    mutationFn: quitarAvatar,
    onSuccess: () => {
      if (usuario) actualizarUsuario({ ...usuario, tieneAvatar: false });
      queryClient.invalidateQueries({ queryKey: ['avatar'] });
      message.success('Foto eliminada');
    },
    onError: (error) =>
      message.error(error instanceof ApiError ? error.message : 'No fue posible quitar la foto'),
  });

  if (!usuario) return null;
  const rol = etiquetaRol(usuario.rol);

  const abrirEdicion = () => {
    form.setFieldsValue({
      nombre: usuario.nombre,
      cargo: usuario.cargo ?? '',
      telefono: usuario.telefono ?? '',
      bio: usuario.bio ?? '',
    });
    setEditarAbierto(true);
  };

  return (
    <div className="page">
      <Card className="panel profile-card" styles={{ body: { padding: 0 } }}>
        <div className="profile-cover" />
        <div className="profile-header">
          <div className="profile-avatar">
            <Avatar
              size={104}
              src={avatarUrl ?? undefined}
              className="profile-avatar__img"
            >
              {iniciales(usuario.nombre)}
            </Avatar>
            <div className="profile-avatar-actions" data-testid="avatar-actions">
              <Upload
                showUploadList={false}
                accept="image/jpeg,image/png,image/webp"
                beforeUpload={(archivo) => {
                  void subirFoto.mutateAsync(archivo as File);
                  return false;
                }}
              >
                <Button size="small" icon={<CameraOutlined />} loading={subirFoto.isPending}>
                  Foto
                </Button>
              </Upload>
              {usuario.tieneAvatar && (
                <Button
                  size="small"
                  danger
                  icon={<DeleteOutlined />}
                  loading={borrarFoto.isPending}
                  onClick={() => borrarFoto.mutate()}
                />
              )}
            </div>
          </div>

          <div className="profile-info">
            <Title level={2} className="profile-name">
              {usuario.nombre}
            </Title>
            <Space size={8} wrap>
              <Tag color={rol.color}>{rol.label}</Tag>
              {usuario.cargo && <Text strong>{usuario.cargo}</Text>}
            </Space>
            <Paragraph data-testid="profile-bio" className="profile-bio" type={usuario.bio ? undefined : 'secondary'}>
              {usuario.bio || 'Sin biografía todavía.'}
            </Paragraph>
            <Space split={<span>·</span>} wrap className="profile-meta">
              <Text type="secondary">{usuario.email}</Text>
              {usuario.telefono && <Text type="secondary">{usuario.telefono}</Text>}
              {usuario.createdAt && (
                <Text type="secondary">
                  Miembro desde {new Date(usuario.createdAt).toLocaleDateString('es-CO')}
                </Text>
              )}
            </Space>
          </div>

          <Button icon={<EditOutlined />} onClick={abrirEdicion}>
            Editar perfil
          </Button>
        </div>
      </Card>

      <Tabs
        className="profile-tabs"
        items={[
          { key: 'alertas', label: 'Alertas de cierre', children: <AlertasPerfil /> },
          { key: 'seguridad', label: 'Seguridad', children: <SeguridadPerfil /> },
        ]}
      />

      <Modal
        open={editarAbierto}
        title="Editar perfil"
        okText="Guardar"
        cancelText="Cancelar"
        confirmLoading={guardarPerfil.isPending}
        onCancel={() => setEditarAbierto(false)}
        onOk={() => form.submit()}
        destroyOnHidden
      >
        <Form<PerfilPayload>
          form={form}
          layout="vertical"
          requiredMark={false}
          onFinish={(valores) => guardarPerfil.mutate(valores)}
        >
          <Form.Item
            name="nombre"
            label="Nombre"
            rules={[{ required: true, message: 'El nombre es obligatorio' }]}
          >
            <Input />
          </Form.Item>
          <Form.Item name="cargo" label="Cargo">
            <Input placeholder="Ej: Gerente de Tecnología" maxLength={120} />
          </Form.Item>
          <Form.Item name="telefono" label="Teléfono">
            <Input placeholder="Ej: +57 300 123 4567" maxLength={40} />
          </Form.Item>
          <Form.Item name="bio" label="Biografía">
            <Input.TextArea
              rows={4}
              maxLength={500}
              showCount
              placeholder="Cuéntanos brevemente a qué te dedicas"
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
