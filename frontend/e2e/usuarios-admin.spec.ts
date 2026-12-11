import { expect, test } from './fixtures';

test.describe('administración de usuarios', () => {
  test('busca un usuario por email', async ({ page }) => {
    await page.goto('/admin/usuarios');
    await page.getByPlaceholder('Buscar por email o nombre').fill('qa-analista');
    await page.getByPlaceholder('Buscar por email o nombre').press('Enter');

    await expect(page.getByText('qa-analista@licitdata.test')).toBeVisible();
    await expect(page.getByText('qa-usuario@licitdata.test')).toHaveCount(0);
  });

  test('el rol usuario ya no aparece entre las opciones', async ({ page }) => {
    await page.goto('/admin/usuarios');
    await page.getByRole('button', { name: /Nuevo usuario/ }).click();
    const modal = page.getByRole('dialog');

    await modal.getByLabel('Rol').click();
    const opciones = page.locator('.ant-select-dropdown .ant-select-item-option');

    await expect(opciones.filter({ hasText: 'Analista' })).toHaveCount(1);
    await expect(opciones.filter({ hasText: 'Admin' })).toHaveCount(2);
    await expect(opciones.filter({ hasText: 'Usuario' })).toHaveCount(0);
  });

  test('valida el formulario de nuevo usuario', async ({ page }) => {
    await page.goto('/admin/usuarios');
    await page.getByRole('button', { name: /Nuevo usuario/ }).click();
    const modal = page.getByRole('dialog');

    await modal.getByLabel('Email').fill('correo-malo');
    await modal.getByLabel('Nombre').fill('Alguien');
    await modal.getByLabel('Contraseña temporal').fill('corta');
    await modal.getByRole('button', { name: 'Crear' }).click();

    await expect(modal.getByText('Email inválido')).toBeVisible();
    await expect(modal.getByText('Debe tener al menos 12 caracteres')).toBeVisible();
  });

  test('un usuario no puede cambiar su propio rol ni su estado', async ({ page }) => {
    await page.goto('/admin/usuarios');
    const fila = page.getByRole('row', { name: /qa-admin@licitdata.test/ });

    await expect(fila.getByRole('switch')).toBeDisabled();
    await expect(fila.getByRole('combobox')).toBeDisabled();
  });

  test('desactiva y reactiva a otro usuario', async ({ page }) => {
    await page.goto('/admin/usuarios');
    const fila = page.getByRole('row', { name: /qa-analista@licitdata.test/ });

    await fila.getByRole('switch').click();
    await expect(fila.getByText('Inactivo')).toBeVisible();

    await fila.getByRole('switch').click();
    await expect(fila.getByText('Activo')).toBeVisible();
  });

  test('genera un enlace de recuperación para otro usuario', async ({ page }) => {
    await page.goto('/admin/usuarios');
    const buscador = page.getByPlaceholder('Buscar por email o nombre');
    await buscador.fill('qa-analista');
    await buscador.press('Enter');

    const fila = page.getByRole('row', { name: /qa-analista@licitdata.test/ });
    await fila.getByRole('button', { name: /Restablecer contraseña/ }).click();

    const modal = page.getByRole('dialog');
    await expect(modal.getByText('Restablecer contraseña')).toBeVisible();
    await expect(modal.getByLabel('Nueva contraseña temporal')).toBeVisible();

    await modal.getByRole('button', { name: 'Generar enlace de recuperación' }).click();
    await expect(modal.locator('input[readonly]')).toHaveValue(/\/reset-password\?token=/);
  });

  test('la auditoría filtra por resultado', async ({ page }) => {
    await page.goto('/admin/logs');
    await expect(page.getByRole('heading', { name: 'Auditoría de accesos' })).toBeVisible();

    await page.getByText('Fallidos', { exact: true }).click();

    const filas = page.getByRole('row');
    await expect(filas.first()).toBeVisible();
    await expect(page.getByRole('row').getByText('Éxito', { exact: true })).toHaveCount(0);
  });
});
