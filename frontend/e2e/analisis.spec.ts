import { expect, test } from './fixtures';

import { abrirAnalisis, abrirPanel, irAFuentes } from './helpers';

test.describe('análisis Presente', () => {
  test('muestra el resultado compartido y permite la revisión humana', async ({ page }) => {
    await page.goto('/analisis?licitacion=QA-OPEN-001');

    await expect(page.getByRole('heading', { name: 'Análisis' })).toBeVisible();
    await expect(page.getByText('Participar', { exact: true }).first()).toBeVisible();
    await expect(page.getByText('78%').first()).toBeVisible();
    await expect(page.getByText('Resumen ejecutivo')).toBeVisible();
    await expect(page.getByText(/Proceso viable para/)).toBeVisible();
    await expect(page.getByText('Información clave')).toBeVisible();

    const marcar = page.getByRole('button', { name: 'Marcar como revisado' });
    if (await marcar.count()) {
      await page
        .getByPlaceholder('Notas de revisión (opcional)')
        .fill('Revisado en la suite E2E');
      await marcar.click();
    }

    await expect(page.getByText('Revisión humana (1)')).toBeVisible();
    await expect(page.getByText('QA Admin').first()).toBeVisible();

    // Los insumos, los oferentes y los documentos viven en la pestaña de fuentes.
    await irAFuentes(page);
    await expect(page.getByText(/Insumos recopilados/).first()).toBeVisible();

    await abrirPanel(page, 'Insumos recopilados (2)');
    await expect(page.getByText('pliego-de-condiciones.pdf').first()).toBeVisible();

    await abrirPanel(page, 'Señales del catálogo de servicios (2)');
    await expect(page.getByText('Cloud Services').first()).toBeVisible();
  });

  test('muestra el estado sin IA con los insumos recopilados', async ({ page }) => {
    await page.goto('/analisis?licitacion=QA-FOLLOW-002');

    await expect(
      page.getByText('Insumos recopilados; falta conectar la IA'),
    ).toBeVisible();
    await expect(page.getByRole('button', { name: 'Configurar IA' })).toBeVisible();
    await expect(page.getByText(/Insumos recopilados/).first()).toBeVisible();
    await expect(page.getByText('Modernización de infraestructura y seguridad')).toBeVisible();
  });

  test('muestra la evidencia de recopilación por fuente', async ({ page }) => {
    await page.goto('/analisis?licitacion=QA-OPEN-001');

    await abrirAnalisis(page, 'QA-OPEN-001');
    await irAFuentes(page);
    await abrirPanel(page, 'Evidencia de recopilación');

    const panel = page
      .locator('.ant-card')
      .filter({ hasText: 'Evidencia de recopilación' });
    await expect(panel).toBeVisible();
    await expect(panel.getByText('dmgg-8hin')).toBeVisible();
    await expect(panel.getByText('hgi6-6wh3')).toBeVisible();
    await expect(panel.getByText('p6dx-8zbt')).toBeVisible();
    await expect(panel.getByText("proceso='CO1.BDOS.QA'")).toBeVisible();
    await expect(panel.getByText(/Cero filas significa/)).toBeVisible();
  });

  test('el análisis enfocado no muestra las pestañas globales', async ({ page }) => {
    await page.goto('/analisis?licitacion=QA-OPEN-001');

    await expect(
      page.getByRole('heading', { name: 'Análisis de la licitación' }),
    ).toBeVisible();
    await expect(page.getByRole('tab', { name: 'Histórico' })).toHaveCount(0);
    await expect(page.getByRole('tab', { name: 'Curación' })).toHaveCount(0);
    await expect(
      page.getByRole('button', { name: 'Volver al análisis general' }),
    ).toBeVisible();
  });

  test('el histórico ya no está disponible', async ({ page }) => {
    await page.goto('/analisis');

    await expect(page.getByRole('tab', { name: /Histórico/ })).toHaveCount(0);
    await expect(page.getByRole('tab', { name: /Curación/ })).toHaveCount(0);
    await expect(page.getByRole('tab', { name: 'Presente' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
  });

  test('lista los análisis recientes cuando no hay licitación seleccionada', async ({
    page,
  }) => {
    await page.goto('/analisis');

    await expect(page.getByText('Análisis recientes')).toBeVisible();
    await expect(page.getByText('QA-OPEN-001')).toBeVisible();
    await expect(page.getByText('QA-FOLLOW-002')).toBeVisible();
  });
});
