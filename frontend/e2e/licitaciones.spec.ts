import { expect, test } from './fixtures';

import { abrirLicitacion } from './helpers';

test.describe('licitaciones', () => {
  test('busca, abre el detalle y muestra la información del proceso', async ({ page }) => {
    const drawer = await abrirLicitacion(page, 'QA-OPEN-001');

    await expect(drawer.getByText('Servicios gestionados de nube y ciberseguridad')).toBeVisible();
    await expect(drawer.getByText('QA-OPEN-001')).toBeVisible();
    await expect(drawer.getByRole('button', { name: 'Análisis' })).toBeVisible();
    await expect(drawer.getByText('Entidad', { exact: true })).toBeVisible();
    await expect(drawer.getByRole('link', { name: 'Ver en SECOP' })).toBeVisible();
  });

  test('sigue y deja de seguir un proceso', async ({ page }) => {
    const drawer = await abrirLicitacion(page, 'QA-OPEN-001');

    const seguir = drawer.getByRole('button', { name: /Seguir/ });
    await seguir.click();
    await expect(drawer.getByRole('button', { name: 'Siguiendo' })).toBeVisible();

    await drawer.getByRole('button', { name: 'Siguiendo' }).click();
    await expect(drawer.getByRole('button', { name: /Seguir/ })).toBeVisible();
  });

  test('exporta el listado a CSV', async ({ page }) => {
    await page.goto('/licitaciones');
    await expect(page.getByRole('heading', { name: 'Licitaciones' })).toBeVisible();

    const [descarga] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Exportar CSV' }).click(),
    ]);

    expect(descarga.suggestedFilename()).toBe('licitaciones.csv');
  });
});
