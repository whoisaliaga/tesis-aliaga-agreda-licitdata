import { describe, expect, it } from 'vitest';

import { etiquetaCierre, formatDate } from './formato';

describe('fechas de licitaciones', () => {
  it('muestra la fecha en zona horaria de Bogotá', () => {
    const texto = formatDate('2026-10-28T05:00:00Z');

    expect(texto).toContain('28');
    expect(texto).toContain('2026');
  });

  it('no adelanta el día en la zona de Colombia', () => {
    expect(formatDate('2026-10-28T05:00:00Z')).not.toContain('27');
  });

  it('etiqueta el cierre', () => {
    expect(etiquetaCierre(0)).toBe('Cierra hoy');
    expect(etiquetaCierre(1)).toBe('Cierra mañana');
    expect(etiquetaCierre(3)).toBe('Cierra en 3 días');
    expect(etiquetaCierre(-1)).toBe('Cerrada');
  });
});
