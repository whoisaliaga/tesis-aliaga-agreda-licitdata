import { apiGet, apiPut } from '../../shared/api/client';

export interface CriteriosVigilancia {
  keywords: Record<string, number>;
  exclusiones: string[];
  areas: number[];
  entidades: string[];
  montoMinimo: number | null;
  montoMaximo: number | null;
  bandaBaja: number;
  bandaAlta: number;
  configurados?: boolean;
}

const RUTA = '/api/v1/admin/vigilancia/criterios';

export function obtenerCriterios(): Promise<CriteriosVigilancia> {
  return apiGet<CriteriosVigilancia>(RUTA);
}

export function guardarCriterios(datos: CriteriosVigilancia): Promise<CriteriosVigilancia> {
  return apiPut<CriteriosVigilancia>(RUTA, datos);
}

export interface Zona {
  clave: 'descarta' | 'ia' | 'notifica';
  titulo: string;
  desde: number;
  hasta: number;
}

/** The three routing zones of the 0-100 score for the given bands. */
export function zonas(bandaBaja: number, bandaAlta: number): Zona[] {
  return [
    { clave: 'descarta', titulo: 'Se descarta', desde: 0, hasta: bandaBaja - 1 },
    { clave: 'ia', titulo: 'Revisa la IA', desde: bandaBaja, hasta: bandaAlta - 1 },
    { clave: 'notifica', titulo: 'Se notifica', desde: bandaAlta, hasta: 100 },
  ];
}

export interface KeywordPeso {
  frase: string;
  peso: number;
}

/** Keywords sorted by weight (desc), then alphabetically. */
export function ordenarKeywords(keywords: Record<string, number>): KeywordPeso[] {
  return Object.entries(keywords)
    .map(([frase, peso]) => ({ frase, peso }))
    .sort((a, b) => b.peso - a.peso || a.frase.localeCompare(b.frase, 'es'));
}

/** Normalizes a phrase like the backend does: trimmed, single spaces, lowercase, no accents. */
export function normalizarFrase(texto: string): string {
  return texto
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean)
    .join(' ');
}
