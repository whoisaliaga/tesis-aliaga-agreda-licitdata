import { expect, test } from './fixtures';

test.describe('rol analista', () => {
  test.use({ rol: 'analista' });

  test('no ve el grupo de administración ni accede a /admin', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByText('Trabajo', { exact: true })).toBeVisible();
    await expect(page.getByText('Administración', { exact: true })).toHaveCount(0);

    await page.goto('/admin/usuarios');
    await expect(page).toHaveURL(/\/licitaciones/);
  });

  test('las rutas inexistentes vuelven al inicio', async ({ page }) => {
    await page.goto('/ruta-que-no-existe');

    await expect(page).toHaveURL(/\/$/);
  });

  test('no ve las secciones de administración en el menú ni en la paleta', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByText('Administración', { exact: true })).toHaveCount(0);

    await page.getByTestId('cmdk-trigger').click();
    await expect(page.getByTestId('cmdk').getByText('Usuarios')).toHaveCount(0);
  });
});

test.describe('rol superadmin', () => {
  test('ve las tres secciones de administración', async ({ page }) => {
    await page.goto('/');

    for (const seccion of ['Usuarios', 'Auditoría', 'Configuración IA']) {
      await expect(page.locator('.app-menu').getByText(seccion, { exact: true })).toBeVisible();
    }
  });
});
