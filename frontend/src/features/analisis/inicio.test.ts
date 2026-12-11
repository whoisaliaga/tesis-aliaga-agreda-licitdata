import { describe, expect, it } from 'vitest';

import { ApiError } from '../../shared/api/client';
import { debeIniciar } from './inicio';
import type { Analisis } from './api';

function analisis(parcial: Partial<Analisis>): Analisis {
  return {
    id: 1,
    licitacionId: 1,
    codigo: 'QA-1',
    nombre: 'Proceso QA',
    perfil: 'presente',
    estado: 'listo',
    ...parcial,
  } as Analisis;
}

describe('decisión de pedir el análisis', () => {
  it('test_un_fallo_transitorio_no_pide_el_analisis', () => {
    // Un 500 o un fallo de red no significa que no exista análisis: pedirlo
    // gastaría una unidad de cupo y sumaría tráfico sin motivo.
    expect(debeIniciar(undefined, new ApiError(500, 'server_error', 'Fallo del servidor'))).toBe(
      false,
    );
    expect(debeIniciar(undefined, new ApiError(0, 'network_error', 'Sin conexión'))).toBe(false);
  });

  it('test_un_analisis_inexistente_si_se_pide', () => {
    // El backend responde 404 cuando el proceso todavía no tiene análisis:
    // ese es el caso en el que hay que arrancar el análisis.
    expect(debeIniciar(undefined, new ApiError(404, 'not_found', 'No existe'))).toBe(true);
  });

  it('test_un_analisis_en_error_se_pide', () => {
    expect(debeIniciar(analisis({ estado: 'error' }), undefined)).toBe(true);
  });

  it('test_un_analisis_desactualizado_se_pide', () => {
    expect(debeIniciar(analisis({ estado: 'listo', desactualizado: true }), undefined)).toBe(true);
  });

  it('no pide nada mientras la consulta sigue en curso', () => {
    expect(debeIniciar(undefined, undefined, true)).toBe(false);
  });

  it('no pide el análisis cuando ya existe uno terminado', () => {
    expect(debeIniciar(analisis({ estado: 'listo' }), undefined)).toBe(false);
    expect(debeIniciar(analisis({ estado: 'sin_ia' }), undefined)).toBe(false);
    expect(debeIniciar(analisis({ estado: 'analizando' }), undefined)).toBe(false);
  });
});
