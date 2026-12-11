import { describe, expect, it } from 'vitest';

import {
  INTERVALO_CUERPO_MS,
  INTERVALO_SONDEO_MS,
  debeSondearProgreso,
  intervaloCuerpo,
} from './sondeo';

describe('cadencia del sondeo del análisis', () => {
  it('sondea seguido mientras el análisis está en cola o recopilando', () => {
    expect(intervaloCuerpo('pendiente')).toBe(INTERVALO_SONDEO_MS);
    expect(intervaloCuerpo('recopilando')).toBe(INTERVALO_SONDEO_MS);
  });

  it('ralentiza el sondeo cuando el cuerpo ya carga el contexto completo', () => {
    expect(intervaloCuerpo('analizando')).toBe(INTERVALO_CUERPO_MS);
    expect(INTERVALO_CUERPO_MS).toBeGreaterThan(INTERVALO_SONDEO_MS);
  });

  it('no sondea un análisis terminado', () => {
    for (const estado of ['listo', 'error', 'sin_ia', undefined, null]) {
      expect(intervaloCuerpo(estado)).toBe(false);
    }
  });

  it('solo sondea el progreso de extracción mientras el análisis no tiene contexto', () => {
    expect(debeSondearProgreso('recopilando')).toBe(true);
    expect(debeSondearProgreso('pendiente')).toBe(false);
    expect(debeSondearProgreso('analizando')).toBe(false);
    expect(debeSondearProgreso('listo')).toBe(false);
  });
});
