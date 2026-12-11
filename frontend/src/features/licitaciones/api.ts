import { apiBlob, apiDelete, apiGet, apiPut } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type LicitacionResumen = components['schemas']['LicitacionResumenOut'];
export type LicitacionDetalle = components['schemas']['LicitacionDetalleOut'];
export type PaginaLicitaciones = components['schemas']['PaginaLicitacionesOut'];
export type EstadoConteo = components['schemas']['EstadoConteoOut'];

export type SortBy =
  | 'fecha_publicacion'
  | 'fecha_cierre'
  | 'nombre'
  | 'monto_estimado'
  | 'codigo_externo';

export interface FiltrosLicitaciones {
  page: number;
  pageSize: number;
  search?: string;
  estados: number[];
  tipo?: string;
  organismo?: string;
  fechaDesde?: string;
  fechaHasta?: string;
  area?: number;
  sinClasificar?: boolean;
  montoDesde?: number;
  montoHasta?: number;
  departamento?: string;
  ciudad?: string;
  conFechaCierre?: boolean;
  oferentesDesde?: number;
  oferentesHasta?: number;
  sortBy: SortBy;
  sortDir: 'asc' | 'desc';
  soloSeguidas: boolean;
  soloAbiertas: boolean;
  soloEnCurso: boolean;
  soloParticipadas: boolean;
  respuestasDesde?: number;
  respuestasHasta?: number;
}

export const filtrosIniciales: FiltrosLicitaciones = {
  page: 1,
  pageSize: 20,
  estados: [],
  sortBy: 'fecha_publicacion',
  sortDir: 'desc',
  soloSeguidas: false,
  soloAbiertas: true,
  soloEnCurso: false,
  soloParticipadas: false,
};

export function construirParams(filtros: FiltrosLicitaciones): string {
  const params = new URLSearchParams();
  params.set('page', String(filtros.page));
  params.set('pageSize', String(filtros.pageSize));
  params.set('sortBy', filtros.sortBy);
  params.set('sortDir', filtros.sortDir);

  if (filtros.search?.trim()) params.set('search', filtros.search.trim());
  for (const estado of filtros.estados) params.append('estado', String(estado));
  if (filtros.tipo) params.set('tipo', filtros.tipo);
  if (filtros.organismo?.trim()) params.set('organismo', filtros.organismo.trim());
  if (filtros.fechaDesde) params.set('fechaDesde', filtros.fechaDesde);
  if (filtros.fechaHasta) params.set('fechaHasta', filtros.fechaHasta);
  if (filtros.area != null) params.set('area', String(filtros.area));
  if (filtros.sinClasificar != null) params.set('sinClasificar', String(filtros.sinClasificar));
  if (filtros.montoDesde != null) params.set('montoDesde', String(filtros.montoDesde));
  if (filtros.montoHasta != null) params.set('montoHasta', String(filtros.montoHasta));
  if (filtros.departamento) params.set('departamento', filtros.departamento);
  if (filtros.ciudad?.trim()) params.set('ciudad', filtros.ciudad.trim());
  if (filtros.conFechaCierre != null) {
    params.set('conFechaCierre', String(filtros.conFechaCierre));
  }
  if (filtros.oferentesDesde != null) {
    params.set('oferentesDesde', String(filtros.oferentesDesde));
  }
  if (filtros.oferentesHasta != null) {
    params.set('oferentesHasta', String(filtros.oferentesHasta));
  }
  params.set('soloSeguidas', String(filtros.soloSeguidas));
  params.set('soloAbiertas', String(filtros.soloAbiertas));
  params.set('soloEnCurso', String(filtros.soloEnCurso));
  params.set('soloParticipadas', String(filtros.soloParticipadas));
  if (filtros.respuestasDesde != null) {
    params.set('respuestasDesde', String(filtros.respuestasDesde));
  }
  if (filtros.respuestasHasta != null) {
    params.set('respuestasHasta', String(filtros.respuestasHasta));
  }

  return params.toString();
}

export function filtrosDesdeParams(params: URLSearchParams): FiltrosLicitaciones {
  const numero = (clave: string) => {
    const valor = params.get(clave);
    return valor !== null && valor !== '' ? Number(valor) : undefined;
  };
  const booleano = (clave: string) => {
    const valor = params.get(clave);
    return valor === null ? undefined : valor === 'true';
  };

  return {
    page: numero('page') ?? 1,
    pageSize: numero('pageSize') ?? 20,
    search: params.get('search') ?? undefined,
    estados: params.getAll('estado').map(Number).filter((valor) => !Number.isNaN(valor)),
    tipo: params.get('tipo') ?? undefined,
    organismo: params.get('organismo') ?? undefined,
    fechaDesde: params.get('fechaDesde') ?? undefined,
    fechaHasta: params.get('fechaHasta') ?? undefined,
    area: numero('area'),
    sinClasificar: booleano('sinClasificar'),
    montoDesde: numero('montoDesde'),
    montoHasta: numero('montoHasta'),
    departamento: params.get('departamento') ?? undefined,
    ciudad: params.get('ciudad') ?? undefined,
    conFechaCierre: booleano('conFechaCierre'),
    oferentesDesde: numero('oferentesDesde'),
    oferentesHasta: numero('oferentesHasta'),
    respuestasDesde: numero('respuestasDesde'),
    respuestasHasta: numero('respuestasHasta'),
    sortBy: (params.get('sortBy') as SortBy) ?? 'fecha_publicacion',
    sortDir: params.get('sortDir') === 'asc' ? 'asc' : 'desc',
    soloSeguidas: params.get('soloSeguidas') === 'true',
    soloAbiertas: params.get('soloAbiertas') === null ? true : booleano('soloAbiertas') ?? true,
    soloEnCurso: params.get('soloEnCurso') === 'true',
    soloParticipadas: params.get('soloParticipadas') === 'true',
  };
}

export function listarLicitaciones(filtros: FiltrosLicitaciones): Promise<PaginaLicitaciones> {
  return apiGet<PaginaLicitaciones>(`/api/v1/licitaciones?${construirParams(filtros)}`);
}

export function obtenerLicitacion(codigo: string): Promise<LicitacionDetalle> {
  return apiGet<LicitacionDetalle>(`/api/v1/licitaciones/${encodeURIComponent(codigo)}`);
}

export function seguirLicitacion(codigo: string): Promise<void> {
  return apiPut<void>(`/api/v1/licitaciones/${encodeURIComponent(codigo)}/seguimiento`);
}

export function dejarDeSeguirLicitacion(codigo: string): Promise<void> {
  return apiDelete<void>(`/api/v1/licitaciones/${encodeURIComponent(codigo)}/seguimiento`);
}

export function obtenerEstadisticas(area?: number | null): Promise<EstadoConteo[]> {
  const params = new URLSearchParams();
  if (area != null) params.set('area', String(area));
  return apiGet<EstadoConteo[]>(
    `/api/v1/licitaciones/estadisticas-estado?${params.toString()}`,
  );
}

export function exportarCsv(filtros: FiltrosLicitaciones): Promise<Blob> {
  return apiBlob(`/api/v1/licitaciones/exportar?${construirParams(filtros)}`);
}

export async function obtenerUltimaSincronizacion(): Promise<{ fin: string | null }> {
  return apiGet<{ fin: string | null }>('/api/v1/sincronizacion/ultima');
}
