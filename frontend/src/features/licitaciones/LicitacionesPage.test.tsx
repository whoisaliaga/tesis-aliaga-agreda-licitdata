// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { App as AntApp } from 'antd';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';

import * as api from './api';
import { LicitacionesPage } from './LicitacionesPage';

vi.mock('../catalogos/queries', () => ({
  useCatalogos: () => ({
    data: {
      estadosLicitacion: [{ codigo: 101, nombre: 'Presentación de oferta' }],
      tiposLicitacion: [{ codigo: 'LIC-PUB', nombre: 'Licitación pública' }],
      departamentos: [],
      areasNegocio: [],
      monedas: [],
    },
  }),
}));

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

const item = {
  id: 1,
  codigoExterno: 'QA-OPEN-001',
  nombre: 'Servicios gestionados de nube',
  organismo: 'Entidad QA',
  montoEstimado: 1000000,
  monedaIso: 'COP',
  respuestasCount: 0,
  estadoCodigo: 101,
  estadoNombre: 'Presentación de oferta',
  tipoCodigo: 'LIC-PUB',
  fechaPublicacion: '2026-10-20T10:00:00Z',
  fechaCierre: '2026-10-30T10:00:00Z',
  abierta: true,
  seguida: false,
  participamos: false,
};

function montar(ruta = '/licitaciones') {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={cliente}>
      <AntApp>
        <MemoryRouter initialEntries={[ruta]}>
          <LicitacionesPage />
        </MemoryRouter>
      </AntApp>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  localStorage.clear();
  vi.spyOn(api, 'listarLicitaciones').mockResolvedValue({
    items: [item],
    page: 1,
    pageSize: 20,
    totalRecords: 1,
    totalPages: 1,
  } as never);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('LicitacionesPage', () => {
  it('lista los procesos y el total', async () => {
    montar();

    await waitFor(() => expect(screen.getByText('Servicios gestionados de nube')).toBeTruthy());
    expect(screen.getByTestId('row-QA-OPEN-001')).toBeTruthy();
  });

  it('muestra un chip por cada filtro activo y permite limpiarlos', async () => {
    montar('/licitaciones?search=nube&estado=101');

    await waitFor(() => expect(screen.getByTestId('chips')).toBeTruthy());
    // Cada chip espera a lo que afirma: el texto sale del catálogo y puede
    // llegar después del contenedor.
    await waitFor(() => expect(screen.getByText(/Búsqueda: .nube./)).toBeTruthy());
    await waitFor(() =>
      expect(screen.getByText(/Estado: Presentación de oferta/)).toBeTruthy(),
    );

    fireEvent.click(screen.getByRole('button', { name: /Limpiar todo/ }));

    await waitFor(() => expect(screen.queryByTestId('chips')).toBeNull());
  });

  it('recuerda la densidad elegida', async () => {
    montar();
    await waitFor(() => expect(screen.getByText('Compacta')).toBeTruthy());

    fireEvent.click(screen.getByText('Compacta'));

    expect(localStorage.getItem('licitdata-densidad')).toBe('compacta');
  });

  it('muestra el estado vacío cuando no hay resultados', async () => {
    vi.mocked(api.listarLicitaciones).mockResolvedValue({
      items: [],
      page: 1,
      pageSize: 20,
      totalRecords: 0,
      totalPages: 0,
    } as never);
    montar('/licitaciones?search=zzz');

    await waitFor(() => expect(screen.getByTestId('empty-state')).toBeTruthy());
    expect(screen.getByText('Sin resultados')).toBeTruthy();
  });
});
