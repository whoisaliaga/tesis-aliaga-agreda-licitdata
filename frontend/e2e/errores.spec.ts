import { expect, test } from './fixtures';
import { mockApi } from './helpers';

test.describe('estados negativos de la API', () => {
  test('un 500 en el listado muestra un estado de error y no rompe la página', async ({ page }) => {
    await mockApi(page, /\/api\/v1\/licitaciones\?/, { status: 500 });
    await page.goto('/licitaciones');

    await expect(page.getByRole('heading', { name: 'Licitaciones' })).toBeVisible();
    await expect(page.getByTestId('empty-state').getByText('No fue posible cargar')).toBeVisible();
  });

  test('con la red caída el listado informa el error de conexión', async ({ page }) => {
    await mockApi(page, /\/api\/v1\/licitaciones\?/, 'abort');
    await page.goto('/licitaciones');

    await expect(page.getByTestId('empty-state')).toContainText(/No fue posible/);
  });

  test('una sesión que no se puede refrescar vuelve al login', async ({ page }) => {
    await page.goto('/licitaciones');
    await expect(page.getByTestId('user-menu')).toBeVisible();

    await mockApi(page, /\/api\/v1\/auth\/refresh/, { status: 401 });
    await mockApi(page, /\/api\/v1\/licitaciones\?/, { status: 401 });
    await page.getByTestId('kpi-en-curso').click();

    await expect(page).toHaveURL(/\/login/);
  });

  test('un 403 en administración no deja la página en blanco', async ({ page }) => {
    await mockApi(page, /\/api\/v1\/admin\/usuarios/, { status: 403 });
    await page.goto('/admin/usuarios');

    await expect(page.getByRole('heading', { name: 'Usuarios' })).toBeVisible();
    await expect(page.getByText(/No hay usuarios|permiso|prohibido|No fue posible/i).first()).toBeVisible();
  });

  test('exportar el CSV con error avisa al usuario', async ({ page }) => {
    await page.goto('/licitaciones');
    await mockApi(page, /\/api\/v1\/licitaciones\/export/, { status: 500 });

    await page.getByRole('button', { name: 'Exportar CSV' }).click();

    await expect(page.locator('.ant-message-error, [role="alert"]').first()).toBeVisible();
  });

  test('error al cargar el detalle muestra mensaje en el panel', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-OPEN-001');
    await mockApi(page, /\/api\/v1\/licitaciones\/QA-OPEN-001$/, { status: 500 });

    await page.getByTestId('row-QA-OPEN-001').click();

    await expect(page.getByRole('dialog')).toContainText(/No fue posible|Error/);
  });
});
