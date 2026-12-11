import { expect, test } from './fixtures';
import { loginPorUi } from './helpers';

test.use({ rol: 'analista' });

test.describe('inicio', () => {
  test('el login lleva al panel de inicio con saludo y logos', async ({ page, context }) => {
    await context.clearCookies();
    await loginPorUi(page, 'qa-analista@licitdata.test');

    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole('heading', { name: /QA/ })).toBeVisible();
    await expect(page.locator('.brand-logos__wordmark').first()).toHaveText('LicitData');
    await expect(page.getByAltText(/Agencia Nacional de Contratación Pública/).first()).toBeVisible();
  });

  test('muestra los indicadores y las listas de procesos', async ({ page }) => {
    await page.goto('/');

    for (const kpi of ['abiertas', 'en-curso', 'seguidas', 'con-oferta-propia']) {
      await expect(page.getByTestId(`kpi-${kpi}`)).toBeVisible();
    }
    await expect(page.getByRole('heading', { name: 'Cierran pronto' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Mis seguidas' })).toBeVisible();
    await expect(page.locator('.home-list__row').first()).toBeVisible();
  });

  test('"Mis seguidas" lista el proceso que sigue el usuario', async ({ page }) => {
    await page.goto('/');

    const seguidas = page.locator('.home-card', { has: page.getByRole('heading', { name: 'Mis seguidas' }) });
    await expect(seguidas.getByText('Modernización de infraestructura y seguridad')).toBeVisible();
  });

  test('un indicador abre el listado con esa vista activa', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('kpi-seguidas').click();

    await expect(page).toHaveURL(/soloSeguidas=true/);
    await expect(page.getByTestId('kpi-seguidas')).toHaveAttribute('aria-pressed', 'true');
  });

  test('un proceso de la lista abre el listado filtrado por su código', async ({ page }) => {
    await page.goto('/');
    await page.locator('.home-list__row').first().click();

    await expect(page).toHaveURL(/\/licitaciones\?.*search=/);
  });
});
