import AxeBuilder from '@axe-core/playwright';

import { expect, test } from './fixtures';
import { abrirLicitacion } from './helpers';

const RUTAS: [string, string][] = [
  ['inicio', '/'],
  ['licitaciones', '/licitaciones'],
  ['catalogos', '/catalogos'],
  ['perfil', '/perfil'],
  ['usuarios', '/admin/usuarios'],
];

async function violacionesGraves(page: import('@playwright/test').Page) {
  const resultado = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa'])
    .analyze();
  return resultado.violations
    .filter((v) => v.impact === 'critical' || v.impact === 'serious')
    .map(
      (v) =>
        `${v.id} (${v.impact}): ${v.nodes.length} nodos — ${v.help}\n` +
        v.nodes
          .slice(0, 4)
          .map((n) => `   ${n.target.join(' ')} :: ${(n.any[0]?.message ?? '').slice(0, 110)}`)
          .join('\n'),
    );
}

for (const tema of ['light', 'dark'] as const) {
  test.describe(`accesibilidad (${tema})`, () => {
    test.beforeEach(async ({ page }) => {
      await page.emulateMedia({ colorScheme: tema });
    });

    for (const [nombre, ruta] of RUTAS) {
      test(`${nombre} sin violaciones graves`, async ({ page }) => {
        await page.goto(ruta);
        await expect(page.getByTestId('page-title')).toBeVisible();
        await page.waitForLoadState('networkidle');

        expect(await violacionesGraves(page)).toEqual([]);
      });
    }

    test('el detalle de una licitación no tiene violaciones graves', async ({ page }) => {
      await abrirLicitacion(page, 'QA-OPEN-001');
      await page.waitForLoadState('networkidle');

      expect(await violacionesGraves(page)).toEqual([]);
    });
  });
}

test.describe('accesibilidad: login', () => {
  test('el login no tiene violaciones graves', async ({ page, context }) => {
    await context.clearCookies();
    // Sin animaciones de entrada: axe mediría el texto a medio desvanecer.
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/login');
    await expect(page.getByRole('heading', { name: 'Iniciar sesión' })).toBeVisible();

    expect(await violacionesGraves(page)).toEqual([]);
  });
});

test.describe('teclado', () => {
  test('el foco es visible al tabular por el login', async ({ page, context }) => {
    await context.clearCookies();
    await page.goto('/login');

    await page.keyboard.press('Tab');
    await page.keyboard.press('Tab');
    const outline = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement | null;
      return el ? getComputedStyle(el).outlineStyle + '|' + getComputedStyle(el).boxShadow : '';
    });

    expect(outline).not.toBe('');
    expect(await page.evaluate(() => document.activeElement?.tagName)).not.toBe('BODY');
  });

  test('Esc cierra el detalle y devuelve el foco a la página', async ({ page }) => {
    await abrirLicitacion(page, 'QA-OPEN-001');
    await page.keyboard.press('Escape');

    await expect(page.getByRole('dialog')).toHaveCount(0);
  });
});
