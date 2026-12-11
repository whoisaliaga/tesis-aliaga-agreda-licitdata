import { expect, test } from './fixtures';
import { esperarListado } from './helpers';

test.describe('móvil (375px)', () => {
  test('el menú lateral se abre y se cierra con el botón del header', async ({ page }) => {
    await page.goto('/');
    const menu = page.locator('.app-sider');
    await expect(page.getByRole('button', { name: 'Abrir menú' })).toBeVisible();

    await page.getByRole('button', { name: 'Abrir menú' }).click();
    await expect(menu.getByText('Licitaciones', { exact: true })).toBeVisible();

    await menu.getByText('Catálogos', { exact: true }).click();
    await expect(page).toHaveURL(/\/catalogos/);
  });

  test('la página no tiene scroll horizontal', async ({ page }) => {
    for (const ruta of ['/', '/licitaciones', '/perfil']) {
      await page.goto(ruta);
      await expect(page.getByTestId('page-title')).toBeVisible();
      await page.waitForLoadState('networkidle');
      const desborda = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      );
      expect(desborda, `scroll horizontal en ${ruta}`).toBe(false);
    }
  });

  test('los indicadores se apilan en dos columnas', async ({ page }) => {
    await page.goto('/licitaciones');
    await esperarListado(page);

    const a = await page.getByTestId('kpi-abiertas').boundingBox();
    const b = await page.getByTestId('kpi-en-curso').boundingBox();
    const c = await page.getByTestId('kpi-seguidas').boundingBox();

    // Misma fila: la diferencia vertical debe ser una fracción de la tarjeta,
    // no un par de píxeles exactos (el ajuste de fuente puede moverla un poco).
    const altura = a!.height;
    expect(Math.abs(a!.y - b!.y)).toBeLessThan(altura / 2);
    expect(c!.y).toBeGreaterThan(a!.y + altura / 2);
  });

  test('el buscador y los filtros son usables con controles de 40px', async ({ page }) => {
    await page.goto('/licitaciones');
    const filtros = page.getByRole('button', { name: /Filtros$/ }).first();
    const caja = await filtros.boundingBox();

    expect(caja!.height).toBeGreaterThanOrEqual(36);
    await filtros.click();
    await expect(page.getByTestId('filtros-avanzados')).toBeVisible();
  });

  test('el nombre de la aplicación se ve en el menú móvil', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('button', { name: 'Abrir menú' }).click();

    await expect(page.locator('.app-sider .brand-block__name')).toHaveText('LicitData');
    await expect(page.locator('.app-sider .brand-block__name')).toBeVisible();
  });
});
