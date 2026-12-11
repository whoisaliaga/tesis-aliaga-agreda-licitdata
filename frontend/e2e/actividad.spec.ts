import { expect, test } from './fixtures';
import { abrirLicitacion, opcionesSelect } from './helpers';

test.describe('actividad de los usuarios', () => {
  test('el administrador ve lo que hizo cada usuario', async ({ page }) => {
    // Abrir un proceso es una acción auditada: la bitácora tiene que mostrarla.
    await abrirLicitacion(page, 'QA-OPEN-001');
    await page.goto('/admin/actividad');

    await expect(page.getByRole('heading', { name: 'Actividad de los usuarios' })).toBeVisible();
    await expect(page.getByRole('cell', { name: 'Consultó un proceso' }).first()).toBeVisible();
    await expect(page.getByText('codigo: QA-OPEN-001').first()).toBeVisible();
  });

  test('filtra por usuario', async ({ page }) => {
    await abrirLicitacion(page, 'QA-OPEN-001');
    await page.goto('/admin/actividad');

    await page.getByPlaceholder('Buscar por correo').fill('qa-admin@licitdata.test');
    await page.waitForTimeout(800);

    const filas = page.locator('tbody tr');
    await expect(filas.first()).toBeVisible();
    await expect(filas.getByText('qa-admin@licitdata.test').first()).toBeVisible();
  });

  test('explica cómo funciona el registro', async ({ page }) => {
    await page.goto('/admin/actividad');
    await page.getByRole('button', { name: 'Cómo funciona' }).click();

    await expect(page.getByRole('dialog', { name: 'Cómo funciona el registro de actividad' })).toBeVisible();
    await expect(page.getByText('Los registros se conservan 180 días')).toBeVisible();
  });

  test('filtra por acción', async ({ page }) => {
    await abrirLicitacion(page, 'QA-OPEN-001');
    await page.goto('/admin/actividad');

    await page.locator('.ant-select').filter({ hasText: 'Todas las acciones' }).first().click();
    await opcionesSelect(page).filter({ hasText: 'Consultó un proceso' }).first().click();
    await page.waitForTimeout(800);

    const filas = page.locator('tbody tr');
    await expect(filas.first()).toBeVisible();
    await expect(filas.getByText('Consultó un proceso').first()).toBeVisible();
  });
});

test.describe('actividad de los usuarios (permisos)', () => {
  test.use({ rol: 'analista' });

  test('un analista no llega a la actividad', async ({ page }) => {
    await page.goto('/admin/actividad');

    // El rol mínimo no entra: la ruta devuelve 403 y el frontend no la muestra.
    await expect(page.getByRole('heading', { name: 'Actividad de los usuarios' })).toHaveCount(0);
  });
});
