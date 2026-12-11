import { useQuery } from '@tanstack/react-query';

import { getCatalogos } from './api';

export const catalogosQueryKey = ['catalogos'] as const;

export function useCatalogos() {
  return useQuery({
    queryKey: catalogosQueryKey,
    queryFn: getCatalogos,
    staleTime: 5 * 60_000,
    retry: 1,
  });
}
