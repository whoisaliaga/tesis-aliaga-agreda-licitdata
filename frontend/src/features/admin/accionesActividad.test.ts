import { describe, expect, it } from 'vitest';

import { infoAccion, opcionesAgrupadas } from './accionesActividad';

describe('infoAccion', () => {
  it('translates known codes and keeps unknown ones visible', () => {
    expect(infoAccion('usuario_creado')).toEqual({
      etiqueta: 'Creó un usuario',
      categoria: 'Administración',
    });
    expect(infoAccion('accion_nueva')).toEqual({ etiqueta: 'accion_nueva', categoria: 'Otras' });
  });
});

describe('opcionesAgrupadas', () => {
  it('groups by category in a fixed order and drops empty groups', () => {
    expect(opcionesAgrupadas(['usuario_creado', 'licitacion_consultada', 'x'])).toEqual([
      { label: 'Procesos', options: [{ value: 'licitacion_consultada', label: 'Consultó un proceso' }] },
      { label: 'Administración', options: [{ value: 'usuario_creado', label: 'Creó un usuario' }] },
      { label: 'Otras', options: [{ value: 'x', label: 'x' }] },
    ]);
  });
});
