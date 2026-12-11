import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiPost: vi.fn(),
  apiPut: vi.fn(),
}));

vi.mock('../../shared/api/client', () => mocks);

import {
  contarNoLeidas,
  guardarPreferencia,
  listarNotificaciones,
  marcarLeida,
  marcarTodas,
  obtenerPreferencia,
} from './api';

beforeEach(() => {
  vi.clearAllMocks();
});

describe('api de notificaciones', () => {
  it('lista con page y pageSize en la query', async () => {
    mocks.apiGet.mockResolvedValue({ items: [], totalRecords: 0 });

    await listarNotificaciones(3, 5);

    expect(mocks.apiGet).toHaveBeenCalledWith(
      '/api/v1/notificaciones?page=3&pageSize=5',
    );
  });

  it('usa page y pageSize por defecto', async () => {
    mocks.apiGet.mockResolvedValue({ items: [], totalRecords: 0 });

    await listarNotificaciones();

    expect(mocks.apiGet).toHaveBeenCalledWith(
      '/api/v1/notificaciones?page=1&pageSize=20',
    );
  });

  it('consulta el contador de no leídas', async () => {
    mocks.apiGet.mockResolvedValue({ noLeidas: 2 });

    await contarNoLeidas();

    expect(mocks.apiGet).toHaveBeenCalledWith(
      '/api/v1/notificaciones/no-leidas/count',
    );
  });

  it('marca una notificación como leída y todas', async () => {
    mocks.apiPost.mockResolvedValue(undefined);

    await marcarLeida(7);
    await marcarTodas();

    expect(mocks.apiPost).toHaveBeenNthCalledWith(
      1,
      '/api/v1/notificaciones/7/leer',
    );
    expect(mocks.apiPost).toHaveBeenNthCalledWith(
      2,
      '/api/v1/notificaciones/leer-todas',
    );
  });

  it('lee y guarda preferencias con el canal in-app', async () => {
    mocks.apiGet.mockResolvedValue({ diasAntes: [3], alcance: 'seguidas' });
    mocks.apiPut.mockResolvedValue({ diasAntes: [1], alcance: 'todas' });

    await obtenerPreferencia();
    await guardarPreferencia([1], 'todas');

    expect(mocks.apiGet).toHaveBeenCalledWith(
      '/api/v1/notificaciones/preferencias',
    );
    expect(mocks.apiPut).toHaveBeenCalledWith(
      '/api/v1/notificaciones/preferencias',
      { diasAntes: [1], alcance: 'todas', canal: 'in-app' },
    );
  });
});
