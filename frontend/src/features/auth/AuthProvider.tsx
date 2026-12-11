import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import {
  setAccessToken,
  setRefreshHandler,
  setSessionExpiredHandler,
} from '../../shared/api/client';
import type { Usuario } from './api';
import { loginRequest, logoutRequest, mfaLoginRequest, refreshSession } from './api';
import { AuthContext } from './authContext';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [cargando, setCargando] = useState(true);
  const queryClient = useQueryClient();

  const limpiar = useCallback(() => {
    setAccessToken(null);
    setUsuario(null);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    setRefreshHandler(async () => {
      try {
        const sesion = await refreshSession();
        setAccessToken(sesion.accessToken);
        setUsuario(sesion.usuario);
        return sesion.accessToken;
      } catch {
        limpiar();
        return null;
      }
    });
    setSessionExpiredHandler(limpiar);
    return () => {
      setRefreshHandler(null);
      setSessionExpiredHandler(null);
    };
  }, [limpiar]);

  useEffect(() => {
    let activo = true;
    (async () => {
      try {
        const sesion = await refreshSession();
        if (!activo) return;
        setAccessToken(sesion.accessToken);
        setUsuario(sesion.usuario);
      } catch {
        if (activo) limpiar();
      } finally {
        if (activo) setCargando(false);
      }
    })();
    return () => {
      activo = false;
    };
  }, [limpiar]);

  const iniciarSesion = useCallback(async (email: string, password: string) => {
    const resultado = await loginRequest(email, password);
    if ('mfaRequired' in resultado) {
      return resultado;
    }
    setAccessToken(resultado.accessToken);
    setUsuario(resultado.usuario);
    return null;
  }, []);

  const iniciarMfa = useCallback(async (challenge: string, codigo: string) => {
    const sesion = await mfaLoginRequest(challenge, codigo);
    setAccessToken(sesion.accessToken);
    setUsuario(sesion.usuario);
  }, []);

  const cerrarSesion = useCallback(async () => {
    try {
      await logoutRequest();
    } catch {
      /* el logout local debe ocurrir igual */
    }
    limpiar();
  }, [limpiar]);

  const actualizarUsuario = useCallback((actualizado: Usuario) => {
    setUsuario(actualizado);
  }, []);

  // El valor del contexto se reutiliza: reconstruirlo en cada render
  // re-renderiza todos los consumidores (el shell entero).
  const valor = useMemo(
    () => ({
      usuario,
      cargando,
      iniciarSesion,
      iniciarMfa,
      cerrarSesion,
      actualizarUsuario,
    }),
    [usuario, cargando, iniciarSesion, iniciarMfa, cerrarSesion, actualizarUsuario],
  );

  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>;
}
