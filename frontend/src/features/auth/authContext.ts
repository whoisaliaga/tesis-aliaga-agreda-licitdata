import { createContext } from 'react';

import type { MfaRequired, Usuario } from './api';

export interface AuthContextValue {
  usuario: Usuario | null;
  cargando: boolean;
  iniciarSesion: (email: string, password: string) => Promise<MfaRequired | null>;
  iniciarMfa: (challenge: string, codigo: string) => Promise<void>;
  cerrarSesion: () => Promise<void>;
  actualizarUsuario: (usuario: Usuario) => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
