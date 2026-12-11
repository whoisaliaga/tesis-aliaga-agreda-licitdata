import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  ApiError,
  apiGet,
  apiPost,
  setAccessToken,
  setRefreshHandler,
  setSessionExpiredHandler,
} from './client';

afterEach(() => {
  vi.unstubAllGlobals();
  setAccessToken(null);
  setRefreshHandler(null);
  setSessionExpiredHandler(null);
});

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('apiGet', () => {
  it('adjunta el access token en memoria', async () => {
    setAccessToken('token-123');
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ ok: true }));
    vi.stubGlobal('fetch', fetchMock);

    await apiGet('/api/v1/catalogos');

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/catalogos',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token-123' }),
        credentials: 'include',
      }),
    );
  });

  it('traduce el envelope de error a ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          { error: { code: 'not_found', message: 'No existe', details: { id: 7 } } },
          404,
        ),
      ),
    );

    const error = await apiGet('/api/v1/nada').catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 404,
      code: 'not_found',
      message: 'No existe',
      details: { id: 7 },
    });
  });

  it('normaliza fallos de red como status 0', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('fetch failed')));

    const error = await apiGet('/api/v1/catalogos').catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 0, code: 'network_error' });
  });

  it('ante un 401 refresca una vez y reintenta', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ error: { code: 'unauthorized', message: 'x' } }, 401))
      .mockResolvedValueOnce(jsonResponse({ valor: 42 }));
    vi.stubGlobal('fetch', fetchMock);
    const refresco = vi.fn().mockResolvedValue('nuevo-token');
    setRefreshHandler(refresco);

    await expect(apiGet('/api/v1/protegido')).resolves.toEqual({ valor: 42 });
    expect(refresco).toHaveBeenCalledTimes(1);
  });

  it('si el refresco falla notifica sesión expirada', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ error: { code: 'unauthorized', message: 'x' } }, 401)),
    );
    const expirada = vi.fn();
    setRefreshHandler(vi.fn().mockResolvedValue(null));
    setSessionExpiredHandler(expirada);

    await expect(apiGet('/api/v1/protegido')).rejects.toBeInstanceOf(ApiError);
    expect(expirada).toHaveBeenCalledTimes(1);
  });

  it('no intenta refrescar en las rutas de auth', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ error: { code: 'invalid_credentials', message: 'x' } }, 401));
    vi.stubGlobal('fetch', fetchMock);
    const refresco = vi.fn();
    setRefreshHandler(refresco);

    await expect(
      apiPost('/api/v1/auth/login', { email: 'a@b.com', password: 'x' }),
    ).rejects.toBeInstanceOf(ApiError);
    expect(refresco).not.toHaveBeenCalled();
  });
});
