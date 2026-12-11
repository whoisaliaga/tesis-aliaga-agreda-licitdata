import { apiBlob, apiGet, apiPost } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type Documento = components['schemas']['DocumentoOut'];
export type DocumentosLicitacion = components['schemas']['DocumentosOut'];

function base(codigo: string): string {
  return `/api/v1/licitaciones/${encodeURIComponent(codigo)}/documentos`;
}

export function listarDocumentos(codigo: string): Promise<DocumentosLicitacion> {
  return apiGet<DocumentosLicitacion>(base(codigo));
}

export function sincronizarDocumentos(
  codigo: string,
): Promise<{ indexados: number; mensaje: string }> {
  return apiPost<{ indexados: number; mensaje: string }>(`${base(codigo)}/sincronizar`);
}

export function subirDocumento(codigo: string, archivo: File): Promise<Documento> {
  const datos = new FormData();
  datos.append('archivo', archivo);
  return apiPost<Documento>(base(codigo), datos);
}

export function descargarDocumento(codigo: string, documentoId: number): Promise<Blob> {
  return apiBlob(`${base(codigo)}/${documentoId}/archivo`);
}
