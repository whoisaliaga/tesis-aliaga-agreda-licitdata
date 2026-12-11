// @vitest-environment jsdom
import { cleanup, render } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useSpotlight } from './useSpotlight';

function Sonda() {
  useSpotlight();
  return <div className="panel" data-testid="tarjeta">tarjeta</div>;
}

let pendientes: FrameRequestCallback[] = [];

beforeEach(() => {
  pendientes = [];
  window.matchMedia = ((query: string) => ({
    matches: true,
    media: query,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
    onchange: null,
  })) as unknown as typeof window.matchMedia;
  window.requestAnimationFrame = ((callback: FrameRequestCallback) => {
    pendientes.push(callback);
    return pendientes.length;
  }) as unknown as typeof window.requestAnimationFrame;
  window.cancelAnimationFrame = (() => {}) as unknown as typeof window.cancelAnimationFrame;
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe('useSpotlight', () => {
  it('agrupa los movimientos del puntero en un solo frame', () => {
    const { getByTestId } = render(<Sonda />);
    const tarjeta = getByTestId('tarjeta');

    for (let i = 0; i < 5; i += 1) {
      // jsdom no implementa PointerEvent: se usa el evento de puntero con
      // las coordenadas del ratón.
      tarjeta.dispatchEvent(
        new MouseEvent('pointermove', { clientX: 10 + i, clientY: 20 + i, bubbles: true }),
      );
    }

    // Cinco eventos, una sola lectura de la caja por frame.
    expect(pendientes).toHaveLength(1);

    pendientes[0](0);

    // Se aplica la última posición conocida.
    expect(tarjeta.style.getPropertyValue('--mx')).toBe('14px');
    expect(tarjeta.style.getPropertyValue('--my')).toBe('24px');
  });

  it('test_el_timeout_de_respaldo_se_limpia_al_desmontar', () => {
    vi.useFakeTimers();
    // Sin `requestAnimationFrame` el trabajo se agrupa con un `setTimeout`.
    Object.defineProperty(window, 'requestAnimationFrame', {
      value: undefined,
      writable: true,
      configurable: true,
    });

    const { getByTestId, unmount } = render(<Sonda />);
    const tarjeta = getByTestId('tarjeta');

    tarjeta.dispatchEvent(
      new MouseEvent('pointermove', { clientX: 7, clientY: 9, bubbles: true }),
    );

    // El componente se desmonta antes de que venza el temporizador.
    unmount();
    vi.advanceTimersByTime(200);

    // El callback pendiente no debe ejecutarse sobre un nodo ya desmontado.
    expect(tarjeta.style.getPropertyValue('--mx')).toBe('');
    expect(tarjeta.style.getPropertyValue('--my')).toBe('');
  });

  it('no hace nada si el puntero no está sobre una tarjeta', () => {
    const { getByTestId } = render(<Sonda />);
    const tarjeta = getByTestId('tarjeta');

    document.body.dispatchEvent(
      new MouseEvent('pointermove', { clientX: 5, clientY: 5, bubbles: true }),
    );
    pendientes[0]?.(0);

    expect(tarjeta.style.getPropertyValue('--mx')).toBe('');
  });
});
