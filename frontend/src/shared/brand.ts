/**
 * Identidad del producto en un solo lugar.
 *
 * Cambiar el nombre, el color o el lema aquí lo propaga a toda la aplicación.
 * Los mismos valores se exponen como variables CSS en `styles.css`.
 * El identificador técnico del proyecto es `licitdata`; la marca visible es `LicitData`.
 */
export const brand = {
  productName: 'LicitData',
  productSubtitle: 'Inteligencia de contratación pública',
  primary: '#E30613',
  light: {
    ink: '#171717',
    muted: '#666666',
    border: '#EAEAEA',
    bg: '#FFFFFF',
    surface: '#FAFAFA',
    elevated: '#FFFFFF',
    hover: '#F2F2F2',
  },
  dark: {
    ink: '#EDEDED',
    muted: '#A1A1A1',
    border: '#2E2E2E',
    bg: '#0A0A0A',
    surface: '#000000',
    elevated: '#111111',
    hover: '#1A1A1A',
  },
  fontFamily:
    "'Geist Variable', 'Geist', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
  monoFamily: "'Geist Mono Variable', 'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace",
  logos: {
    secop: '/brand/secop-ancp.png',
  },
} as const;
