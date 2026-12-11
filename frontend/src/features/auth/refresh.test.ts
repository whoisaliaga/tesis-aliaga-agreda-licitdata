import { afterEach, describe, expect, it, vi } from 'vitest';

import { refreshSession } from './api';

function jsonResponse(body: unknown) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });
}

afterEach(() => vi.unstubAllGlobals());

describe('refreshSession single-flight', () => {
  it('dos llamadas concurrentes hacen un solo POST /refresh', async () => {
    let resolver: (() => void) | undefined;
    const fetchMock = vi.fn(
      () =>
        new Promise<Response>((resolve) => {
          resolver = () =>
            resolve(
              jsonResponse({
                accessToken: 'nuevo',
                usuario: {
                  id: 'u1',
                  email: 'a@b.com',
                  nombre: 'A',
                  rol: 'analista',
                  activo: true,
                },
              }),
            );
        }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const primera = refreshSession();
    const segunda = refreshSession();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    resolver?.();
    const [a, b] = await Promise.all([primera, segunda]);
    expect(a.accessToken).toBe('nuevo');
    expect(b.accessToken).toBe('nuevo');
  });
});
