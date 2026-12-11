import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const apiTarget = process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:5099';

/**
 * Reparto explícito de los proveedores: el build dice qué pesa cada uno y no
 * deja una única chunk gigante con todo mezclado.
 *
 * - `vendor-react`: el runtime de React y el router.
 * - `vendor-query`: el cliente de TanStack Query.
 * - `vendor-antd`: antd y sus dependencias de interfaz. El grupo solo captura
 *   los módulos que la pantalla inicial carga (`$initial`): lo que usan las
 *   rutas lazy se queda en su propia chunk y no se precarga.
 *
 * Los grupos arrastran sus dependencias (`includeDependenciesRecursively`): si
 * no, las chunks se referencian entre sí de forma circular y el arranque puede
 * fallar con un "Cannot access before initialization".
 */
type GrupoVendor = {
  name: string;
  test: RegExp;
  priority: number;
  tags?: ['$initial'];
};

const GRUPOS_VENDOR: GrupoVendor[] = [
  {
    name: 'vendor-react',
    test: /node_modules[\\/](react|react-dom|scheduler|react-router|react-router-dom)[\\/]/,
    priority: 30,
  },
  {
    name: 'vendor-query',
    test: /node_modules[\\/]@tanstack[\\/]/,
    priority: 20,
  },
  {
    name: 'vendor-antd',
    test: /node_modules[\\/](antd|@ant-design|@rc-component|rc-[^\\/]+)[\\/]/,
    priority: 10,
    tags: ['$initial'],
  },
];

export default defineConfig({
  plugins: [react()],
  build: {
    // Objetivo explícito: el navegador mínimo que soportamos. Fija también la
    // sintaxis de los bundles y hace comparables las mediciones de tamaño.
    target: 'es2022',
    // Techo por chunk (kB, sin comprimir). Hoy la chunk más pesada es la de
    // antd (~420 kB); el aviso aparece cuando una chunk (de proveedor o de
    // una ruta lazy) se pasa de este tamaño.
    chunkSizeWarningLimit: 450,
    rollupOptions: {
      output: {
        codeSplitting: {
          groups: GRUPOS_VENDOR,
        },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: apiTarget, changeOrigin: true },
      '/health': { target: apiTarget, changeOrigin: true },
    },
  },
});
