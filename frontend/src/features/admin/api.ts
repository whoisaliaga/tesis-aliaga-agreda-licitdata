import { apiGet, apiPatch, apiPost } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type UsuarioAdmin = components['schemas']['UsuarioOut'];
export type UsuariosPagina = components['schemas']['UsuariosPaginaOut'];
export type EventosPagina = components['schemas']['EventosPaginaOut'];
export type EventoAuth = components['schemas']['EventoOut'];

export interface CrearUsuarioPayload {
  email: string;
  nombre: string;
  password: string;
  rol: string;
}

export function listarUsuarios(
  search: string,
  page: number,
  pageSize: number,
): Promise<UsuariosPagina> {
  const params = new URLSearchParams({
    page: String(page),
    pageSize: String(pageSize),
  });
  if (search.trim()) params.set('search', search.trim());
  return apiGet<UsuariosPagina>(`/api/v1/admin/usuarios?${params.toString()}`);
}

export function crearUsuario(payload: CrearUsuarioPayload): Promise<UsuarioAdmin> {
  return apiPost<UsuarioAdmin>('/api/v1/admin/usuarios', payload);
}

export function cambiarEstado(id: string, activo: boolean): Promise<UsuarioAdmin> {
  return apiPatch<UsuarioAdmin>(`/api/v1/admin/usuarios/${id}/estado`, { activo });
}

export function cambiarRol(id: string, rol: string): Promise<UsuarioAdmin> {
  return apiPatch<UsuarioAdmin>(`/api/v1/admin/usuarios/${id}/rol`, { rol });
}

export interface ResetLink {
  url: string;
  expiresAt: string;
  expiraMinutos: number;
}

export function restablecerPasswordAdmin(
  id: string,
  nuevaPassword: string,
): Promise<UsuarioAdmin> {
  return apiPost<UsuarioAdmin>(`/api/v1/admin/usuarios/${id}/password`, {
    nuevaPassword,
  });
}

export function crearResetLink(id: string): Promise<ResetLink> {
  return apiPost<ResetLink>(`/api/v1/admin/usuarios/${id}/reset-link`);
}

export function listarLogs(page: number, pageSize: number): Promise<EventosPagina> {
  const params = new URLSearchParams({
    page: String(page),
    pageSize: String(pageSize),
  });
  return apiGet<EventosPagina>(`/api/v1/admin/logs?${params.toString()}`);
}

export type Actividad = components['schemas']['ActividadOut'];
export type ActividadPagina = components['schemas']['ActividadPaginaOut'];

export interface FiltrosActividad {
  usuario?: string;
  accion?: string;
  desde?: string;
  hasta?: string;
}

export function listarActividad(
  filtros: FiltrosActividad,
  page: number,
  pageSize: number,
): Promise<ActividadPagina> {
  const params = new URLSearchParams({
    page: String(page),
    pageSize: String(pageSize),
  });
  if (filtros.usuario?.trim()) params.set('usuario', filtros.usuario.trim());
  if (filtros.accion) params.set('accion', filtros.accion);
  if (filtros.desde) params.set('desde', filtros.desde);
  if (filtros.hasta) params.set('hasta', filtros.hasta);
  return apiGet<ActividadPagina>(`/api/v1/admin/actividad?${params.toString()}`);
}

export function listarAcciones(): Promise<{ acciones: string[] }> {
  return apiGet<{ acciones: string[] }>('/api/v1/admin/actividad/acciones');
}

export type Sincronizacion =
  components['schemas']['SincronizacionOut'];
export type SincronizacionesPagina = components['schemas']['PaginaSincronizacionesOut'];

export function listarSincronizaciones(
  page: number,
  pageSize: number,
): Promise<SincronizacionesPagina> {
  return apiGet<SincronizacionesPagina>(
    `/api/v1/admin/sincronizacion?page=${page}&pageSize=${pageSize}`,
  );
}

export function iniciarSincronizacion(
  desde?: string,
  hasta?: string,
): Promise<Sincronizacion> {
  return apiPost<Sincronizacion>('/api/v1/admin/sincronizacion', { desde, hasta });
}
