import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  construirParams,
  dejarDeSeguirLicitacion,
  listarLicitaciones,
  obtenerUltimaSincronizacion,
  obtenerEstadisticas,
  obtenerLicitacion,
  seguirLicitacion,
  filtrosIniciales,
  type FiltrosLicitaciones,
} from './api';
import { listarDocumentos, sincronizarDocumentos, subirDocumento } from './documentos';
import { listarOferentes, sincronizarOferentes } from './ofertas';

export function useLicitaciones(filtros: FiltrosLicitaciones) {
  return useQuery({
    // La clave es la consulta ya construida: el objeto de filtros cambia de
    // identidad en cada render y no describe lo que se pidió a la API.
    queryKey: ['licitaciones', construirParams(filtros)],
    queryFn: () => listarLicitaciones(filtros),
    placeholderData: (anterior) => anterior,
    staleTime: 30_000,
  });
}

/** Conteo barato (pageSize 1) para tarjetas de resumen. */
export function useConteo(parcial: Partial<FiltrosLicitaciones>) {
  const filtros: FiltrosLicitaciones = {
    ...filtrosIniciales,
    soloAbiertas: false,
    ...parcial,
    page: 1,
    pageSize: 1,
  };
  return useQuery({
    queryKey: ['licitaciones', 'conteo', construirParams(filtros)],
    queryFn: () => listarLicitaciones(filtros),
    select: (pagina) => pagina.totalRecords,
    staleTime: 60_000,
  });
}

export function useLicitacion(codigo: string | null) {
  return useQuery({
    queryKey: ['licitacion', codigo],
    queryFn: () => obtenerLicitacion(codigo as string),
    enabled: Boolean(codigo),
    staleTime: 30_000,
  });
}

export function useEstadisticas(area?: number | null) {
  return useQuery({
    queryKey: ['licitaciones', 'estadisticas', area ?? null],
    queryFn: () => obtenerEstadisticas(area),
    staleTime: 60_000,
  });
}

export function useDocumentos(codigo: string | null) {
  return useQuery({
    queryKey: ['documentos', codigo],
    queryFn: () => listarDocumentos(codigo as string),
    enabled: Boolean(codigo),
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      return items.some((item) => item.estado === 'pendiente' || item.estado === 'descargando')
        ? 3000
        : false;
    },
  });
}

export function useSincronizarDocumentos(codigo: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sincronizarDocumentos(codigo as string),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documentos', codigo] });
    },
  });
}

export function useSubirDocumento(codigo: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (archivo: File) => subirDocumento(codigo as string, archivo),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['documentos', codigo] });
      queryClient.invalidateQueries({ queryKey: ['analisis'] });
    },
  });
}

export function useOferentes(codigo: string | null) {
  return useQuery({
    queryKey: ['oferentes', codigo],
    queryFn: () => listarOferentes(codigo as string),
    enabled: Boolean(codigo),
  });
}

export function useSincronizarOferentes(codigo: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sincronizarOferentes(codigo as string),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['oferentes', codigo] });
      queryClient.invalidateQueries({ queryKey: ['licitacion', codigo] });
      queryClient.invalidateQueries({ queryKey: ['licitaciones'] });
    },
  });
}

export function useSeguimiento() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ codigo, seguir }: { codigo: string; seguir: boolean }) => {
      if (seguir) await seguirLicitacion(codigo);
      else await dejarDeSeguirLicitacion(codigo);
    },
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['licitaciones'] });
      queryClient.invalidateQueries({ queryKey: ['licitacion', variables.codigo] });
    },
  });
}

export function useUltimaSincronizacion() {
  return useQuery({
    queryKey: ['sincronizacion', 'ultima'],
    queryFn: obtenerUltimaSincronizacion,
    staleTime: 60_000,
  });
}
