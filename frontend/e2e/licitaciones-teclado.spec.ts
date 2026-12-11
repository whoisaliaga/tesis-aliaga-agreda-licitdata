import { expect, test } from './fixtures';
import { esperarListado } from './helpers';

test.describe('licitaciones: atajos de teclado', () => {
  test('"/" enfoca el buscador', async ({ page }) => {
    await page.goto('/licitaciones');
    await esperarListado(page);

    await page.keyboard.press('/');

    await expect(page.getByPlaceholder(/Buscar por nombre, entidad, código/)).toBeFocused();
  });

  test('j/k mueven la fila activa y Enter abre el detalle', async ({ page }) => {
    await page.goto('/licitaciones');
    await esperarListado(page);

    await page.keyboard.press('j');
    await expect(page.locator('tr.row-selected')).toHaveCount(1);
    await page.keyboard.press('j');
    await page.keyboard.press('k');
    await expect(page.locator('tr.row-selected')).toHaveCount(1);

    await page.keyboard.press('Enter');
    await expect(page.getByRole('dialog')).toBeVisible();
  });

  test('los atajos no se disparan al escribir en el buscador', async ({ page }) => {
    await page.goto('/licitaciones');
    await esperarListado(page);

    const buscador = page.getByPlaceholder(/Buscar por nombre, entidad, código/);
    await buscador.click();
    await page.keyboard.type('jjk');

    await expect(buscador).toHaveValue('jjk');
    await expect(page.locator('tr.row-selected')).toHaveCount(0);
  });
});
