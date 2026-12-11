// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import * as api from './api';
import { KpiStrip } from './KpiStrip';

function pagina(total: number) {
  return { items: [], page: 1, pageSize: 1, totalRecords: total, totalPages: total } as never;
}

function envolver(ui: React.ReactElement) {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={cliente}>{ui}</QueryClientProvider>);
}

beforeEach(() => {
  vi.spyOn(api, 'listarLicitaciones').mockImplementation(async (filtros) => {
    if (filtros.soloSeguidas) return pagina(3);
    if (filtros.soloParticipadas) return pagina(5);
    if (filtros.soloEnCurso) return pagina(65);
    return pagina(645);
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('KpiStrip', () => {
  it('muestra el conteo de cada vista', async () => {
    envolver(<KpiStrip onSelect={() => {}} />);

    // La cifra sube animada; el valor final está siempre en el aria-label.
    await waitFor(() => expect(screen.getByLabelText('645')).toBeTruthy());
    expect(screen.getByLabelText('65')).toBeTruthy();
    expect(screen.getByLabelText('3')).toBeTruthy();
    expect(screen.getByLabelText('5')).toBeTruthy();
  });

  it('avisa qué vista se eligió', async () => {
    const alElegir = vi.fn();
    envolver(<KpiStrip onSelect={alElegir} />);

    fireEvent.click(screen.getByTestId('kpi-seguidas'));
    fireEvent.click(screen.getByTestId('kpi-con-oferta-propia'));

    expect(alElegir).toHaveBeenNthCalledWith(1, 'seguidas');
    expect(alElegir).toHaveBeenNthCalledWith(2, 'participadas');
  });

  it('marca la tarjeta activa', () => {
    envolver(<KpiStrip activa="en_curso" onSelect={() => {}} />);

    expect(screen.getByTestId('kpi-en-curso').getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByTestId('kpi-abiertas').getAttribute('aria-pressed')).toBe('false');
  });

  it('pide solo un elemento por página (conteo barato)', async () => {
    envolver(<KpiStrip onSelect={() => {}} />);

    await waitFor(() => expect(api.listarLicitaciones).toHaveBeenCalled());
    for (const [filtros] of vi.mocked(api.listarLicitaciones).mock.calls) {
      expect(filtros.pageSize).toBe(1);
    }
  });
});
