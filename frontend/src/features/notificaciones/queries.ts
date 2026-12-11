import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import {
  contarNoLeidas,
  guardarPreferencia,
  listarNotificaciones,
  marcarLeida,
  marcarTodas,
  obtenerPreferencia,
} from './api';

export function useNoLeidas() {
  return useQuery({
    queryKey: ['notificaciones', 'no-leidas'],
    queryFn: contarNoLeidas,
    refetchInterval: 60_000,
  });
}

export function useNotificaciones(page: number, pageSize = 20) {
  return useQuery({
    queryKey: ['notificaciones', 'lista', page, pageSize],
    queryFn: () => listarNotificaciones(page, pageSize),
  });
}

export function useMarcarLeida() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => marcarLeida(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notificaciones'] }),
  });
}

export function useMarcarTodas() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: marcarTodas,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notificaciones'] }),
  });
}

export function usePreferencias() {
  return useQuery({
    queryKey: ['notificaciones', 'preferencias'],
    queryFn: obtenerPreferencia,
  });
}

export function useGuardarPreferencias() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ diasAntes, alcance }: { diasAntes: number[]; alcance: string }) =>
      guardarPreferencia(diasAntes, alcance),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ['notificaciones', 'preferencias'] }),
  });
}
