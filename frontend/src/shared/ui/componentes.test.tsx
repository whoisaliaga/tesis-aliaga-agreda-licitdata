// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { brand } from '../brand';
import { BrandLogos } from './BrandLogos';
import { EmptyState } from './EmptyState';
import { PageHeader } from './PageHeader';
import { StatCard } from './StatCard';
import { StatusPill } from './StatusPill';

afterEach(cleanup);

describe('StatusPill', () => {
  it('aplica el tono y traduce alias de color', () => {
    const { container } = render(<StatusPill tono="cyan">Activo</StatusPill>);

    expect(container.querySelector('.pill--blue')).not.toBeNull();
    expect(screen.getByText('Activo')).toBeTruthy();
  });

  it('usa el tono neutro por defecto', () => {
    const { container } = render(<StatusPill>Sin estado</StatusPill>);

    expect(container.querySelector('.pill--neutral')).not.toBeNull();
  });
});

describe('StatCard', () => {
  it('es clicable y marca el estado activo', () => {
    const alClick = vi.fn();
    render(<StatCard label="Abiertas" value="645" active onClick={alClick} />);

    const tarjeta = screen.getByTestId('kpi-abiertas');
    fireEvent.click(tarjeta);

    expect(alClick).toHaveBeenCalledTimes(1);
    expect(tarjeta.getAttribute('aria-pressed')).toBe('true');
    expect(tarjeta.className).toContain('is-active');
  });

  it('no es un botón sin onClick', () => {
    render(<StatCard label="En curso" value="65" />);

    expect(screen.getByTestId('kpi-en-curso').tagName).toBe('DIV');
  });

  it('muestra un guion mientras carga', () => {
    render(<StatCard label="Seguidas" value="9" loading />);

    expect(screen.getByText('—')).toBeTruthy();
  });
});

describe('EmptyState', () => {
  it('renderiza título, descripción y acción', () => {
    render(
      <EmptyState icon={<span>i</span>} title="Sin resultados" description="Prueba otros filtros" action={<button>Limpiar</button>} />,
    );

    expect(screen.getByText('Sin resultados')).toBeTruthy();
    expect(screen.getByText('Prueba otros filtros')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Limpiar' })).toBeTruthy();
  });
});

describe('PageHeader', () => {
  it('muestra título, descripción y acciones', () => {
    render(<PageHeader title="Licitaciones" description="Procesos" actions={<button>Exportar</button>} />);

    expect(screen.getByRole('heading', { name: 'Licitaciones' })).toBeTruthy();
    expect(screen.getByText('Procesos')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Exportar' })).toBeTruthy();
  });
});

describe('BrandLogos', () => {
  it('siempre muestra el nombre propio de la aplicación y ningún logo de terceros', () => {
    render(<BrandLogos />);

    expect(screen.getByText(brand.productName)).toBeTruthy();
    expect(screen.queryAllByRole('img')).toHaveLength(0);
  });

  it('muestra SECOP solo cuando se pide', () => {
    render(<BrandLogos withSecop />);

    expect(screen.getByText(brand.productName)).toBeTruthy();
    expect(screen.getAllByRole('img')).toHaveLength(1);
    expect(screen.getByAltText(/Agencia Nacional de Contratación Pública/)).toBeTruthy();
  });
});
