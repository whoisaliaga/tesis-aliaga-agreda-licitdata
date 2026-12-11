import { expect, test } from './fixtures';

test.describe('criterios de vigilancia', () => {
  test('muestra las bandas, las palabras clave y descarta cambios', async ({ page }) => {
    await page.goto('/admin/vigilancia');

    await expect(page.getByRole('heading', { name: 'Criterios de vigilancia' })).toBeVisible();
    await expect(page.getByText('Revisa la IA')).toBeVisible();

    await page.getByRole('textbox', { name: 'Nueva palabra clave' }).fill('Prueba E2E');
    await page.getByRole('button', { name: 'Agregar' }).click();
    await expect(page.getByText('prueba e2e', { exact: true })).toBeVisible();
    await expect(page.getByText('Tienes cambios sin guardar')).toBeVisible();

    await page.getByRole('button', { name: 'Descartar' }).click();
    await expect(page.getByText('prueba e2e', { exact: true })).toHaveCount(0);
  });
});

test.describe('criterios de vigilancia (permisos)', () => {
  test.use({ rol: 'analista' });

  test('un analista no llega a los criterios', async ({ page }) => {
    await page.goto('/admin/vigilancia');

    await expect(page.getByRole('heading', { name: 'Criterios de vigilancia' })).toHaveCount(0);
  });
});
