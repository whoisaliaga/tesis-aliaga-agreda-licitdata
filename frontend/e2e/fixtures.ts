import { test as base, expect } from '@playwright/test';

export const CUENTAS = {
  admin: { email: 'qa-admin@licitdata.test', password: 'QaClave2026!' },
  analista: { email: 'qa-analista@licitdata.test', password: 'QaClave2026!' },
} as const;

export type Rol = keyof typeof CUENTAS;

/**
 * Cada prueba inicia sesión con una sesión nueva. El refresh token es de un solo uso,
 * así que compartir `storageState` entre pruebas invalidaría la sesión en la segunda.
 */
export const test = base.extend<{ rol: Rol }>({
  rol: ['admin', { option: true }],
  context: async ({ context, baseURL, rol }, use) => {
    const respuesta = await context.request.post(`${baseURL}/api/v1/auth/login`, {
      data: CUENTAS[rol],
    });
    if (!respuesta.ok()) {
      throw new Error(`No fue posible iniciar sesión como ${rol}: ${respuesta.status()}`);
    }
    const { accessToken } = (await respuesta.json()) as { accessToken: string };
    await use(context);
    await restaurarSeguimiento(context, baseURL as string, rol, accessToken);
  },
});

/**
 * Deja el seguimiento como lo siembra `qa_seed.py`, para que ninguna prueba dependa
 * del orden: QA-OPEN-001 sin seguir y QA-FOLLOW-002 seguida por el usuario QA.
 */
async function restaurarSeguimiento(
  context: import('@playwright/test').BrowserContext,
  baseURL: string,
  rol: Rol,
  token: string,
) {
  const headers = { Authorization: `Bearer ${token}` };
  try {
    await context.request.delete(`${baseURL}/api/v1/licitaciones/QA-OPEN-001/seguimiento`, { headers });
    if (rol === 'analista') {
      await context.request.put(`${baseURL}/api/v1/licitaciones/QA-FOLLOW-002/seguimiento`, { headers });
    }
  } catch {
    // la limpieza es de mejor esfuerzo: el seed global recrea el estado en la siguiente corrida
  }
}

export { expect };
