// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';

import { AuthContext } from '../auth/authContext';
import type { Usuario } from '../auth/api';
import { PresenteWorkspace } from './PresenteWorkspace';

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
  addEventListener: () => {},
  removeEventListener: () => {},
  addListener: () => {},
  removeListener: () => {},
  dispatchEvent: () => false,
  onchange: null,
})) as unknown as typeof window.matchMedia;

const USUARIO = {
  id: 'u-1',
  nombre: 'QA Analista',
  email: 'qa@licitdata.test',
  rol: 'analista',
  activo: true,
  tieneAvatar: false,
} as Usuario;

const CODIGO = 'QA-OPEN-001';

const LICITACION = {
  id: 1,
  codigoExterno: CODIGO,
  nombre: 'Servicios gestionados de nube',
  organismo: 'Entidad QA',
  estadoCodigo: 101,
  estadoNombre: 'Presentación de oferta',
  tipoCodigo: 'LIC-PUB',
  montoEstimado: 1000000,
  monedaIso: 'COP',
  abierta: true,
  participamos: false,
  seguida: false,
  fechaCierre: '2026-10-30T10:00:00Z',
  urlProceso: 'https://example.test/proceso',
};

function analisis(estado: string, extra: Record<string, unknown> = {}) {
  return {
    id: 1,
    licitacionId: 1,
    codigo: CODIGO,
    nombre: 'Servicios gestionados de nube',
    perfil: 'presente',
    estado,
    updatedAt: new Date().toISOString(),
    resultado:
      estado === 'listo'
        ? {
            resumenEjecutivo: 'Proceso viable para la empresa',
            recomendacion: { decision: 'participar', confianza: 78 },
          }
        : null,
    contexto: {
      licitacion: { codigo: CODIGO, nombre: LICITACION.nombre },
      documentos: [],
      oferentes: [],
      catalogo: [],
      faltantes: [],
      totales: { documentos: 0, conTexto: 0, oferentes: 0, caracteresTexto: 0 },
      generadoEn: new Date().toISOString(),
    },
    ...extra,
  };
}

interface Respuesta {
  estado?: number;
  cuerpo?: unknown;
}

function instalarFetch(respuestas: Record<string, Respuesta>) {
  const llamadas: { url: string; metodo: string }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (entrada: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof entrada === 'string' ? entrada : String(entrada);
      const metodo = (init?.method ?? 'GET').toUpperCase();
      llamadas.push({ url, metodo });
      const ruta = url.split('?')[0];
      const definicion = respuestas[`${metodo} ${ruta}`] ?? respuestas[ruta];
      if (!definicion) {
        return new Response(
          JSON.stringify({ error: { code: 'not_found', message: 'No existe' } }),
          { status: 404, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(JSON.stringify(definicion.cuerpo ?? {}), {
        status: definicion.estado ?? 200,
        headers: { 'Content-Type': 'application/json' },
      });
    }),
  );
  return llamadas;
}

function respuestasBase(extra: Record<string, Respuesta> = {}): Record<string, Respuesta> {
  return {
    [`GET /api/v1/licitaciones/${CODIGO}`]: { cuerpo: LICITACION },
    [`GET /api/v1/licitaciones/${CODIGO}/documentos`]: {
      cuerpo: { licitacionId: 1, codigo: CODIGO, items: [] },
    },
    [`GET /api/v1/licitaciones/${CODIGO}/oferentes`]: { cuerpo: [] },
    [`GET /api/v1/analisis/presente/${CODIGO}/revisiones`]: { cuerpo: [] },
    [`GET /api/v1/analisis/presente/${CODIGO}/preguntas`]: { cuerpo: [] },
    ...extra,
  };
}

function montar() {
  const cliente = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  });
  return render(
    <QueryClientProvider client={cliente}>
      <AntApp>
        <MemoryRouter>
          <AuthContext.Provider
            value={{
              usuario: USUARIO,
              cargando: false,
              iniciarSesion: async () => null,
              iniciarMfa: async () => {},
              cerrarSesion: async () => {},
              actualizarUsuario: () => {},
            }}
          >
            <PresenteWorkspace codigo={CODIGO} />
          </AuthContext.Provider>
        </MemoryRouter>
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
  vi.useRealTimers();
});

describe('PresenteWorkspace', () => {
  it('no pide el análisis cuando ya existe uno terminado', async () => {
    const llamadas = instalarFetch(
      respuestasBase({
        [`GET /api/v1/analisis/presente/${CODIGO}`]: { cuerpo: analisis('listo') },
      }),
    );

    montar();

    await waitFor(() => expect(screen.getByText('Resumen ejecutivo')).toBeTruthy());
    const peticiones = llamadas.filter((llamada) => llamada.metodo === 'POST');
    expect(peticiones).toHaveLength(0);
  });

  it('pide el análisis cuando todavía no existe', async () => {
    const llamadas = instalarFetch(
      respuestasBase({
        [`GET /api/v1/analisis/presente/${CODIGO}`]: { estado: 404 },
        [`POST /api/v1/analisis/presente/${CODIGO}`]: {
          estado: 202,
          cuerpo: { analisis: analisis('pendiente'), iniciado: true, mensaje: 'Análisis en curso' },
        },
      }),
    );

    montar();

    await waitFor(() =>
      expect(
        llamadas.some(
          (llamada) =>
            llamada.metodo === 'POST' &&
            llamada.url === `/api/v1/analisis/presente/${CODIGO}`,
        ),
      ).toBe(true),
    );
  });

  it('no vuelve a pedir el análisis en cada visita al mismo proceso', async () => {
    const llamadas = instalarFetch(
      respuestasBase({
        [`GET /api/v1/analisis/presente/${CODIGO}`]: { cuerpo: analisis('listo') },
      }),
    );

    const { unmount } = montar();
    await waitFor(() => expect(screen.getByText('Resumen ejecutivo')).toBeTruthy());
    unmount();

    montar();
    await waitFor(() => expect(screen.getByText('Resumen ejecutivo')).toBeTruthy());

    expect(llamadas.filter((llamada) => llamada.metodo === 'POST')).toHaveLength(0);
  });

  it('deja de pedir el cuerpo del análisis cuando el análisis está terminado', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const llamadas = instalarFetch(
      respuestasBase({
        [`GET /api/v1/analisis/presente/${CODIGO}`]: { cuerpo: analisis('listo') },
      }),
    );

    montar();
    await vi.advanceTimersByTimeAsync(1000);
    const antes = llamadas.filter(
      (llamada) => llamada.url === `/api/v1/analisis/presente/${CODIGO}`,
    ).length;

    await vi.advanceTimersByTimeAsync(30_000);

    const despues = llamadas.filter(
      (llamada) => llamada.url === `/api/v1/analisis/presente/${CODIGO}`,
    ).length;
    expect(despues).toBe(antes);
  });

  it('anuncia el estado del análisis a los lectores de pantalla', async () => {
    instalarFetch(
      respuestasBase({
        [`GET /api/v1/analisis/presente/${CODIGO}`]: { cuerpo: analisis('pendiente') },
      }),
    );

    montar();

    await waitFor(() => expect(screen.getByText('En cola')).toBeTruthy());
    const anuncio = screen.getByText('En cola').closest('[role="status"]');
    expect(anuncio?.getAttribute('aria-live')).toBe('polite');
  });

  it('sondea el cuerpo del análisis mientras está en curso', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const llamadas = instalarFetch(
      respuestasBase({
        [`GET /api/v1/analisis/presente/${CODIGO}`]: { cuerpo: analisis('pendiente') },
      }),
    );

    montar();
    await vi.advanceTimersByTimeAsync(1000);
    const antes = llamadas.filter(
      (llamada) => llamada.url === `/api/v1/analisis/presente/${CODIGO}`,
    ).length;

    await vi.advanceTimersByTimeAsync(6000);

    const despues = llamadas.filter(
      (llamada) => llamada.url === `/api/v1/analisis/presente/${CODIGO}`,
    ).length;
    expect(despues).toBeGreaterThan(antes);
  });
});
