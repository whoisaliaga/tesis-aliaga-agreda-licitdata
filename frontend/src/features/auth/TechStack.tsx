import { STACK } from './stack';

/** "Built with" strip: the technologies behind the platform. */
export function TechStack() {
  return (
    <section className="tech-stack" aria-label="Tecnologías de la plataforma">
      <p className="tech-stack__title">Construido con</p>
      <ul className="tech-stack__list">
        {STACK.map((tecnologia) => (
          <li
            key={tecnologia.nombre}
            className="tech-stack__item"
            style={{ '--brand': tecnologia.color } as React.CSSProperties}
            title={tecnologia.nombre}
          >
            <svg viewBox="0 0 24 24" role="img" aria-hidden className="tech-stack__logo">
              <path d={tecnologia.path} />
            </svg>
            <span className="tech-stack__name">{tecnologia.nombre}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
