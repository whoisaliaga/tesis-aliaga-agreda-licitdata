import { expect, test } from './fixtures';

test.use({ rol: 'analista' });

test.describe('notificaciones', () => {
  test('lista la alerta de cierre y la marca como leída', async ({ page }) => {
    await page.goto('/notificaciones');

    await expect(page.getByRole('heading', { name: 'Notificaciones' })).toBeVisible();
    await expect(page.getByText(/Cierra en 3 días/)).toBeVisible();
    await expect(page.getByText('QA-FOLLOW-002', { exact: true })).toBeVisible();
    await expect(page.getByText('Nueva', { exact: true })).toBeVisible();

    await page.getByRole('button', { name: 'Marcar todas como leídas' }).click();

    await expect(page.getByText('Leída', { exact: true })).toBeVisible();
  });
});
