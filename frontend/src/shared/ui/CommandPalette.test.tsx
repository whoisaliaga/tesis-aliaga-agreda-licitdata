// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CommandPalette, type Comando } from './CommandPalette';

afterEach(cleanup);

// jsdom no implementa getComputedStyle con pseudo-elementos (lo usa el bloqueo de scroll del Modal).
const getComputedStyleOriginal = window.getComputedStyle.bind(window);
window.getComputedStyle = ((elemento: Element) => getComputedStyleOriginal(elemento)) as typeof window.getComputedStyle;

function armar() {
  const irLicitaciones = vi.fn();
  const irCatalogos = vi.fn();
  const alCerrar = vi.fn();
  const alBuscar = vi.fn();
  const comandos: Comando[] = [
    { key: 'l', label: 'Licitaciones', run: irLicitaciones },
    { key: 'c', label: 'Catálogos', run: irCatalogos },
  ];
  render(<CommandPalette open onClose={alCerrar} comandos={comandos} onBuscar={alBuscar} />);
  return { irLicitaciones, irCatalogos, alCerrar, alBuscar, entrada: screen.getByPlaceholderText(/Ir a una sección/) };
}

describe('CommandPalette', () => {
  it('lista los comandos y filtra por texto', () => {
    const { entrada } = armar();
    expect(screen.getByText('Licitaciones')).toBeTruthy();
    expect(screen.getByText('Catálogos')).toBeTruthy();

    fireEvent.change(entrada, { target: { value: 'catá' } });

    expect(screen.queryByText('Licitaciones')).toBeNull();
    expect(screen.getByText('Catálogos')).toBeTruthy();
  });

  it('ejecuta el comando elegido con flechas y Enter', () => {
    const { entrada, irCatalogos, alCerrar } = armar();

    fireEvent.keyDown(entrada, { key: 'ArrowDown' });
    fireEvent.keyDown(entrada, { key: 'Enter' });

    expect(irCatalogos).toHaveBeenCalledTimes(1);
    expect(alCerrar).toHaveBeenCalled();
  });

  it('ofrece buscar licitaciones con el texto libre', () => {
    const { entrada, alBuscar } = armar();

    fireEvent.change(entrada, { target: { value: 'nube' } });
    fireEvent.keyDown(entrada, { key: 'ArrowDown' });
    fireEvent.keyDown(entrada, { key: 'Enter' });

    expect(alBuscar).toHaveBeenCalledWith('nube');
  });

  it('muestra "Sin resultados" si nada coincide y no hay búsqueda libre', () => {
    cleanup();
    render(<CommandPalette open onClose={() => {}} comandos={[{ key: 'a', label: 'Inicio', run: () => {} }]} />);

    fireEvent.change(screen.getByPlaceholderText(/Ir a una sección/), { target: { value: 'zzz' } });

    expect(screen.getByText('Sin resultados')).toBeTruthy();
  });
});
