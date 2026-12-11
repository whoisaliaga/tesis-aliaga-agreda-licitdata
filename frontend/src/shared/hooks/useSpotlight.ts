import { useEffect } from 'react';

const SUPERFICIES = '.kpi, .home-card, .panel, .table-card';

/**
 * Foco de luz que sigue al cursor sobre las tarjetas.
 *
 * Un único listener delegado fija `--mx` y `--my` en la tarjeta bajo el cursor;
 * el resplandor lo dibuja CSS. Sin cursor fino (móvil) no hace nada.
 *
 * El trabajo se agrupa por frame: `pointermove` dispara muchas veces por
 * segundo y cada lectura de `getBoundingClientRect()` obliga al navegador a
 * recalcular la maquetación. Con `requestAnimationFrame` hay una sola lectura
 * por painted frame.
 */
export function useSpotlight(): void {
  useEffect(() => {
    if (!window.matchMedia?.('(pointer: fine)').matches) return;
    let pendiente: number | null = null;
    let temporizador: ReturnType<typeof setTimeout> | null = null;
    let ultimo: { x: number; y: number; target: EventTarget | null } | null = null;

    const aplicar = () => {
      pendiente = null;
      temporizador = null;
      if (!ultimo) return;
      const tarjeta = (ultimo.target as Element | null)?.closest<HTMLElement>(SUPERFICIES);
      if (!tarjeta) return;
      const caja = tarjeta.getBoundingClientRect();
      tarjeta.style.setProperty('--mx', `${ultimo.x - caja.left}px`);
      tarjeta.style.setProperty('--my', `${ultimo.y - caja.top}px`);
    };

    const alMover = (evento: PointerEvent) => {
      ultimo = { x: evento.clientX, y: evento.clientY, target: evento.target as Element | null };
      if (pendiente !== null) return;
      if (typeof requestAnimationFrame === 'function') {
        pendiente = requestAnimationFrame(aplicar);
      } else {
        // Respaldo sin `requestAnimationFrame`: el trabajo se agrupa con un
        // temporizador, que se cancela con `clearTimeout`.
        temporizador = setTimeout(aplicar, 16);
        pendiente = temporizador as unknown as number;
      }
    };

    document.addEventListener('pointermove', alMover, { passive: true });
    return () => {
      document.removeEventListener('pointermove', alMover);
      if (temporizador !== null) {
        clearTimeout(temporizador);
        temporizador = null;
        pendiente = null;
      } else if (pendiente !== null && typeof cancelAnimationFrame === 'function') {
        cancelAnimationFrame(pendiente);
        pendiente = null;
      }
    };
  }, []);
}
