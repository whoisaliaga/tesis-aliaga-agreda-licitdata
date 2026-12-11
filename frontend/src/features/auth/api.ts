import { API_BASE, ApiError, apiPost } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type Usuario = components['schemas']['UsuarioOut'];
export type Sesion = components['schemas']['SesionOut'];

/** La contraseña fue correcta; el backend pide el código TOTP. */
export interface MfaRequired {
  mfaRequired: true;
  challenge: string;
}

let refrescoEnCurso: Promise<Sesion> | null = null;

export function loginRequest(email: string, password: string): Promise<Sesion | MfaRequired> {
  return apiPost<Sesion | MfaRequired>('/api/v1/auth/login', { email, password });
}

export function mfaLoginRequest(challenge: string, codigo: string): Promise<Sesion> {
  return apiPost<Sesion>('/api/v1/auth/mfa/login', { challenge, codigo });
}

async function ejecutarRefresh(): Promise<Sesion> {
  const response = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
    method: 'POST',
    headers: { Accept: 'application/json' },
    credentials: 'include',
  });
  if (!response.ok) {
    throw new ApiError(401, 'unauthorized', 'Sesión expirada');
  }
  return (await response.json()) as Sesion;
}

/**
 * Single-flight: dos montajes simultáneos (StrictMode, varias pestañas lógicas)
 * no pueden rotar el mismo refresh token o el backend lo interpretaría como robo.
 */
export function refreshSession(): Promise<Sesion> {
  if (!refrescoEnCurso) {
    refrescoEnCurso = ejecutarRefresh().finally(() => {
      refrescoEnCurso = null;
    });
  }
  return refrescoEnCurso;
}

export function logoutRequest(): Promise<void> {
  return apiPost<void>('/api/v1/auth/logout');
}

export function resetPassword(token: string, nuevaPassword: string): Promise<{ reset: boolean }> {
  return apiPost<{ reset: boolean }>('/api/v1/auth/reset-password', {
    token,
    nuevaPassword,
  });
}
