import { useQuery } from '@tanstack/react-query';
import type { Rule } from 'antd/es/form';

import { apiGet } from '../../shared/api/client';
import type { components } from '../../shared/api/schema';

type Politica = components['schemas']['PoliticaPasswordOut'];

// Valores previos a la respuesta del servidor: son los de por defecto, y la API
// vuelve a validar de todos modos.
const POR_DEFECTO: Politica = { minLength: 12, requiereMixta: false };

/** Reglas de contraseña vigentes en el servidor, listas para un `Form.Item`. */
export function usePoliticaPassword(): { politica: Politica; reglas: Rule[]; ayuda: string } {
  const { data } = useQuery({
    queryKey: ['auth', 'politica-password'],
    queryFn: () => apiGet<Politica>('/api/v1/auth/politica-password'),
    staleTime: Infinity,
  });
  const politica = data ?? POR_DEFECTO;
  const reglas: Rule[] = [
    { required: true, message: 'Ingresa la nueva contraseña' },
    { min: politica.minLength, message: `Debe tener al menos ${politica.minLength} caracteres` },
    ...(politica.requiereMixta
      ? [
          {
            validator: (_: unknown, valor: string | undefined) =>
              !valor || (/[A-Za-z]/.test(valor) && /\d/.test(valor))
                ? Promise.resolve()
                : Promise.reject(new Error('Debe combinar letras y números')),
          },
        ]
      : []),
  ];
  const ayuda = `Mínimo ${politica.minLength} caracteres${politica.requiereMixta ? ', con letras y números' : ''}.`;
  return { politica, reglas, ayuda };
}
