import { expect, test } from './fixtures';
import { esperarListado } from './helpers';

test.describe('datos masivos (QA-BULK)', () => {
  test('pagina más de 20 procesos y conserva el total', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-BULK&pageSize=20&sortBy=codigo_externo&sortDir=asc');
    await esperarListado(page);

    await expect(page.getByText(/40 procesos/).first()).toBeVisible();
    await expect(page.getByTestId('row-QA-BULK-001')).toBeVisible();

    await page.getByRole('listitem', { name: '2', exact: true }).click();

    await expect(page).toHaveURL(/page=2/);
    await expect(page.getByTestId('row-QA-BULK-021')).toBeVisible();
  });

  test('los títulos largos se recortan a dos líneas', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-BULK-003');
    const titulo = page.getByTestId('row-QA-BULK-003').locator('.cell-title');
    await expect(titulo).toBeVisible();

    const { alto, linea } = await titulo.evaluate((el) => ({
      alto: el.getBoundingClientRect().height,
      linea: parseFloat(getComputedStyle(el).lineHeight),
    }));

    expect(alto).toBeLessThanOrEqual(linea * 2 + 2);
  });

  test('la columna de código no se parte en varias líneas', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-BULK-001&sortBy=codigo_externo&sortDir=asc');
    const celda = page.getByTestId('row-QA-BULK-001').locator('td').first();
    await expect(celda).toContainText('QA-BULK-001');

    const lineas = await celda.evaluate((td) => {
      const rango = document.createRange();
      rango.selectNodeContents(td);
      const tops = new Set(Array.from(rango.getClientRects()).map((r) => Math.round(r.top)));
      return tops.size;
    });

    expect(lineas).toBe(1);
  });

  test('un proceso sin monto muestra un guion', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-BULK-004');

    await expect(page.getByTestId('row-QA-BULK-004')).toContainText('—');
  });

  test('ordenar por cierre mantiene la paginación estable', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-BULK&sortBy=fecha_cierre&sortDir=asc');
    await esperarListado(page);

    await expect(page.getByRole('row').nth(1)).toContainText('QA-BULK-001');
  });
});
