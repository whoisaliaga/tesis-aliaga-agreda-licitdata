import { expect, test } from '@playwright/test';

import { cerrarSesion } from './helpers';

test.describe('sin sesión', () => {

  test('protege las rutas privadas', async ({ page }) => {
    await page.goto('/licitaciones');

    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByRole('heading', { name: 'Iniciar sesión' })).toBeVisible();
  });

  test('rechaza credenciales inválidas', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Email').fill('qa-admin@licitdata.test');
    await page.getByLabel('Contraseña').fill('ClaveIncorrecta2026!');
    await page.getByRole('button', { name: 'Entrar' }).click();

    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page).toHaveURL(/\/login/);
  });

  test('inicia sesión y cierra sesión', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('Email').fill('qa-analista@licitdata.test');
    await page.getByLabel('Contraseña').fill('QaClave2026!');
    await page.getByRole('button', { name: 'Entrar' }).click();

    await expect(page.getByTestId('user-menu')).toBeVisible();
    await expect(page).not.toHaveURL(/\/login/);

    await cerrarSesion(page);
  });
});

test('mantiene la sesión al recargar', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email').fill('qa-admin@licitdata.test');
  await page.getByLabel('Contraseña').fill('QaClave2026!');
  await page.getByRole('button', { name: 'Entrar' }).click();
  await expect(page.getByTestId('user-menu')).toBeVisible();

  await page.reload();

  await expect(page.getByTestId('user-menu')).toBeVisible();
  await expect(page).not.toHaveURL(/\/login/);
});
