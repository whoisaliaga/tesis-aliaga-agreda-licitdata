// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

import { AuthContext, type AuthContextValue } from '../../features/auth/authContext';
import type { Usuario } from '../../features/auth/api';
import { ProtectedRoute } from './ProtectedRoute';
import { RoleRoute } from './RoleRoute';

afterEach(cleanup);

function usuario(rol: string): Usuario {
  return {
    id: '5a3a2c1e-0000-4000-8000-000000000001',
    email: `${rol}@licitdata.test`,
    nombre: `Usuario ${rol}`,
    rol,
    activo: true,
    tieneAvatar: false,
  };
}

function contexto(valor: Usuario | null): AuthContextValue {
  return {
    usuario: valor,
    cargando: false,
    iniciarSesion: vi.fn().mockResolvedValue(null),
    iniciarMfa: vi.fn(),
    cerrarSesion: vi.fn(),
    actualizarUsuario: vi.fn(),
  };
}

function renderRuta(inicial: string, valor: Usuario | null, elemento = <ProtectedRoute />) {
  return render(
    <AuthContext.Provider value={contexto(valor)}>
      <MemoryRouter initialEntries={[inicial]}>
        <Routes>
          <Route path="/login" element={<div>Pantalla de login</div>} />
          <Route path="/licitaciones" element={<div>Listado de licitaciones</div>} />
          <Route element={elemento}>
            <Route path="/privado" element={<div>Contenido privado</div>} />
          </Route>
          <Route element={<RoleRoute roles={['admin', 'superadmin']} />}>
            <Route path="/admin" element={<div>Contenido admin</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe('ProtectedRoute', () => {
  it('redirige al login cuando no hay sesión', () => {
    renderRuta('/privado', null);

    expect(screen.getByText('Pantalla de login')).toBeTruthy();
    expect(screen.queryByText('Contenido privado')).toBeNull();
  });

  it('muestra el contenido cuando hay sesión', () => {
    renderRuta('/privado', usuario('analista'));

    expect(screen.getByText('Contenido privado')).toBeTruthy();
  });
});

describe('RoleRoute', () => {
  it('redirige a licitaciones si el rol no está permitido', () => {
    renderRuta('/admin', usuario('analista'));

    expect(screen.getByText('Listado de licitaciones')).toBeTruthy();
    expect(screen.queryByText('Contenido admin')).toBeNull();
  });

  it('permite el acceso a un administrador', () => {
    renderRuta('/admin', usuario('admin'));

    expect(screen.getByText('Contenido admin')).toBeTruthy();
  });

  it('redirige a licitaciones si no hay sesión', () => {
    renderRuta('/admin', null);

    expect(screen.getByText('Listado de licitaciones')).toBeTruthy();
  });
});
