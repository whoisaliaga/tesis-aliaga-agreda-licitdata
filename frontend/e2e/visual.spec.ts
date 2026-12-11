import { expect, test } from './fixtures';
import { abrirLicitacion, esperarListado } from './helpers';

/** Regresión visual. Se ejecuta con E2E_VISUAL=1 y baselines propias del entorno de CI. */
const FECHA_FIJA = new Date('2026-10-26T12:00:00-05:00');

for (const tema of ['light', 'dark'] as const) {
  test.describe(`visual (${tema})`, () => {
    test.beforeEach(async ({ page }) => {
      await page.clock.setFixedTime(FECHA_FIJA);
      await page.emulateMedia({ colorScheme: tema, reducedMotion: 'reduce' });
    });

    test('login', async ({ page, context }) => {
      await context.clearCookies();
      await page.goto('/login');
      await expect(page.getByRole('heading', { name: 'Iniciar sesión' })).toBeVisible();

      await expect(page).toHaveScreenshot(`login-${tema}.png`);
    });

    test('listado de licitaciones', async ({ page }) => {
      await page.goto('/licitaciones?search=QA-OPEN');
      await esperarListado(page);

      await expect(page).toHaveScreenshot(`licitaciones-${tema}.png`, {
        mask: [page.locator('.kpi__value')],
      });
    });

    test('detalle de licitación', async ({ page }) => {
      const drawer = await abrirLicitacion(page, 'QA-OPEN-001');
      await expect(drawer.getByTestId('timeline')).toBeVisible();

      await expect(drawer).toHaveScreenshot(`detalle-${tema}.png`, {
        mask: [drawer.getByTestId('timeline')],
      });
    });

    test('catálogos', async ({ page }) => {
      await page.goto('/catalogos');
      await expect(page.getByTestId('page-title')).toBeVisible();
      await page.waitForLoadState('networkidle');

      await expect(page).toHaveScreenshot(`catalogos-${tema}.png`);
    });
  });
}
