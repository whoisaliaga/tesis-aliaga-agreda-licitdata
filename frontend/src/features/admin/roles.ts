export const ROL_LABEL: Record<string, string> = {
  superadmin: 'SuperAdmin',
  admin: 'Admin',
  analista: 'Analista',
};

const ROL_COLOR: Record<string, string> = {
  superadmin: 'red',
  admin: 'orange',
  analista: 'blue',
};

export function etiquetaRol(rol: string): { label: string; color: string } {
  return { label: ROL_LABEL[rol] ?? rol, color: ROL_COLOR[rol] ?? 'default' };
}

export function rolesGestionables(rolActor: string): string[] {
  return rolActor === 'superadmin'
    ? ['superadmin', 'admin', 'analista']
    : ['analista'];
}

export function esAdministrador(rol: string | undefined): boolean {
  return rol === 'admin' || rol === 'superadmin';
}

/**
 * Puede pedir análisis, revisarlos y responder sus preguntas.
 *
 * `analista` es el rol base del sistema: no hay un rol de solo lectura. La API
 * aplica la misma regla; esto evita ofrecer un botón que el servidor rechace.
 */
export function esAnalista(rol: string | undefined): boolean {
  return rol === 'analista' || esAdministrador(rol);
}
