import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';

import { ApiError } from '../../shared/api/client';
import { obtenerAvatar } from './api';

export function useAvatar(activo: boolean) {
  return useQuery({
    queryKey: ['avatar', activo],
    queryFn: async () => {
      try {
        return await obtenerAvatar();
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return null;
        throw error;
      }
    },
    enabled: activo,
    staleTime: 60_000,
  });
}

export function useAvatarUrl(activo: boolean): string | null {
  const { data } = useAvatar(activo);
  const [url, setUrl] = useState<string | null>(null);

  // Sincroniza un recurso del navegador (la URL del blob) con la consulta: el
  // estado es el espejo del recurso y su limpieza va en el mismo efecto.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (!data) {
      setUrl(null);
      return;
    }
    const creada = URL.createObjectURL(data);
    setUrl(creada);
    return () => URL.revokeObjectURL(creada);
  }, [data]);
  /* eslint-enable react-hooks/set-state-in-effect */

  return url;
}
