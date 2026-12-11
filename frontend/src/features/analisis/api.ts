import { apiBlob, apiGet, apiPost, apiPut } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

export type Analisis = components['schemas']['AnalisisOut'];
export type AnalisisInicio = components['schemas']['AnalisisInicioOut'];
export type AnalisisLista = components['schemas']['AnalisisListOut'];

export type EstadoAnalisis =
  | 'pendiente'
  | 'recopilando'
  | 'analizando'
  | 'listo'
  | 'error'
  | 'sin_ia';

export interface DocumentoContexto {
  id: number;
  nombre: string;
  estado: string;
  metodo: string | null;
  paginas: number | null;
  caracteres: number | null;
  error: string | null;
}

export interface OferenteContexto {
  nit: string;
  nombre: string | null;
}

export interface CoincidenciaCatalogo {
  servicioId: number;
  linea: string;
  nombre: string;
  puntaje: number;
  terminos: string[];
}

export interface ContextoAnalisis {
  licitacion: {
    codigo: string;
    nombre: string;
    organismo: string | null;
    estadoCodigo: number;
    fechaCierre: string | null;
    diasCierre: number | null;
    montoEstimado: number | null;
    moneda: string | null;
    urlProceso: string | null;
  };
  documentos: DocumentoContexto[];
  oferentes: OferenteContexto[];
  catalogo: CoincidenciaCatalogo[];
  faltantes: string[];
  recopilacion?: ConsultaFuente[];
  totales: {
    documentos: number;
    conTexto: number;
    oferentes: number;
    caracteresTexto: number;
  };
  generadoEn: string;
}

export interface ConsultaFuente {
  fuente: string;
  dataset: string;
  consulta: string;
  filas: number;
  estado: 'ok' | 'error';
  detalle: string | null;
  consultadoEn: string;
  datasetActualizadoEn: string | null;
}

export interface ResultadoAnalisis {
  resumenEjecutivo?: string;
  informacionClave?: string[];
  riesgos?: string[];
  preguntasEntidad?: string[];
  relacionEmpresa?: Array<{
    servicio?: string;
    evidencia?: string;
    brecha?: string;
    accion?: string;
  }>;
  competencia?: string[];
  evidencia?: Array<{ documento?: string; pagina?: number | null; cita?: string }>;
  recomendacion?: {
    decision?: string;
    confianza?: number;
    condiciones?: string[];
    justificacion?: string;
  };
  [clave: string]: unknown;
}

export const ESTADOS_EN_CURSO: EstadoAnalisis[] = ['pendiente', 'recopilando', 'analizando'];

function base(codigo: string): string {
  return `/api/v1/analisis/presente/${encodeURIComponent(codigo)}`;
}

export function iniciarAnalisis(codigo: string): Promise<AnalisisInicio> {
  return apiPost<AnalisisInicio>(base(codigo));
}

export function regenerarAnalisis(codigo: string): Promise<AnalisisInicio> {
  return apiPost<AnalisisInicio>(`${base(codigo)}/regenerar`);
}

export function obtenerAnalisis(codigo: string): Promise<Analisis> {
  return apiGet<Analisis>(base(codigo));
}

export function listarAnalisis(limite = 20): Promise<AnalisisLista> {
  return apiGet<AnalisisLista>(`/api/v1/analisis/presente?limite=${limite}`);
}

export type AcuerdoRevision = 'de_acuerdo' | 'parcial' | 'en_desacuerdo';

export interface RevisionHistorial {
  id: number;
  revisadoPor?: string | null;
  revisadoEn: string;
  acuerdo?: AcuerdoRevision | null;
  decisionIa?: string | null;
  notas?: string | null;
}

export function revisarAnalisis(
  codigo: string,
  notas: string | null,
  acuerdo: AcuerdoRevision | null = null,
): Promise<Analisis> {
  return apiPost<Analisis>(`${base(codigo)}/revision`, { notas, acuerdo });
}

export function listarRevisiones(codigo: string): Promise<RevisionHistorial[]> {
  return apiGet<RevisionHistorial[]>(`${base(codigo)}/revisiones`);
}

export function contextoDe(analisis: Analisis | undefined | null): ContextoAnalisis | null {
  if (!analisis?.contexto) return null;
  return analisis.contexto as unknown as ContextoAnalisis;
}

export function resultadoDe(analisis: Analisis | undefined | null): ResultadoAnalisis | null {
  if (!analisis?.resultado) return null;
  return analisis.resultado as unknown as ResultadoAnalisis;
}

export interface Pregunta {
  hash: string;
  pregunta: string;
  respuesta?: string | null;
  respondidoPor?: string | null;
  respondidoEn?: string | null;
  vigente: boolean;
}

/** Versión anterior de una respuesta, con su autor y su fecha. */
export interface RespuestaHistorial {
  id: number;
  hash: string;
  pregunta: string;
  respuesta: string;
  respondidoPor?: string | null;
  respondidoEn: string;
  version: number;
}

export function listarPreguntas(codigo: string): Promise<Pregunta[]> {
  return apiGet<Pregunta[]>(`${base(codigo)}/preguntas`);
}

export function responderPregunta(
  codigo: string,
  pregunta: string,
  respuesta: string,
): Promise<Pregunta[]> {
  return apiPut<Pregunta[]>(`${base(codigo)}/preguntas`, { pregunta, respuesta });
}

export function listarHistorialPreguntas(codigo: string): Promise<RespuestaHistorial[]> {
  return apiGet<RespuestaHistorial[]>(`${base(codigo)}/preguntas/historial`);
}

export function exportarPreguntas(codigo: string): Promise<Blob> {
  return apiBlob(`${base(codigo)}/preguntas/exportar`);
}

export interface ProgresoExtraccion {
  conTexto: number;
  total: number;
}

export function obtenerProgreso(codigo: string): Promise<ProgresoExtraccion> {
  return apiGet<ProgresoExtraccion>(`${base(codigo)}/progreso`);
}
