import { describe, expect, it } from 'vitest';

import { normalizarFrase, ordenarKeywords, zonas } from './criteriosVigilancia';

describe('zonas', () => {
  it('splits 0-100 into discard, AI and notify ranges', () => {
    expect(zonas(30, 80)).toEqual([
      { clave: 'descarta', titulo: 'Se descarta', desde: 0, hasta: 29 },
      { clave: 'ia', titulo: 'Revisa la IA', desde: 30, hasta: 79 },
      { clave: 'notifica', titulo: 'Se notifica', desde: 80, hasta: 100 },
    ]);
  });
});

describe('ordenarKeywords', () => {
  it('orders by weight then alphabetically', () => {
    expect(ordenarKeywords({ soc: 15, nube: 20, backup: 15 })).toEqual([
      { frase: 'nube', peso: 20 },
      { frase: 'backup', peso: 15 },
      { frase: 'soc', peso: 15 },
    ]);
  });
});

describe('normalizarFrase', () => {
  it('matches the backend normalization', () => {
    expect(normalizarFrase('  Computación   en la NUBE ')).toBe('computacion en la nube');
  });
});
