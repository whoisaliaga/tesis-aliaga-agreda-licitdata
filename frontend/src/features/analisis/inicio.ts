import { ApiError } from '../../shared/api/client';
import type { Analisis } from './api';

/**
 * Estado HTTP del error de la consulta, si lo hubo.
 *
 * `ApiError` es el error del cliente HTTP, pero se admite cualquier objeto con
 * una propiedad `status` numérica (por ejemplo, errores reenviados por otra
 * capa).
 */
function statusDe(error: unknown): number | null {
  if (error instanceof ApiError) return error.status;
  if (typeof error === 'object' && error !== null) {
    const status = (error as { status?: unknown }).status;
    if (typeof status === 'number') return status;
  }
  return null;
}

/**
 * ¿El fallo de la consulta significa que no existe análisis?
 *
 * El backend responde 404 cuando el proceso todavía no tiene análisis; ese
 * es el único caso en el que hay que arrancarlo. Cualquier otro fallo
 * (red caída, 5xx) es transitorio: no significa que el análisis no exista.
 */
export function esAnalisisAusente(error: unknown): boolean {
  return statusDe(error) === 404;
}

/**
 * ¿El fallo de la consulta es transitorio (red o servidor)?
 *
 * Son los fallos que conviene reintentar: no dicen nada sobre la existencia
 * del análisis.
 */
export function esFalloTransitorio(error: unknown): boolean {
  const status = statusDe(error);
  return status !== null && (status === 0 || status >= 500);
}

/**
 * ¿Hay que pedir el análisis (`POST /analisis/presente`)?
 *
 * El backend reutiliza el análisis existente: pedirlo en cada visita solo
 * añade tráfico y una recarga del cuerpo. Solo hace falta cuando:
 *
 * - no hay análisis (la consulta respondió 404), o
 * - el existente está en error, o
 * - el existente quedó desactualizado (los insumos cambiaron).
 *
 * Un fallo transitorio (red, 5xx) NO habilita la petición: el análisis puede
 * existir perfectamente y pedirlo a ciegas gastaría una unidad de cupo.
 *
 * @param analisis Análisis ya cargado, si existe.
 * @param error Error de la consulta del análisis, si lo hubo.
 * @param cargando `true` mientras la consulta sigue en curso.
 */
export function debeIniciar(
  analisis: Analisis | undefined | null,
  error: unknown,
  cargando = false,
): boolean {
  if (analisis) {
    if (analisis.estado === 'error') return true;
    return analisis.desactualizado === true;
  }
  if (cargando) return false;
  if (error === null || error === undefined) return true;
  return esAnalisisAusente(error);
}
