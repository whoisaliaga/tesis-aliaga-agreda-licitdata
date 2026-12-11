import { expect, test } from './fixtures';

test.describe('navegación y paleta de comandos', () => {
  test('Ctrl+K abre la paleta, filtra y navega con el teclado', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('page-title')).toBeVisible();
    await page.keyboard.press('Control+k');
    const paleta = page.getByTestId('cmdk');
    await expect(paleta).toBeVisible();

    await page.keyboard.type('cat');
    await page.keyboard.press('Enter');

    await expect(page).toHaveURL(/\/catalogos/);
    await expect(paleta).toHaveCount(0);
  });

  test('el botón del header abre la paleta y busca licitaciones por texto', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('cmdk-trigger').click();

    await page.keyboard.type('QA-OPEN-001');
    await page.getByText(/Buscar licitaciones/).click();

    await expect(page).toHaveURL(/\/licitaciones\?search=QA-OPEN-001/);
  });

  test('Esc cierra la paleta', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('cmdk-trigger').click();
    await expect(page.getByTestId('cmdk')).toBeVisible();

    await page.keyboard.press('Escape');

    await expect(page.getByTestId('cmdk')).toHaveCount(0);
  });

  test('el título del header sigue a la ruta', async ({ page }) => {
    const casos: [string, string][] = [
      ['/', 'Inicio'],
      ['/licitaciones', 'Licitaciones'],
      ['/perfil', 'Mi perfil'],
      ['/notificaciones', 'Notificaciones'],
      ['/admin/usuarios', 'Administración / Usuarios'],
    ];
    for (const [ruta, titulo] of casos) {
      await page.goto(ruta);
      await expect(page.getByTestId('page-title')).toHaveText(titulo);
    }
  });

  test('el menú resalta la sección activa y agrupa por rol', async ({ page }) => {
    await page.goto('/catalogos');

    await expect(page.locator('.app-menu .ant-menu-item-selected')).toHaveText('Catálogos');
    await expect(page.getByText('Trabajo', { exact: true })).toBeVisible();
    await expect(page.getByText('Administración', { exact: true })).toBeVisible();
  });

  test('en /perfil no hay ítem de menú activo', async ({ page }) => {
    await page.goto('/perfil');

    await expect(page.locator('.app-menu .ant-menu-item-selected')).toHaveCount(0);
  });
});
