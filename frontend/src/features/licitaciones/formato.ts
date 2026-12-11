const BOGOTA = 'America/Bogota';

/**
 * Los formateadores se construyen una sola vez: crear un `Intl.NumberFormat`
 * por celda y por render es el trabajo más caro de la tabla (se mide en
 * cientos de celdas por pintada).
 */
const NUMERO = new Intl.NumberFormat('es-CO');
const FECHA = new Intl.DateTimeFormat('es-CO', {
  timeZone: BOGOTA,
  year: 'numeric',
  month: 'short',
  day: '2-digit',
});
const FECHA_PARTES = new Intl.DateTimeFormat('en-CA', {
  timeZone: BOGOTA,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});

/** Un formateador por moneda (COP, USD…); el fallback es el número plano. */
const MONEDAS = new Map<string, Intl.NumberFormat>();

function formateadorMoneda(moneda: string): Intl.NumberFormat {
  const enCache = MONEDAS.get(moneda);
  if (enCache) return enCache;
  let formateador: Intl.NumberFormat;
  try {
    formateador = new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: moneda,
      maximumFractionDigits: 0,
    });
  } catch {
    formateador = NUMERO;
  }
  MONEDAS.set(moneda, formateador);
  return formateador;
}

export function formatMoney(
  valor: number | null | undefined,
  moneda = 'COP',
): string {
  if (valor == null) return '—';
  return formateadorMoneda(moneda || 'COP').format(valor);
}

export function formatDate(valor: string | null | undefined): string {
  if (!valor) return '—';
  return FECHA.format(new Date(valor));
}

function fechaEnBogota(fecha: Date): string {
  const partes = FECHA_PARTES.formatToParts(fecha);
  const valor = (tipo: string) => partes.find((parte) => parte.type === tipo)?.value ?? '';
  return `${valor('year')}-${valor('month')}-${valor('day')}`;
}

export function formatNumber(valor: number | null | undefined): string {
  if (valor == null) return '0';
  return NUMERO.format(valor);
}

const ESTADOS_VERDES = new Set([105]);
const ESTADOS_AZULES = new Set([101, 102, 107, 108, 111, 112]);
const ESTADOS_NARANJAS = new Set([103, 110, 115]);
const ESTADOS_MORADOS = new Set([104]);

export function estadoColor(codigo: number): string {
  if (ESTADOS_VERDES.has(codigo)) return 'green';
  if (ESTADOS_AZULES.has(codigo)) return 'blue';
  if (ESTADOS_NARANJAS.has(codigo)) return 'orange';
  if (ESTADOS_MORADOS.has(codigo)) return 'purple';
  return 'default';
}

export function diasParaCierre(valor: string | null | undefined): number | null {
  if (!valor) return null;
  const hoy = Date.parse(`${fechaEnBogota(new Date())}T00:00:00Z`);
  const cierre = Date.parse(`${fechaEnBogota(new Date(valor))}T00:00:00Z`);
  return Math.round((cierre - hoy) / (1000 * 60 * 60 * 24));
}

export function etiquetaCierre(dias: number | null): string | null {
  if (dias === null) return null;
  if (dias < 0) return 'Cerrada';
  if (dias === 0) return 'Cierra hoy';
  if (dias === 1) return 'Cierra mañana';
  return `Cierra en ${dias} días`;
}

export function tonoCierre(dias: number | null): 'red' | 'orange' | 'green' {
  if (dias !== null && dias <= 3) return 'red';
  if (dias !== null && dias <= 7) return 'orange';
  return 'green';
}
