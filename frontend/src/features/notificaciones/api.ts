import { apiGet, apiPost, apiPut } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type Notificacion = components['schemas']['NotificacionOut'];
export type PaginaNotificaciones = components['schemas']['NotificacionesOut'];
export type Preferencia = components['schemas']['PreferenciaOut'];

export function listarNotificaciones(
  page = 1,
  pageSize = 20,
): Promise<PaginaNotificaciones> {
  return apiGet<PaginaNotificaciones>(
    `/api/v1/notificaciones?page=${page}&pageSize=${pageSize}`,
  );
}

export function contarNoLeidas(): Promise<{ noLeidas: number }> {
  return apiGet<{ noLeidas: number }>('/api/v1/notificaciones/no-leidas/count');
}

export function marcarLeida(id: number): Promise<void> {
  return apiPost<void>(`/api/v1/notificaciones/${id}/leer`);
}

export function marcarTodas(): Promise<{ actualizadas: number }> {
  return apiPost<{ actualizadas: number }>('/api/v1/notificaciones/leer-todas');
}

export function obtenerPreferencia(): Promise<Preferencia> {
  return apiGet<Preferencia>('/api/v1/notificaciones/preferencias');
}

export function guardarPreferencia(
  diasAntes: number[],
  alcance: string,
): Promise<Preferencia> {
  return apiPut<Preferencia>('/api/v1/notificaciones/preferencias', {
    diasAntes,
    alcance,
    canal: 'in-app',
  });
}
