import { apiGet, apiPost } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type Oferente = components['schemas']['OferenteOut'];
export type OferentesLicitacion = components['schemas']['OferentesOut'];

function base(codigo: string): string {
  return `/api/v1/licitaciones/${encodeURIComponent(codigo)}/oferentes`;
}

export function listarOferentes(codigo: string): Promise<OferentesLicitacion> {
  return apiGet<OferentesLicitacion>(base(codigo));
}

export function sincronizarOferentes(
  codigo: string,
): Promise<{ sincronizados: number; mensaje: string }> {
  return apiPost<{ sincronizados: number; mensaje: string }>(`${base(codigo)}/sincronizar`);
}
