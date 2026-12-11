import type { EstadoAnalisis } from './api';

export const ETIQUETA_ESTADO: Record<EstadoAnalisis, string> = {
  pendiente: 'En cola',
  recopilando: 'Recopilando insumos',
  analizando: 'Analizando',
  listo: 'Listo',
  error: 'Error',
  sin_ia: 'Sin IA configurada',
};

export function etiquetaEstado(estado: string): string {
  return ETIQUETA_ESTADO[estado as EstadoAnalisis] ?? estado;
}

const PASOS: EstadoAnalisis[] = ['pendiente', 'recopilando', 'analizando', 'listo'];

/** Índice del paso activo para el componente Steps. */
export function pasoActual(estado: string): number {
  const indice = PASOS.indexOf(estado as EstadoAnalisis);
  if (indice === -1) return 0;
  return Math.min(indice, PASOS.length - 1);
}

export function etiquetaDecision(decision: string | null | undefined): {
  label: string;
  tono: 'green' | 'red' | 'orange' | 'neutral';
} {
  switch ((decision ?? '').toLowerCase()) {
    case 'participar':
    case 'si':
    case 'sí':
      return { label: 'Participar', tono: 'green' };
    case 'no_participar':
    case 'no participar':
    case 'no':
      return { label: 'No participar', tono: 'red' };
    case 'analizar_mas':
    case 'analizar más':
    case 'analizar mas':
      return { label: 'Analizar más', tono: 'orange' };
    default:
      return { label: decision || 'Sin recomendación', tono: 'neutral' };
  }
}

export function porcentajeConfianza(confianza: number | null | undefined): number {
  if (confianza == null) return 0;
  return Math.max(0, Math.min(100, confianza));
}
