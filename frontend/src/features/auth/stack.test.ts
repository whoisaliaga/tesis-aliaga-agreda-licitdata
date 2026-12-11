import { describe, expect, it } from 'vitest';

import { STACK } from './stack';

describe('STACK', () => {
  it('lists each technology once with a brand color and a local SVG path', () => {
    const nombres = STACK.map((t) => t.nombre);

    expect(nombres).toEqual([
      'Docker', 'PostgreSQL', 'Python', 'FastAPI', 'React', 'MiniMax',
      'Redis', 'MinIO', 'Telegram', 'Grafana', 'Prometheus',
    ]);
    for (const tecnologia of STACK) {
      expect(tecnologia.color).toMatch(/^#[0-9A-F]{6}$/);
      expect(tecnologia.path.length).toBeGreaterThan(20);
    }
  });
});
