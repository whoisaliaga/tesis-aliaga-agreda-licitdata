// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { ThemeProvider } from './ThemeProvider';
import { useTheme } from './themeContext';

function Sonda() {
  const { mode, toggle } = useTheme();
  return (
    <button type="button" onClick={toggle}>
      {mode}
    </button>
  );
}

beforeEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute('data-theme');
});
afterEach(cleanup);

describe('ThemeProvider', () => {
  it('usa el tema guardado y lo refleja en <html>', () => {
    localStorage.setItem('licitdata-theme', 'dark');

    render(
      <ThemeProvider>
        <Sonda />
      </ThemeProvider>,
    );

    expect(screen.getByRole('button').textContent).toBe('dark');
    expect(document.documentElement.dataset.theme).toBe('dark');
  });

  it('alterna y persiste la elección', () => {
    localStorage.setItem('licitdata-theme', 'light');
    render(
      <ThemeProvider>
        <Sonda />
      </ThemeProvider>,
    );

    act(() => {
      fireEvent.click(screen.getByRole('button'));
    });

    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(localStorage.getItem('licitdata-theme')).toBe('dark');
  });

  it('falla con claridad fuera del proveedor', () => {
    expect(() => render(<Sonda />)).toThrow(/ThemeProvider/);
  });
});
