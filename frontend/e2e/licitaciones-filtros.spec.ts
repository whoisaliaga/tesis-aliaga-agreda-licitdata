import { expect, test } from './fixtures';
import { esperarListado } from './helpers';

test.describe('licitaciones: vistas, filtros y chips', () => {
  test('un indicador cambia la vista y queda marcado como activo', async ({ page }) => {
    await page.goto('/licitaciones');
    await esperarListado(page);
    await expect(page.getByTestId('kpi-abiertas')).toHaveAttribute('aria-pressed', 'true');

    await page.getByTestId('kpi-seguidas').click();

    await expect(page.getByTestId('kpi-seguidas')).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByTestId('kpi-abiertas')).toHaveAttribute('aria-pressed', 'false');
    await expect(page).toHaveURL(/soloSeguidas=true/);
  });

  test('la búsqueda se refleja en la URL y genera un chip removible', async ({ page }) => {
    await page.goto('/licitaciones');
    const buscador = page.getByPlaceholder(/Buscar por nombre, entidad, código/);
    await buscador.fill('QA-OPEN-001');
    await buscador.press('Enter');

    await expect(page).toHaveURL(/search=QA-OPEN-001/);
    const chips = page.getByTestId('chips');
    await expect(chips.getByText(/Búsqueda: .QA-OPEN-001./)).toBeVisible();
    await expect(page.getByTestId('row-QA-OPEN-001')).toBeVisible();

    await chips.getByRole('button', { name: /Limpiar todo/ }).click();
    await expect(page.getByTestId('chips')).toHaveCount(0);
  });

  test('sin resultados muestra el estado vacío y permite limpiar', async ({ page }) => {
    await page.goto('/licitaciones?search=zzz-no-existe-123');

    const vacio = page.getByTestId('empty-state');
    await expect(vacio).toBeVisible();
    await expect(vacio.getByText('Sin resultados')).toBeVisible();

    await vacio.getByRole('button', { name: /Limpiar filtros/ }).click();
    await expect(page).not.toHaveURL(/zzz-no-existe/);
  });

  test('el panel de filtros avanzados se abre y se cierra', async ({ page }) => {
    await page.goto('/licitaciones');
    await expect(page.getByTestId('filtros-avanzados')).toHaveCount(0);

    await page.getByRole('button', { name: /^filter Filtros$|^Filtros$/ }).click();
    await expect(page.getByTestId('filtros-avanzados')).toBeVisible();

    await page.getByRole('button', { name: /^filter Filtros$|^Filtros$/ }).click();
    await expect(page.getByTestId('filtros-avanzados')).toHaveCount(0);
  });

  test('guarda, aplica y borra una vista', async ({ page }) => {
    await page.goto('/licitaciones?search=QA-OPEN-001');
    await expect(page.getByTestId('row-QA-OPEN-001')).toBeVisible();

    await page.getByRole('button', { name: /Vistas/ }).click();
    await page.getByText('Guardar vista actual…').click();
    await page.getByPlaceholder(/Seguidas que cierran pronto/).fill('Mi vista QA');
    await page.getByRole('dialog').getByRole('button', { name: 'Guardar' }).click();
    await expect(page.getByText('Vista “Mi vista QA” guardada')).toBeVisible();

    await page.goto('/licitaciones');
    await page.getByRole('button', { name: /Vistas \(1\)/ }).click();
    await page.getByText('Mi vista QA').click();
    await expect(page).toHaveURL(/search=QA-OPEN-001/);

    await page.getByRole('button', { name: /Vistas \(1\)/ }).click();
    await page.getByText('Mi vista QA').locator('..').locator('.anticon-close').click();
    await expect(page.getByRole('button', { name: /Vistas$/ })).toBeVisible();
  });

  test('la densidad compacta se recuerda tras recargar', async ({ page }) => {
    await page.goto('/licitaciones');
    await page.getByText('Compacta', { exact: true }).click();
    await expect(page.locator('.density-compact')).toBeVisible();

    await page.reload();
    await expect(page.locator('.density-compact')).toBeVisible();
  });

  test('ordena por presupuesto al pulsar la cabecera', async ({ page }) => {
    await page.goto('/licitaciones');
    await esperarListado(page);

    await page.getByRole('columnheader', { name: /Presupuesto/ }).click();

    await expect(page).toHaveURL(/sortBy=monto_estimado/);
  });
});
