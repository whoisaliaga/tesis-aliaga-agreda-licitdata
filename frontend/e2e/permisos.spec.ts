import { expect, test } from './fixtures';

test.use({ rol: 'analista' });

test.describe('permisos por rol', () => {
  test('un analista no accede a administración', async ({ page }) => {
    await page.goto('/admin/usuarios');

    await expect(page).toHaveURL(/\/licitaciones/);
    await expect(page.getByRole('heading', { name: 'Licitaciones' })).toBeVisible();
  });

  test('un analista sí accede a licitaciones y análisis', async ({ page }) => {
    await page.goto('/licitaciones');
    await expect(page.getByRole('heading', { name: 'Licitaciones' })).toBeVisible();

    await page.goto('/analisis?licitacion=QA-OPEN-001');
    await expect(page.getByRole('heading', { name: 'Análisis' })).toBeVisible();
  });
});
