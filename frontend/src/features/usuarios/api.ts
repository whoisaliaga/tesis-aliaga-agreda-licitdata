import { apiBlob, apiDelete, apiPatch, apiPost, apiUpload } from '../../shared/api/client';
import type { Usuario } from '../auth/api';

export interface PerfilPayload {
  nombre: string;
  cargo?: string;
  telefono?: string;
  bio?: string;
}

export function actualizarPerfil(datos: PerfilPayload): Promise<Usuario> {
  return apiPatch<Usuario>('/api/v1/usuarios/me', datos);
}

export function cambiarPassword(passwordActual: string, passwordNueva: string): Promise<void> {
  return apiPost<void>('/api/v1/usuarios/me/password', {
    passwordActual,
    passwordNueva,
  });
}

export function subirAvatar(archivo: File): Promise<Usuario> {
  const datos = new FormData();
  datos.append('archivo', archivo);
  return apiUpload<Usuario>('/api/v1/usuarios/me/avatar', datos);
}

export function quitarAvatar(): Promise<void> {
  return apiDelete<void>('/api/v1/usuarios/me/avatar');
}

export function obtenerAvatar(): Promise<Blob> {
  return apiBlob('/api/v1/usuarios/me/avatar');
}
