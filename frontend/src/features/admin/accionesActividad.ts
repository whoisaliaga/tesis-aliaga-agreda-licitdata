export interface InfoAccion {
  etiqueta: string;
  categoria: string;
}

/** Human labels for the audited action codes (backend ACCIONES_AUDITADAS). */
export const ACCIONES: Record<string, InfoAccion> = {
  licitacion_consultada: { etiqueta: 'Consultó un proceso', categoria: 'Procesos' },
  licitaciones_exportadas: { etiqueta: 'Exportó procesos', categoria: 'Procesos' },
  documentos_consultados: { etiqueta: 'Consultó documentos', categoria: 'Documentos' },
  documento_subido: { etiqueta: 'Subió un documento', categoria: 'Documentos' },
  documentos_sincronizados: { etiqueta: 'Sincronizó documentos', categoria: 'Documentos' },
  oferentes_consultados: { etiqueta: 'Consultó oferentes', categoria: 'Procesos' },
  oferentes_sincronizados: { etiqueta: 'Sincronizó oferentes', categoria: 'Procesos' },
  analisis_solicitado: { etiqueta: 'Solicitó un análisis con IA', categoria: 'Análisis' },
  analisis_regenerado: { etiqueta: 'Regeneró un análisis', categoria: 'Análisis' },
  analisis_revisado: { etiqueta: 'Revisó un análisis', categoria: 'Análisis' },
  analisis_consultado: { etiqueta: 'Consultó un análisis', categoria: 'Análisis' },
  preguntas_consultadas: { etiqueta: 'Consultó preguntas', categoria: 'Análisis' },
  pregunta_respondida: { etiqueta: 'Respondió una pregunta', categoria: 'Análisis' },
  historial_consultado: { etiqueta: 'Consultó el historial de respuestas', categoria: 'Análisis' },
  preguntas_exportadas: { etiqueta: 'Exportó respuestas', categoria: 'Análisis' },
  usuario_creado: { etiqueta: 'Creó un usuario', categoria: 'Administración' },
  usuario_estado_cambiado: { etiqueta: 'Activó o desactivó un usuario', categoria: 'Administración' },
  usuario_rol_cambiado: { etiqueta: 'Cambió el rol de un usuario', categoria: 'Administración' },
  usuario_password_cambiada: { etiqueta: 'Cambió la contraseña de un usuario', categoria: 'Administración' },
  usuario_reset_generado: { etiqueta: 'Generó un enlace de recuperación', categoria: 'Administración' },
  configuracion_ia_guardada: { etiqueta: 'Cambió proveedor o modelo de IA', categoria: 'Administración' },
  ia_clave_guardada: { etiqueta: 'Cargó una API key de IA', categoria: 'Administración' },
  ia_clave_eliminada: { etiqueta: 'Quitó una API key de IA', categoria: 'Administración' },
  criterios_vigilancia_guardados: { etiqueta: 'Cambió los criterios de vigilancia', categoria: 'Administración' },
  sincronizacion_solicitada: { etiqueta: 'Lanzó una sincronización', categoria: 'Administración' },
};

export const CATEGORIAS = ['Procesos', 'Documentos', 'Análisis', 'Administración', 'Otras'];

export function infoAccion(codigo: string): InfoAccion {
  return ACCIONES[codigo] ?? { etiqueta: codigo, categoria: 'Otras' };
}

/** Select options grouped by category, keeping only the codes the backend reports. */
export function opcionesAgrupadas(codigos: string[]) {
  return CATEGORIAS.map((categoria) => ({
    label: categoria,
    options: codigos
      .filter((codigo) => infoAccion(codigo).categoria === categoria)
      .map((codigo) => ({ value: codigo, label: infoAccion(codigo).etiqueta }))
      .sort((a, b) => a.label.localeCompare(b.label, 'es')),
  })).filter((grupo) => grupo.options.length > 0);
}
