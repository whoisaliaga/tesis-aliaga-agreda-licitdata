import { describe, expect, it } from 'vitest';

import { etiquetaCierre, tonoCierre } from './formato';

describe('tonoCierre', () => {
  it.each([
    [0, 'red'],
    [3, 'red'],
    [4, 'orange'],
    [7, 'orange'],
    [8, 'green'],
    [30, 'green'],
    [null, 'green'],
  ] as const)('%s días → %s', (dias, tono) => {
    expect(tonoCierre(dias)).toBe(tono);
  });
});

describe('etiquetaCierre (bordes)', () => {
  it('devuelve null sin fecha', () => {
    expect(etiquetaCierre(null)).toBeNull();
  });

  it('marca como cerrada una fecha pasada', () => {
    expect(etiquetaCierre(-1)).toBe('Cerrada');
  });
});
