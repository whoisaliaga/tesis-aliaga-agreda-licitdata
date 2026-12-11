import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { Spin } from 'antd';

import { LoginPage } from '../features/auth/LoginPage';
import { ProtectedRoute } from '../shared/auth/ProtectedRoute';
import { RoleRoute } from '../shared/auth/RoleRoute';

// El shell (menú, cabecera, paleta) solo hace falta con sesión: el login no lo descarga.
const AppLayout = lazy(() => import('./AppLayout').then((m) => ({ default: m.AppLayout })));
const ResetPasswordPage = lazy(() => import('../features/auth/ResetPasswordPage').then((m) => ({ default: m.ResetPasswordPage })));
const InicioPage = lazy(() => import('../features/inicio/InicioPage').then((m) => ({ default: m.InicioPage })));
const CatalogosPage = lazy(() => import('../features/catalogos/CatalogosPage').then((m) => ({ default: m.CatalogosPage })));
const LicitacionesPage = lazy(() => import('../features/licitaciones/LicitacionesPage').then((m) => ({ default: m.LicitacionesPage })));
const CriteriosVigilanciaPage = lazy(() => import('../features/admin/CriteriosVigilanciaPage').then((m) => ({ default: m.CriteriosVigilanciaPage })));
const ConfiguracionIaPage = lazy(() => import('../features/admin/ConfiguracionIaPage').then((m) => ({ default: m.ConfiguracionIaPage })));
const LogsPage = lazy(() => import('../features/admin/LogsPage').then((m) => ({ default: m.LogsPage })));
const ActividadPage = lazy(() => import('../features/admin/ActividadPage').then((m) => ({ default: m.ActividadPage })));
const AnalisisPage = lazy(() => import('../features/analisis/AnalisisPage').then((m) => ({ default: m.AnalisisPage })));
const NotificacionesPage = lazy(() => import('../features/notificaciones/NotificacionesPage').then((m) => ({ default: m.NotificacionesPage })));
const PerfilPage = lazy(() => import('../features/perfil/PerfilPage').then((m) => ({ default: m.PerfilPage })));
const SincronizacionPage = lazy(() => import('../features/admin/SincronizacionPage').then((m) => ({ default: m.SincronizacionPage })));
const UsuariosPage = lazy(() => import('../features/admin/UsuariosPage').then((m) => ({ default: m.UsuariosPage })));

export function AppRoutes() {
  return (
    <Suspense fallback={<div className="route-loading"><Spin size="large" /></div>}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />

        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/" element={<InicioPage />} />
            <Route path="/licitaciones" element={<LicitacionesPage />} />
            <Route path="/catalogos" element={<CatalogosPage />} />
            <Route path="/notificaciones" element={<NotificacionesPage />} />
            <Route path="/analisis" element={<AnalisisPage />} />
            <Route path="/perfil" element={<PerfilPage />} />
            <Route element={<RoleRoute roles={['admin', 'superadmin']} />}>
              <Route path="/admin/usuarios" element={<UsuariosPage />} />
              <Route path="/admin/logs" element={<LogsPage />} />
              <Route path="/admin/actividad" element={<ActividadPage />} />
              <Route path="/admin/sincronizacion" element={<SincronizacionPage />} />
              <Route path="/admin/config-ia" element={<ConfiguracionIaPage />} />
              <Route path="/admin/vigilancia" element={<CriteriosVigilanciaPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
  );
}
