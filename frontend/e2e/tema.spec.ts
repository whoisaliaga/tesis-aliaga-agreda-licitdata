import { expect, test } from './fixtures';

const html = 'html';

test.describe('tema claro y oscuro', () => {
  test('alterna, cambia el fondo y persiste tras recargar', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'light' });
    await page.goto('/');
    await expect(page.locator(html)).toHaveAttribute('data-theme', 'light');

    await page.getByTestId('theme-toggle').click();
    await expect(page.locator(html)).toHaveAttribute('data-theme', 'dark');
    await expect
      .poll(async () => {
        const fondo = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
        const [r, g, b] = fondo.match(/\d+/g)!.map(Number);
        return r + g + b;
      })
      .toBeLessThan(90);

    await page.reload();
    await expect(page.locator(html)).toHaveAttribute('data-theme', 'dark');

    await page.getByTestId('theme-toggle').click();
    await expect(page.locator(html)).toHaveAttribute('data-theme', 'light');
  });

  test('respeta el esquema de color del sistema la primera vez', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'dark' });
    await page.goto('/');

    await expect(page.locator(html)).toHaveAttribute('data-theme', 'dark');
  });

  test('el logo SECOP sigue visible y legible en oscuro', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'dark' });
    await page.goto('/');

    const logo = page.getByAltText(/Agencia Nacional de Contratación Pública/).first();
    await expect(logo).toBeVisible();
    const fondoLogo = await logo.evaluate((el) => getComputedStyle(el.parentElement!).backgroundColor);
    expect(fondoLogo).toBe('rgb(255, 255, 255)');
  });
});
