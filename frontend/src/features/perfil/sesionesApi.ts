import { apiDelete, apiGet, apiPost } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type SesionActiva = components['schemas']['SesionActivaOut'];

export function listarSesiones(): Promise<SesionActiva[]> {
  return apiGet<SesionActiva[]>('/api/v1/auth/sesiones');
}

export function revocarSesion(id: string): Promise<void> {
  return apiDelete<void>(`/api/v1/auth/sesiones/${id}`);
}

export function revocarOtrasSesiones(): Promise<{ cerradas: number }> {
  return apiPost<{ cerradas: number }>('/api/v1/auth/sesiones/revocar-otras');
}

/** Resumen legible de un user agent: navegador y sistema, sin versiones. */
export function describirDispositivo(userAgent?: string | null): string {
  if (!userAgent) return 'Dispositivo desconocido';
  const navegador = /Edg\//.test(userAgent)
    ? 'Edge'
    : /Firefox\//.test(userAgent)
      ? 'Firefox'
      : /Chrome\//.test(userAgent)
        ? 'Chrome'
        : /Safari\//.test(userAgent)
          ? 'Safari'
          : 'Navegador';
  const sistema = /Android/.test(userAgent)
    ? 'Android'
    : /iPhone|iPad/.test(userAgent)
      ? 'iOS'
      : /Windows/.test(userAgent)
        ? 'Windows'
        : /Mac OS X/.test(userAgent)
          ? 'macOS'
          : /Linux/.test(userAgent)
            ? 'Linux'
            : 'otro sistema';
  return `${navegador} en ${sistema}`;
}
