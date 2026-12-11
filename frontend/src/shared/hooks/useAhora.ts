import { useEffect, useState } from 'react';

/**
 * Hora actual que se refresca cada `cadaMs`.
 *
 * `Date.now()` no puede llamarse durante el render (el resultado cambia entre
 * renders); el estado la congela y el intervalo la renueva.
 */
export function useAhora(cadaMs = 30_000): number {
  const [ahora, setAhora] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setAhora(Date.now()), cadaMs);
    return () => clearInterval(id);
  }, [cadaMs]);
  return ahora;
}
