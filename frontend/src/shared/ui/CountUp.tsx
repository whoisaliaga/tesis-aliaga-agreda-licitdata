import { useEffect, useRef, useState } from 'react';

interface CountUpProps {
  valor: number | undefined;
  formato: (valor: number | undefined) => string;
  duracionMs?: number;
}

function sinMovimiento(): boolean {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
}

/** Cifra que sube desde 0 al aparecer. El valor final va siempre en `aria-label`. */
export function CountUp({ valor, formato, duracionMs = 900 }: CountUpProps) {
  const [mostrado, setMostrado] = useState<number | undefined>(() =>
    valor === undefined || sinMovimiento() ? valor : 0,
  );
  const animado = useRef(false);

  useEffect(() => {
    if (valor === undefined) return;
    if (animado.current || sinMovimiento()) {
      const id = requestAnimationFrame(() => setMostrado(valor));
      return () => cancelAnimationFrame(id);
    }
    animado.current = true;
    const inicio = performance.now();
    let id = 0;
    const paso = (ahora: number) => {
      const t = Math.min(1, (ahora - inicio) / duracionMs);
      setMostrado(Math.round(valor * (1 - (1 - t) ** 4)));
      if (t < 1) id = requestAnimationFrame(paso);
    };
    id = requestAnimationFrame(paso);
    return () => cancelAnimationFrame(id);
  }, [valor, duracionMs]);

  return <span aria-label={formato(valor)}>{formato(mostrado)}</span>;
}
