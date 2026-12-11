import { Navigate, Outlet } from 'react-router-dom';

import { useAuth } from '../../features/auth/useAuth';

export function RoleRoute({ roles }: { roles: string[] }) {
  const { usuario } = useAuth();
  const permitido = usuario ? roles.includes(usuario.rol) : false;

  if (!permitido) return <Navigate to="/licitaciones" replace />;
  return <Outlet />;
}
