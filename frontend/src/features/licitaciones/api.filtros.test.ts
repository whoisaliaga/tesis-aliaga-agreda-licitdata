import { describe, expect, it } from 'vitest';

import { construirParams, filtrosDesdeParams, filtrosIniciales } from './api';

describe('filtros ↔ URL', () => {
  it('ida y vuelta conserva los filtros de vista', () => {
    const original = {
      ...filtrosIniciales,
      soloAbiertas: false,
      soloSeguidas: true,
      soloParticipadas: true,
      estados: [101, 103],
      departamento: '05',
      area: 2,
      sortBy: 'fecha_cierre' as const,
      sortDir: 'asc' as const,
    };

    const volvio = filtrosDesdeParams(new URLSearchParams(construirParams(original)));

    expect(volvio).toMatchObject({
      soloAbiertas: false,
      soloSeguidas: true,
      soloParticipadas: true,
      estados: [101, 103],
      departamento: '05',
      area: 2,
      sortBy: 'fecha_cierre',
      sortDir: 'asc',
    });
  });

  it('ignora estados no numéricos', () => {
    const filtros = filtrosDesdeParams(new URLSearchParams('estado=abc&estado=105'));

    expect(filtros.estados).toEqual([105]);
  });

  it('usa abiertas por defecto y paginación inicial', () => {
    const filtros = filtrosDesdeParams(new URLSearchParams(''));

    expect(filtros.soloAbiertas).toBe(true);
    expect(filtros.page).toBe(1);
    expect(filtros.pageSize).toBe(20);
  });

  it('los filtros vacíos de texto no viajan en la URL', () => {
    const params = construirParams({ ...filtrosIniciales, search: '   ', ciudad: '' });

    expect(params).not.toContain('search=');
    expect(params).not.toContain('ciudad=');
  });
});
