import { expect, test } from '@playwright/test';

test.describe('recuperación gestionada por administrador', () => {
  test('el login abre el modal de recuperación', async ({ page }) => {
    await page.goto('/login');

    await expect(page.locator('.brand-logos__wordmark')).toHaveText('LicitData');
    await expect(page.getByAltText(/Agencia Nacional/)).toBeVisible();
    await page.getByRole('button', { name: 'Olvidé mi contraseña' }).click();

    const modal = page.getByRole('dialog');
    await expect(modal.getByText('Recuperar acceso')).toBeVisible();
    await expect(
      modal.getByText(/la gestiona un administrador/i),
    ).toBeVisible();
    await expect(modal.getByText(/no se envían contraseñas por correo/i)).toBeVisible();
  });

  test('un reset sin token muestra enlace inválido', async ({ page }) => {
    await page.goto('/reset-password');

    await expect(page.getByText('Enlace inválido')).toBeVisible();
  });

  test('un reset exige al menos 12 caracteres', async ({ page }) => {
    await page.goto('/reset-password?token=token-falso');
    await page.getByLabel(/Nueva contraseña/).first().fill('corta');
    await page.getByRole('button', { name: /Cambiar|Guardar|Actualizar/ }).click();

    await expect(page.getByText('Debe tener al menos 12 caracteres')).toBeVisible();
  });

  test('un token inválido muestra error y no cambia nada', async ({ page }) => {
    await page.goto('/reset-password?token=token-falso');
    await page.getByLabel(/Nueva contraseña/).first().fill('UnaClaveMuyLarga2026!');
    const confirmar = page.getByLabel(/Confirmar/);
    if (await confirmar.count()) await confirmar.fill('UnaClaveMuyLarga2026!');
    await page.getByRole('button', { name: /Cambiar|Guardar|Actualizar/ }).click();

    await expect(page.getByRole('alert')).toBeVisible();
  });
});

test.describe('login: navegación e información', () => {
  test('los enlaces del encabezado abren su información', async ({ page }) => {
    await page.goto('/login');

    for (const [boton, titulo] of [
      ['Cómo funciona', 'Cómo funciona'],
      ['Ayuda', 'Ayuda'],
      ['Acerca de', /Acerca de/],
    ] as const) {
      await page.getByRole('navigation', { name: 'Información' }).getByRole('button', { name: boton }).click();
      await expect(page.getByRole('dialog').getByText(titulo).first()).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(page.getByRole('dialog')).toHaveCount(0);
    }
  });

  test('no muestra créditos de un equipo creador', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'Iniciar sesión' })).toBeVisible();

    await expect(page.getByText(/Creado por/)).toHaveCount(0);
  });
});
