import { apiDelete, apiGet, apiPost, apiPut } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type ConfiguracionIA = components['schemas']['ConfiguracionIAOut'];
export type ProveedorIA = components['schemas']['ProveedorIAOut'];

export interface GuardarConfiguracionIA {
  proveedor: string;
  modelo: string;
}

export function obtenerConfiguracionIA(): Promise<ConfiguracionIA> {
  return apiGet<ConfiguracionIA>('/api/v1/admin/configuracion-ia');
}

export function guardarConfiguracionIA(
  datos: GuardarConfiguracionIA,
): Promise<ConfiguracionIA> {
  return apiPut<ConfiguracionIA>('/api/v1/admin/configuracion-ia', datos);
}

export function probarConfiguracionIA(): Promise<{ ok: boolean; mensaje: string }> {
  return apiPost<{ ok: boolean; mensaje: string }>(
    '/api/v1/admin/configuracion-ia/probar',
  );
}

/** Validates the key against the provider and stores it encrypted (superadmin). */
export function guardarClaveIA(proveedor: string, apiKey: string): Promise<ConfiguracionIA> {
  return apiPut<ConfiguracionIA>(`/api/v1/admin/configuracion-ia/claves/${proveedor}`, {
    apiKey,
  });
}

export function borrarClaveIA(proveedor: string): Promise<ConfiguracionIA> {
  return apiDelete<ConfiguracionIA>(`/api/v1/admin/configuracion-ia/claves/${proveedor}`);
}
