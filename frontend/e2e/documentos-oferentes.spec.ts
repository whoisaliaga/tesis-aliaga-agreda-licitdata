import { expect, test } from './fixtures';

import { abrirAnalisis, abrirPanel, irAFuentes } from './helpers';

test.describe('documentos y oferentes', () => {
  test('lista los documentos indexados del proceso', async ({ page }) => {
    await abrirAnalisis(page, 'QA-OPEN-001');
    await irAFuentes(page);
    await abrirPanel(page, 'Documentos del proceso');

    await expect(page.getByText('pliego-de-condiciones.pdf')).toBeVisible();
    await expect(page.getByText('anexo-tecnico.pdf')).toBeVisible();
    await expect(page.getByText('2 documentos')).toBeVisible();
  });

  test('permite subir un documento manual', async ({ page }) => {
    await abrirAnalisis(page, 'QA-FOLLOW-002');
    await irAFuentes(page);
    await abrirPanel(page, 'Documentos del proceso');
    await expect(page.getByRole('button', { name: 'Subir archivo' })).toBeVisible();

    await page.locator('input[type="file"]').setInputFiles({
      name: 'cotizacion-manual.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.from('%PDF-1.4 documento cargado manualmente'),
    });

    await expect(page.getByText('cotizacion-manual.pdf')).toBeVisible({ timeout: 15000 });
    await expect(page.getByText('Manual').first()).toBeVisible();
  });

  test('lista los oferentes registrados', async ({ page }) => {
    await abrirAnalisis(page, 'QA-OPEN-001');
    await irAFuentes(page);
    await abrirPanel(page, 'Oferentes (traer desde SECOP)');

    await expect(page.getByText('Proveedor QA Uno')).toBeVisible();
    await expect(page.getByText('900111222')).toBeVisible();
    await expect(page.getByText('Proveedor QA Dos')).toBeVisible();
  });
});
