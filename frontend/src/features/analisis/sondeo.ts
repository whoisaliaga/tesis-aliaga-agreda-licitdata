import type { EstadoAnalisis } from './api';

/**
 * Cadencia del sondeo del cuerpo del análisis.
 *
 * El cuerpo completo (contexto + resultado) pesa; el estado del análisis es lo
 * único que cambia mientras el proceso corre. Sondear rápido solo tiene
 * sentido cuando el cuerpo todavía es barato:
 *
 * - `pendiente` / `recopilando`: el contexto aún no está persistido, el cuerpo
 *   es pequeño y es la única señal de que el proceso avanzó.
 * - `analizando`: el cuerpo ya carga el contexto completo (documentos,
 *   oferentes, señales del catálogo). Sondearlo a 2,5 s multiplica el tráfico sin
 *   ganar información: se ralentiza.
 * - estados finales (`listo`, `error`, `sin_ia`): no hay nada que sondear.
 */
export const INTERVALO_SONDEO_MS = 2500;
export const INTERVALO_CUERPO_MS = 5000;

/** Cadencia con la que se descarga el cuerpo completo según el estado. */
export function intervaloCuerpo(estado: string | null | undefined): number | false {
  switch (estado as EstadoAnalisis) {
    case 'pendiente':
    case 'recopilando':
      return INTERVALO_SONDEO_MS;
    case 'analizando':
      return INTERVALO_CUERPO_MS;
    default:
      return false;
  }
}

/**
 * ¿Se sondea el progreso de extracción por separado?
 *
 * Solo mientras el análisis recopila: es la única fase en la que el cuerpo
 * todavía no trae los totales (el contexto se persiste al terminar de
 * recopilar). En las demás fases el dato ya viene en el cuerpo del análisis y
 * el sondeo sería duplicado.
 */
export function debeSondearProgreso(estado: string | null | undefined): boolean {
  return estado === 'recopilando';
}
