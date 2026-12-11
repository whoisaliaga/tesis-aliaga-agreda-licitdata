import type { ReactNode } from 'react';

const VARIANTES: Record<string, string> = {
  a: 'aáàäâ',
  e: 'eéèëê',
  i: 'iíìïî',
  o: 'oóòöô',
  u: 'uúùüû',
  n: 'nñ',
};

function patron(termino: string): string {
  return [...termino.toLowerCase()]
    .map((letra) => {
      const base = letra.normalize('NFKD').replace(/[̀-ͯ]/g, '');
      const grupo = VARIANTES[base];
      return grupo ? `[${grupo}]` : letra.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    })
    .join('');
}

/**
 * Expresión de los términos buscados, compilada una vez por búsqueda.
 *
 * La tabla repinta el mismo `Resaltado` en cada fila y en cada render:
 * compilar la expresión ahí costaba una `RegExp` por celda.
 */
const REGEX = new Map<string, RegExp | null>();
const MAXIMO_CACHE = 50;

function regexDe(busqueda: string | undefined): RegExp | null {
  const clave = (busqueda ?? '').trim();
  if (!clave) return null;
  const enCache = REGEX.get(clave);
  if (enCache !== undefined) return enCache;

  const terminos = clave
    .split(/\s+/)
    .map((t) => t.replace(/["']/g, ''))
    .filter((t) => t.length >= 2);
  const regex = terminos.length ? new RegExp(`(${terminos.map(patron).join('|')})`, 'gi') : null;

  if (REGEX.size >= MAXIMO_CACHE) REGEX.clear();
  REGEX.set(clave, regex);
  return regex;
}

/** Marca los términos buscados ignorando mayúsculas y tildes. */
export function Resaltado({ texto, busqueda }: { texto: string; busqueda?: string }): ReactNode {
  const regex = regexDe(busqueda);
  if (!regex) return texto;
  return texto.split(regex).map((trozo, indice) =>
    indice % 2 === 1 ? (
      <mark key={indice} className="resaltado">
        {trozo}
      </mark>
    ) : (
      trozo
    ),
  );
}
