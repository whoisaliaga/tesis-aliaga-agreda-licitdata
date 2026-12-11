import { expect, test } from './fixtures';
import { opcionesSelect } from './helpers';

test.describe('administración', () => {
  test('lista los usuarios existentes', async ({ page }) => {
    await page.goto('/admin/usuarios');

    await expect(page.getByRole('heading', { name: 'Usuarios' })).toBeVisible();
    await expect(page.getByText('qa-analista@licitdata.test')).toBeVisible();
    await expect(page.getByText('qa-admin@licitdata.test')).toBeVisible();
    await expect(page.getByText('qa-usuario@licitdata.test')).toHaveCount(0);
  });

  test('muestra los proveedores y los modelos de cada uno', async ({ page }) => {
    await page.goto('/admin/config-ia');

    await expect(page.getByRole('heading', { name: 'Configuración de IA' })).toBeVisible();
    await expect(page.getByRole('radio', { name: /MiniMax/ })).toBeVisible();
    await expect(page.getByText('https://api.minimax.io/v1')).toBeVisible();
    await expect(
      page.locator('input[placeholder="https://api.openai.com/v1"]'),
    ).toHaveCount(0);

    await expect(page.getByRole('radio', { name: /LLMAPI/ })).toBeVisible();
    await expect(page.getByRole('radio', { name: /OpenRouter/ })).toBeVisible();

    // Al elegir otro proveedor, el modelo y el endpoint cambian con él.
    await page.getByRole('radio', { name: /LLMAPI/ }).click();
    await expect(page.getByText('https://api.llmapi.ai/v1')).toBeVisible();
    await page.getByRole('combobox', { name: 'Modelo' }).click();
    const opciones = opcionesSelect(page);
    await expect(opciones.filter({ hasText: 'gemma-4-31b-it' })).toBeVisible();
    await expect(opciones.filter({ hasText: 'deepseek-v4.1-flash-1017' })).toBeVisible();
  });

  test('muestra la auditoría de accesos', async ({ page }) => {
    await page.goto('/admin/logs');

    await expect(page.getByRole('heading', { name: 'Auditoría de accesos' })).toBeVisible();
  });

  test('muestra la página de sincronización', async ({ page }) => {
    await page.goto('/admin/sincronizacion');

    await expect(page.getByRole('heading', { name: 'Sincronización con SECOP' })).toBeVisible();
    await expect(page.getByRole('button', { name: /Sincronizar ahora/ })).toBeVisible();
  });
});
