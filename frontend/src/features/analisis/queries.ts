import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  iniciarAnalisis,
  listarAnalisis,
  listarHistorialPreguntas,
  listarRevisiones,
  listarPreguntas,
  obtenerAnalisis,
  obtenerProgreso,
  regenerarAnalisis,
  responderPregunta,
  revisarAnalisis,
  type AcuerdoRevision,
  type Analisis,
  type Pregunta,
} from './api';
import { esFalloTransitorio } from './inicio';
import { intervaloCuerpo } from './sondeo';

export function useAnalisis(codigo: string | null) {
  return useQuery({
    queryKey: ['analisis', codigo],
    queryFn: () => obtenerAnalisis(codigo as string),
    enabled: Boolean(codigo),
    // El 404 (el proceso todavía no tiene análisis) no se reintenta: es una
    // respuesta definitiva. Los fallos transitorios (red, 5xx) sí: no dicen
    // nada sobre la existencia del análisis.
    retry: (intentos, error) => esFalloTransitorio(error) && intentos < 2,
    // Un solo sondeo por vista: el cuerpo se descarga con la cadencia que
    // corresponde a su peso (barato mientras no hay contexto, más lento
    // cuando ya lo carga) y se detiene al terminar.
    refetchInterval: (query) => intervaloCuerpo(query.state.data?.estado),
  });
}

export function useAnalisisRecientes() {
  return useQuery({
    queryKey: ['analisis', 'recientes'],
    queryFn: () => listarAnalisis(20),
    staleTime: 30_000,
  });
}

export function useIniciarAnalisis(codigo: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => iniciarAnalisis(codigo as string),
    onSuccess: (respuesta) => {
      queryClient.setQueryData<Analisis>(['analisis', codigo], respuesta.analisis);
      queryClient.invalidateQueries({ queryKey: ['analisis', 'recientes'] });
    },
  });
}

export function useRegenerarAnalisis(codigo: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => regenerarAnalisis(codigo as string),
    onSuccess: (respuesta) => {
      queryClient.setQueryData<Analisis>(['analisis', codigo], respuesta.analisis);
      queryClient.invalidateQueries({ queryKey: ['analisis', 'recientes'] });
    },
  });
}

export function useRevisarAnalisis(codigo: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ notas, acuerdo }: { notas: string | null; acuerdo: AcuerdoRevision | null }) =>
      revisarAnalisis(codigo as string, notas, acuerdo),
    onSuccess: (analisis) => {
      queryClient.setQueryData<Analisis>(['analisis', codigo], analisis);
      queryClient.invalidateQueries({ queryKey: ['analisis', codigo, 'revisiones'] });
    },
  });
}

export function usePreguntas(codigo: string | null) {
  return useQuery({
    queryKey: ['analisis', codigo, 'preguntas'],
    queryFn: () => listarPreguntas(codigo as string),
    enabled: Boolean(codigo),
  });
}

/**
 * Historial de respuestas.
 *
 * Cada vez que un analista sobrescribe la respuesta de otro, la versión
 * anterior queda registrada. La consulta es perezosa: solo se pide si el
 * panel muestra el historial.
 */
export function useHistorialPreguntas(codigo: string | null, activo: boolean) {
  return useQuery({
    queryKey: ['analisis', codigo, 'preguntas', 'historial'],
    queryFn: () => listarHistorialPreguntas(codigo as string),
    enabled: Boolean(codigo) && activo,
  });
}

export function useResponderPregunta(codigo: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ pregunta, respuesta }: { pregunta: string; respuesta: string }) =>
      responderPregunta(codigo as string, pregunta, respuesta),
    onSuccess: (preguntas) => {
      queryClient.setQueryData<Pregunta[]>(['analisis', codigo, 'preguntas'], preguntas);
    },
  });
}

export function useRevisiones(codigo: string | null) {
  return useQuery({
    queryKey: ['analisis', codigo, 'revisiones'],
    queryFn: () => listarRevisiones(codigo as string),
    enabled: Boolean(codigo),
  });
}

/**
 * Progreso de extracción de texto.
 *
 * Solo se sondea mientras el análisis recopila: después el dato viene en los
 * totales del contexto y el sondeo sería duplicado.
 */
export function useProgreso(codigo: string | null, activo: boolean) {
  return useQuery({
    queryKey: ['analisis', codigo, 'progreso'],
    queryFn: () => obtenerProgreso(codigo as string),
    enabled: Boolean(codigo) && activo,
    refetchInterval: activo ? 3000 : false,
  });
}
