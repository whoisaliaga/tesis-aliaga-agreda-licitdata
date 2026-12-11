import { apiGet } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type Catalogos = components['schemas']['CatalogosOut'];
export type EstadoLicitacion = components['schemas']['EstadoLicitacionOut'];
export type TipoLicitacion = components['schemas']['TipoLicitacionOut'];
export type Moneda = components['schemas']['MonedaOut'];
export type AreaNegocio = components['schemas']['AreaNegocioOut'];
export type Departamento = components['schemas']['DepartamentoOut'];

export function getCatalogos(): Promise<Catalogos> {
  return apiGet<Catalogos>('/api/v1/catalogos');
}
