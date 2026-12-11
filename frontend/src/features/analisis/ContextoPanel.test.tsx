// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import type { ContextoAnalisis } from './api';
import { ContextoPanel } from './ContextoPanel';

afterEach(cleanup);

window.matchMedia ??= ((query: string) => ({
  matches: false,
  media: query,
  addEventListener: () => {},
  removeEventListener: () => {},
  addListener: () => {},
  removeListener: () => {},
  dispatchEvent: () => false,
  onchange: null,
})) as unknown as typeof window.matchMedia;

function contexto(catalogo: ContextoAnalisis['catalogo']): ContextoAnalisis {
  return {
    licitacion: {
      codigo: 'QA-OPEN-001',
      nombre: 'Servicios gestionados de nube',
      organismo: null,
      estadoCodigo: 1,
      fechaCierre: null,
      diasCierre: null,
      montoEstimado: null,
      moneda: null,
      urlProceso: null,
    },
    documentos: [],
    oferentes: [],
    catalogo,
    faltantes: [],
    totales: { documentos: 0, conTexto: 0, oferentes: 0, caracteresTexto: 0 },
    generadoEn: new Date().toISOString(),
  };
}

describe('ContextoPanel', () => {
  it('lista las señales del catálogo de servicios desde la clave catalogo', () => {
    render(
      <ContextoPanel
        contexto={contexto([
          { servicioId: 1, linea: 'Cloud', nombre: 'Cloud Services', puntaje: 3, terminos: ['nube'] },
        ])}
      />,
    );

    expect(screen.getByText('Señales del catálogo de servicios (1)')).toBeTruthy();
  });

  it('cuenta cero señales cuando no hay coincidencias', () => {
    render(<ContextoPanel contexto={contexto([])} />);

    expect(screen.getByText('Señales del catálogo de servicios (0)')).toBeTruthy();
  });
});
