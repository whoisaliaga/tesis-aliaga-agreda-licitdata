import { brand } from '../brand';

interface BrandLogosProps {
  /** Muestra también el logo de la Agencia Nacional de Contratación Pública (SECOP). */
  withSecop?: boolean;
  height?: number;
}

/** Proporción del logo empaquetado: fija el ancho para evitar saltos. */
const ANCHO_SECOP = 530 / 257;

/** El nombre propio del producto va siempre; el logo de SECOP solo en la entrada a la plataforma. */
export function BrandLogos({ withSecop = false, height = 28 }: BrandLogosProps) {
  return (
    <div className="brand-logos">
      <span className="brand-logos__wordmark" style={{ fontSize: Math.round(height * 0.75) }}>
        {brand.productName}
      </span>
      {withSecop && (
        <>
          <span className="brand-logos__divider" aria-hidden />
          <img
            src={brand.logos.secop}
            alt="Agencia Nacional de Contratación Pública — Colombia Compra Eficiente"
            height={height + 12}
            width={Math.round((height + 12) * ANCHO_SECOP)}
            loading="lazy"
            decoding="async"
            className="brand-logos__secop"
          />
        </>
      )}
    </div>
  );
}
