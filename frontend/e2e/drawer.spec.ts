import { expect, test } from './fixtures';
import { abrirLicitacion } from './helpers';

test.describe('detalle de licitación', () => {
  test('muestra solo el resumen y la línea de tiempo del plazo', async ({ page }) => {
    const drawer = await abrirLicitacion(page, 'QA-OPEN-001');

    await expect(drawer.getByRole('tab')).toHaveCount(0);
    await expect(drawer.getByTestId('timeline')).toBeVisible();
    await expect(drawer.getByText(/% del plazo/)).toBeVisible();
  });

  test('Esc cierra el detalle', async ({ page }) => {
    await abrirLicitacion(page, 'QA-OPEN-001');

    await page.keyboard.press('Escape');

    await expect(page.getByRole('dialog')).toHaveCount(0);
  });

  test('navega al proceso anterior y siguiente sin cerrar', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-BULK&sortBy=codigo_externo&sortDir=asc');
    await page.getByTestId('row-QA-BULK-002').click();
    const drawer = page.getByRole('dialog');
    await expect(drawer).toBeVisible();

    const codigoInicial = await drawer.locator('.detail-title').innerText();
    const siguiente = drawer.getByRole('button', { name: 'Siguiente' });
    const anterior = drawer.getByRole('button', { name: 'Anterior' });

    // Con dos procesos QA abiertos, uno de los dos sentidos siempre está disponible.
    const [ida, vuelta] = (await siguiente.isEnabled()) ? [siguiente, anterior] : [anterior, siguiente];
    await expect(ida).toBeEnabled();
    await ida.click();
    await expect(drawer.locator('.detail-title')).not.toHaveText(codigoInicial);
    await expect(vuelta).toBeEnabled();
    await vuelta.click();
    await expect(drawer.locator('.detail-title')).toHaveText(codigoInicial);
  });
});
