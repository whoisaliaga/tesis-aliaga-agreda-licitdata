import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react';
import {
  BarChartOutlined,
  BellOutlined,
  HomeOutlined,
  MenuOutlined,
  MoonOutlined,
  ProfileOutlined,
  SearchOutlined,
  SunOutlined,
  DatabaseOutlined,
  DownOutlined,
  FileSearchOutlined,
  HistoryOutlined,
  LogoutOutlined,
  AimOutlined,
  RobotOutlined,
  SyncOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { Avatar, Button, Dropdown, Layout, Menu, Space, Tooltip, Typography } from 'antd';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '../features/auth/useAuth';
import { NotificationBell } from '../features/notificaciones/NotificationBell';
import { useAvatarUrl } from '../features/usuarios/useAvatar';
import { esAdministrador, etiquetaRol } from '../features/admin/roles';
import { brand } from '../shared/brand';
import { listarLicitaciones, filtrosIniciales } from '../features/licitaciones/api';
import type { Comando } from '../shared/ui/CommandPalette';

// La paleta es un modal que casi nunca se abre: se descarga al primer uso.
const cargarPaleta = () => import('../shared/ui/CommandPalette');
const CommandPalette = lazy(() => cargarPaleta().then((m) => ({ default: m.CommandPalette })));
// Fuera de la carga inicial, pero pedida en cuanto el shell se evalúa y montada
// cerrada: si se montara al abrirla, las primeras teclas se perderían.
void cargarPaleta();
import { useTheme } from '../shared/theme/themeContext';

const { Sider, Header, Content, Footer } = Layout;
const { Text } = Typography;

function iniciales(nombre: string): string {
  return nombre
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase())
    .join('');
}

export function AppLayout() {
  const { usuario, cerrarSesion } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { mode, toggle } = useTheme();
  const [movil, setMovil] = useState(false);
  const [paletaAbierta, setPaletaAbierta] = useState(false);

  const menuItems = [
    { key: '/', icon: <HomeOutlined />, label: 'Inicio' },
    { key: '/licitaciones', icon: <FileSearchOutlined />, label: 'Licitaciones' },
    { key: '/analisis', icon: <BarChartOutlined />, label: 'Análisis' },
    { key: '/catalogos', icon: <DatabaseOutlined />, label: 'Catálogos' },
    ...(esAdministrador(usuario?.rol)
      ? [
          { key: '/admin/usuarios', icon: <TeamOutlined />, label: 'Usuarios' },
          { key: '/admin/logs', icon: <HistoryOutlined />, label: 'Auditoría' },
          { key: '/admin/actividad', icon: <ProfileOutlined />, label: 'Actividad' },
          { key: '/admin/sincronizacion', icon: <SyncOutlined />, label: 'Sincronización' },
          { key: '/admin/config-ia', icon: <RobotOutlined />, label: 'Configuración IA' },
          { key: '/admin/vigilancia', icon: <AimOutlined />, label: 'Criterios de vigilancia' },
        ]
      : []),
  ];
  const itemActivo = menuItems.find((item) =>
    item.key === '/' ? location.pathname === '/' : location.pathname.startsWith(item.key),
  );
  const selected = itemActivo?.key;
  const rol = usuario ? etiquetaRol(usuario.rol) : null;
  const avatarUrl = useAvatarUrl(Boolean(usuario?.tieneAvatar));

  useEffect(() => {
    const onKey = (evento: KeyboardEvent) => {
      if ((evento.metaKey || evento.ctrlKey) && evento.key.toLowerCase() === 'k') {
        evento.preventDefault();
        setPaletaAbierta((abierta) => !abierta);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const comandos = useMemo<Comando[]>(
    () => [
      ...menuItems.map((item) => ({
        key: item.key,
        label: item.label,
        icon: item.icon,
        run: () => navigate(item.key),
      })),
      { key: '/notificaciones', label: 'Notificaciones', icon: <BellOutlined />, run: () => navigate('/notificaciones') },
      { key: '/perfil', label: 'Mi perfil', icon: <UserOutlined />, run: () => navigate('/perfil') },
      {
        key: 'tema',
        label: mode === 'dark' ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro',
        icon: mode === 'dark' ? <SunOutlined /> : <MoonOutlined />,
        run: toggle,
      },
    ],
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [usuario?.rol, mode],
  );
  const titulosExtra: Record<string, string> = {
    '/perfil': 'Mi perfil',
    '/notificaciones': 'Notificaciones',
  };
  const enAdmin = location.pathname.startsWith('/admin');
  const titulo =
    (enAdmin && itemActivo ? `Administración / ${itemActivo.label}` : itemActivo?.label) ??
    Object.entries(titulosExtra).find(([ruta]) => location.pathname.startsWith(ruta))?.[1] ??
    brand.productName;

  const onMenuUsuario = async ({ key }: { key: string }) => {
    if (key === 'perfil') {
      navigate('/perfil');
      return;
    }
    if (key === 'logout') {
      await cerrarSesion();
      navigate('/login', { replace: true });
    }
  };

  const buscarLicitaciones = useCallback(
    async (texto: string): Promise<Comando[]> => {
      const pagina = await listarLicitaciones({
        ...filtrosIniciales,
        soloAbiertas: false,
        search: texto,
        page: 1,
        pageSize: 5,
      });
      return pagina.items.map((item) => ({
        key: `lic-${item.id}`,
        label: item.nombre,
        hint: item.codigoExterno,
        run: () => navigate(`/licitaciones?search=${encodeURIComponent(item.codigoExterno)}`),
      }));
    },
    [navigate],
  );

  return (
    <Layout className="app-shell">
      <Sider
        breakpoint="lg"
        collapsedWidth="0"
        trigger={null}
        collapsed={movil}
        onBreakpoint={setMovil}
        width={248}
        className="app-sider"
      >
        <div className="brand-block">
          <div className="brand-block__product">
            <span className="brand-block__name">{brand.productName}</span>
            <span className="brand-block__subtitle">{brand.productSubtitle}</span>
          </div>
        </div>
        <Menu
          mode="inline"
          selectedKeys={selected ? [selected] : []}
          items={[
            { type: 'group', label: 'Trabajo', children: menuItems.filter((i) => !i.key.startsWith('/admin')) },
            ...(menuItems.some((i) => i.key.startsWith('/admin'))
              ? [{ type: 'group' as const, label: 'Administración', children: menuItems.filter((i) => i.key.startsWith('/admin')) }]
              : []),
          ]}
          onClick={({ key }) => {
            navigate(key);
            if (movil) setMovil(true);
          }}
          className="app-menu"
        />
        <div className="sider-footer">
<Text className="sider-footer__text">SECOP II · Colombia</Text>
        </div>
      </Sider>

      <Layout>
        <Header className="app-header">
          <Space size={12} align="center">
            <Button
              type="text"
              className="app-header__burger"
              aria-label="Abrir menú"
              icon={<MenuOutlined />}
              onClick={() => setMovil((valor) => !valor)}
            />
            <span className="app-header__title" data-testid="page-title">{titulo}</span>
          </Space>

          <button type="button" className="cmdk-trigger" data-testid="cmdk-trigger" onClick={() => setPaletaAbierta(true)}>
            <SearchOutlined />
            <span>Buscar o ir a…</span>
            <kbd>⌘K</kbd>
          </button>

          <Space size={8} align="center">
            <Tooltip title={mode === 'dark' ? 'Tema claro' : 'Tema oscuro'}>
              <Button
                type="text"
                aria-label="Cambiar tema"
                data-testid="theme-toggle"
                icon={mode === 'dark' ? <SunOutlined /> : <MoonOutlined />}
                onClick={toggle}
              />
            </Tooltip>
            <NotificationBell />
            {usuario && (
            <Dropdown
              trigger={['click']}
              menu={{
                onClick: onMenuUsuario,
                items: [
                  { key: 'perfil', icon: <UserOutlined />, label: 'Mi perfil' },
                  { type: 'divider' },
                  {
                    key: 'logout',
                    icon: <LogoutOutlined />,
                    label: 'Cerrar sesión',
                    danger: true,
                  },
                ],
              }}
            >
              <button type="button" className="user-chip" data-testid="user-menu">
                <Avatar
                  size={30}
                  className="user-chip__avatar"
                  src={avatarUrl ?? undefined}
                >
                  {iniciales(usuario.nombre)}
                </Avatar>
                <span className="user-chip__meta">
                  <span className="user-chip__name">{usuario.nombre}</span>
                  <span className="user-chip__rol">{rol?.label}</span>
                </span>
                <DownOutlined className="user-chip__caret" />
              </button>
            </Dropdown>
            )}
          </Space>
        </Header>

        <Content className="app-content">
          <Outlet />
        </Content>

        <Footer className="app-footer">
          <span>
            {brand.productName} — {brand.productSubtitle}
          </span>
        </Footer>
      </Layout>

      <Suspense fallback={null}>
        <CommandPalette
          open={paletaAbierta}
          onClose={() => setPaletaAbierta(false)}
          comandos={comandos}
          onBuscar={(texto) => navigate(`/licitaciones?search=${encodeURIComponent(texto)}`)}
          buscarRemoto={buscarLicitaciones}
        />
      </Suspense>
    </Layout>
  );
}
