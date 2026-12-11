// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { PreguntasPanel } from './PreguntasPanel';

// jsdom no implementa getComputedStyle con pseudo-elementos (lo usan Modal y Table de antd).
const original = window.getComputedStyle.bind(window);
window.getComputedStyle = ((el: Element) => original(el)) as typeof window.getComputedStyle;
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
window.matchMedia ??= ((query: string) => ({
  matches: false,
  media: query,
  addListener: () => {},
  removeListener: () => {},
  addEventListener: () => {},
  removeEventListener: () => {},
  dispatchEvent: () => false,
  onchange: null,
})) as unknown as typeof window.matchMedia;

const CODIGO = 'QA-OPEN-001';

const PREGUNTA = {
  hash: 'abc123',
  pregunta: '¿Cuál es el objeto?',
  respuesta: 'Prestación de servicios de nube',
  respondidoPor: 'Beto',
  respondidoEn: '2026-11-05T10:00:00Z',
  vigente: true,
};

const HISTORIAL = [
  {
    id: 1,
    hash: 'abc123',
    pregunta: '¿Cuál es el objeto?',
    respuesta: 'Suministro de equipos',
    respondidoPor: 'Ana',
    respondidoEn: '2026-11-01T09:00:00Z',
    version: 1,
  },
];

function instalarFetch() {
  const llamadas: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (entrada: RequestInfo | URL) => {
      const url = typeof entrada === 'string' ? entrada : String(entrada);
      llamadas.push(url);
      const cuerpo = url.includes('/preguntas/historial') ? HISTORIAL : [PREGUNTA];
      return new Response(JSON.stringify(cuerpo), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    }),
  );
  return llamadas;
}

function montar() {
  const cliente = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  });
  return render(
    <QueryClientProvider client={cliente}>
      <AntApp>
        <PreguntasPanel codigo={CODIGO} />
      </AntApp>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('PreguntasPanel', () => {
  it('no pide el historial hasta que el usuario lo consulta', async () => {
    const llamadas = instalarFetch();

    montar();

    await waitFor(() => expect(screen.getByText('¿Cuál es el objeto?')).toBeTruthy());
    expect(llamadas.some((url) => url.includes('/preguntas/historial'))).toBe(false);
  });

  it('muestra la versión anterior con su autor cuando se pide el historial', async () => {
    const llamadas = instalarFetch();

    montar();

    await waitFor(() => expect(screen.getByText('¿Cuál es el objeto?')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /historial/i }));

    await waitFor(() => expect(screen.getByText('Suministro de equipos')).toBeTruthy());
    expect(screen.getByText(/Ana/)).toBeTruthy();
    expect(llamadas.some((url) => url.includes('/preguntas/historial'))).toBe(true);
  });
});
