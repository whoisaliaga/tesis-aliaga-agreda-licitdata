import { expect, test } from './fixtures';
import { opcionesSelect } from './helpers';

test.use({ rol: 'analista' });

test.describe('perfil', () => {
  test('edita cargo, teléfono y biografía', async ({ page }) => {
    await page.goto('/perfil');
    await expect(page.getByRole('heading', { name: 'QA Analista' })).toBeVisible();

    await page.getByRole('button', { name: 'Editar perfil' }).click();
    const modal = page.getByRole('dialog');
    await modal.getByLabel('Cargo').fill('Gerente de Tecnología QA');
    await modal.getByLabel('Teléfono').fill('+57 300 111 2233');
    await modal.getByLabel('Biografía').fill('Perfil actualizado por la suite E2E.');
    await modal.getByRole('button', { name: 'Guardar' }).click();

    await expect(page.getByText('Perfil actualizado', { exact: true })).toBeVisible();
    await expect(page.getByText('Gerente de Tecnología QA')).toBeVisible();
    await expect(page.getByTestId('profile-bio')).toContainText('Perfil actualizado por la suite E2E.');

    await page.reload();
    await expect(page.getByText('Gerente de Tecnología QA')).toBeVisible();
  });

  test('sube y elimina la foto de perfil', async ({ page }) => {
    await page.goto('/perfil');
    await page
      .getByTestId('avatar-actions')
      .locator('input[type="file"]')
      .setInputFiles('e2e/fixtures/avatar.png');

    await expect(page.getByText('Foto actualizada')).toBeVisible();

    await page.getByTestId('avatar-actions').getByRole('button').last().click();
    await expect(page.getByText('Foto eliminada')).toBeVisible();
  });

  test('guarda las preferencias de alertas', async ({ page }) => {
    await page.goto('/perfil');
    await page.getByRole('tab', { name: 'Alertas de cierre' }).click();

    await expect(page.getByText('Avisarme')).toBeVisible();
    await page.getByRole('combobox').click();
    await opcionesSelect(page).filter({ hasText: 'Solo seguidas' }).click();
    await page.getByRole('button', { name: 'Guardar alertas' }).click();

    await expect(page.getByText('Alertas actualizadas')).toBeVisible();

    await page.reload();
    await page.getByRole('tab', { name: 'Alertas de cierre' }).click();
    await expect(
      page.getByRole('tabpanel').getByText('Solo seguidas', { exact: true }),
    ).toBeVisible();
  });

  test('lista las sesiones activas y marca la actual', async ({ page }) => {
    await page.goto('/perfil');
    await page.getByRole('tab', { name: 'Seguridad' }).click();

    const sesiones = page.getByTestId('sesiones');
    await expect(sesiones.getByText('Sesiones activas')).toBeVisible();
    await expect(sesiones.getByText('Esta sesión')).toBeVisible();
  });
});
