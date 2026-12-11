import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    environment: 'node',
    include: ['src/**/*.test.ts', 'src/**/*.test.tsx'],
    // La instrumentación de cobertura y el re-render de la tabla de AntD en
    // jsdom hacen que las pruebas de página completa tarden varios segundos
    // (≈3 s local, ≈10 s en un runner de CI cargado). El límite de 5 s por
    // defecto las hace fallar por tiempo, no por comportamiento.
    testTimeout: 30000,
    coverage: {
      provider: 'v8',
      include: ['src/**'],
      exclude: ['src/shared/api/schema.d.ts', 'src/**/*.test.*'],
      // Umbral de no regresión: fija las cuatro métricas en el valor medido,
      // no un objetivo de calidad. La cobertura del producto la aportan los
      // E2E; el unitario protege helpers, guards y la capa de API.
      thresholds: {
        lines: 25,
        statements: 25,
        functions: 18,
        branches: 24,
      },
    },
  },
});
