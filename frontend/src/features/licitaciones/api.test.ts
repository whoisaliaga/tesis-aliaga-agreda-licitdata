import { describe, expect, it } from 'vitest';

import { construirParams, filtrosDesdeParams, filtrosIniciales } from './api';

describe('construirParams', () => {
  it('incluye solo los filtros activos', () => {
    const params = construirParams({
      ...filtrosIniciales,
      search: '  nube  ',
      estados: [101, 105],
      montoDesde: 100,
      conFechaCierre: true,
    });

    expect(params).toContain('page=1');
    expect(params).toContain('pageSize=20');
    expect(params).toContain('search=nube');
    expect(params).toContain('estado=101');
    expect(params).toContain('estado=105');
    expect(params).toContain('montoDesde=100');
    expect(params).toContain('conFechaCierre=true');
    expect(params).toContain('soloAbiertas=true');
    expect(params).not.toContain('tipo=');
    expect(params).toContain('soloSeguidas=false');
  });

  it('marca solo seguidas y orden', () => {
    const params = construirParams({
      ...filtrosIniciales,
      sortBy: 'monto_estimado',
      sortDir: 'asc',
      soloSeguidas: true,
    });

    expect(params).toContain('sortBy=monto_estimado');
    expect(params).toContain('sortDir=asc');
    expect(params).toContain('soloSeguidas=true');
  });

  it('marca solo participadas cuando se activa', () => {
    const params = construirParams({
      ...filtrosIniciales,
      soloAbiertas: false,
      soloParticipadas: true,
    });

    expect(params).toContain('soloParticipadas=true');
    expect(params).toContain('soloAbiertas=false');
  });

  it('marca en curso y rango de respuestas', () => {
    const params = construirParams({
      ...filtrosIniciales,
      soloAbiertas: false,
      soloEnCurso: true,
      respuestasDesde: 2,
      respuestasHasta: 8,
    });

    expect(params).toContain('soloEnCurso=true');
    expect(params).toContain('respuestasDesde=2');
    expect(params).toContain('respuestasHasta=8');
  });
});

  it('hace round-trip entre filtros y URL', () => {
    const original = {
      ...filtrosIniciales,
      page: 3,
      search: 'nube',
      estados: [101, 105],
      area: 1,
      soloAbiertas: false,
      soloEnCurso: true,
      respuestasDesde: 2,
      respuestasHasta: 8,
    };

    const recuperado = filtrosDesdeParams(new URLSearchParams(construirParams(original)));

    expect(recuperado).toEqual(original);
  });
