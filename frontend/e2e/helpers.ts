import { expect, type Page } from '@playwright/test';

import { CUENTAS } from './fixtures';

/** Abre el listado, busca por código y abre el drawer de detalle. */
export async function abrirLicitacion(page: Page, codigo: string) {
  await page.goto('/licitaciones');
  const buscador = page.getByPlaceholder(/Buscar por nombre, entidad, código/);
  await buscador.fill(codigo);
  await buscador.press('Enter');

  const fila = page.getByTestId(`row-${codigo}`).first();
  await expect(fila).toBeVisible();
  await fila.click();

  const drawer = page.getByRole('dialog');
  await expect(drawer).toBeVisible();
  return drawer;
}

export async function cerrarSesion(page: Page) {
  await page.getByTestId('user-menu').click();
  await page.getByText('Cerrar sesión', { exact: true }).click();
  await expect(page).toHaveURL(/\/login/);
}

export const PASSWORD_QA = 'QaClave2026!';

/** Inicia sesión por la UI (para pruebas que parten del login). */
export async function loginPorUi(page: Page, email: string, password = PASSWORD_QA) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Contraseña').fill(password);
  await page.getByRole('button', { name: 'Entrar' }).click();
  // El menú de usuario solo existe con sesión iniciada: es la señal de que la
  // autenticación terminó y se puede navegar.
  await page.getByTestId('user-menu').waitFor({ state: 'visible', timeout: 15000 });
}

/** Espera a que el listado de licitaciones termine de cargar. */
export async function esperarListado(page: Page) {
  await expect(page.getByRole('heading', { name: 'Licitaciones' })).toBeVisible();
  await expect(page.getByRole('row').nth(1)).toBeVisible();
}

/** Responde una ruta de la API con un cuerpo o un error fijo (estados negativos). */
export async function mockApi(
  page: Page,
  patron: string | RegExp,
  respuesta: { status: number; body?: unknown } | 'abort',
) {
  await page.route(patron, (ruta) => {
    if (respuesta === 'abort') return ruta.abort('failed');
    return ruta.fulfill({
      status: respuesta.status,
      contentType: 'application/json',
      body: JSON.stringify(respuesta.body ?? { error: { code: 'mock', message: 'Error simulado' } }),
    });
  });
}

/**
 * Opciones visibles de un Select de Ant Design. El árbol de accesibilidad duplica cada opción
 * en una lista oculta, por eso se acota al desplegable real.
 */
export function opcionesSelect(page: Page) {
  return page.locator('.ant-select-dropdown:visible .ant-select-item-option');
}

/**
 * Abre la vista de Análisis de un proceso. No se navega dos veces: el refresh
 * token es de un solo uso y una segunda carga puede dejar la sesión sin token.
 */
export async function abrirAnalisis(page: Page, codigo: string) {
  await page.goto(`/analisis?licitacion=${codigo}`);

  const encabezado = page.getByRole('heading', { name: 'Análisis' });
  const sesionCerrada = page.getByRole('heading', { name: 'Iniciar sesión' });

  const estado = await Promise.race([
    encabezado.waitFor({ state: 'visible', timeout: 8000 }).then(() => 'analisis'),
    sesionCerrada.waitFor({ state: 'visible', timeout: 8000 }).then(() => 'login'),
  ]).catch(() => 'timeout');

  if (estado !== 'analisis') {
    // El refresh token es de un solo uso: dos rotaciones en paralelo pueden
    // invalidarlo y dejar la página sin sesión. Se entra por la interfaz.
    await loginPorUi(page, CUENTAS.admin.email);
    await page.goto(`/analisis?licitacion=${codigo}`);
  }

  await encabezado.waitFor({ state: 'visible', timeout: 15000 });
}

/**
 * Va a la pestaña de fuentes. Sin IA la vista no tiene pestañas: los paneles
 * aparecen sueltos y la función no hace nada.
 */
export async function irAFuentes(page: Page) {
  const tab = page.getByRole('tab', { name: 'Fuentes' });
  await tab.waitFor({ state: 'visible', timeout: 20000 }).catch(() => undefined);
  if (await tab.count()) {
    await tab.click();
  }
}

/** Expande un panel colapsable de la vista de fuentes. */
export async function abrirPanel(page: Page, panel: string) {
  // Las pestañas inactivas de Ant Design siguen en el DOM: solo se toma la
  // cabecera visible del panel pedido.
  const cabecera = page
    .locator('.ant-collapse-header:visible')
    .filter({ hasText: panel })
    .first();
  await cabecera.click();
  await expect(cabecera).toBeVisible();
}
