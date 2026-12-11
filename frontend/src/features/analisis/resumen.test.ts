import { describe, expect, it } from 'vitest';

import { etiquetaDecision, etiquetaEstado, pasoActual, porcentajeConfianza } from './resumen';

describe('resumen de análisis', () => {
  it('traduce la decisión a una etiqueta legible', () => {
    expect(etiquetaDecision('participar')).toEqual({ label: 'Participar', tono: 'green' });
    expect(etiquetaDecision('no_participar')).toEqual({ label: 'No participar', tono: 'red' });
    expect(etiquetaDecision('analizar_mas')).toEqual({ label: 'Analizar más', tono: 'orange' });
    expect(etiquetaDecision(null).label).toBe('Sin recomendación');
  });

  it('acota la confianza al rango 0-100', () => {
    expect(porcentajeConfianza(72)).toBe(72);
    expect(porcentajeConfianza(140)).toBe(100);
    expect(porcentajeConfianza(null)).toBe(0);
  });

  it('ubica el paso activo según el estado', () => {
    expect(pasoActual('pendiente')).toBe(0);
    expect(pasoActual('recopilando')).toBe(1);
    expect(pasoActual('analizando')).toBe(2);
    expect(pasoActual('listo')).toBe(3);
    expect(pasoActual('sin_ia')).toBe(0);
  });

  it('etiqueta los estados', () => {
    expect(etiquetaEstado('sin_ia')).toBe('Sin IA configurada');
    expect(etiquetaEstado('desconocido')).toBe('desconocido');
  });
});
