"""Casos de uso de la auditoría de actividad."""
from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import UUID

from licitdata.modules.identidad.domain.errors import ReglaNegocio

from ..domain.models import Actividad
from .ports import AuditoriaRepository

logger = logging.getLogger("licitdata.auditoria")

#: Acciones que se registran. La clave es (método, plantilla de la ruta).
#:
#: Solo entran las acciones con valor para una auditoría: consultas de un
#: proceso, exportaciones, cargas, análisis, respuestas y administración. Las
#: búsquedas del listado quedan fuera a propósito: son el ruido más frecuente
#: y no dice nada de qué hizo el usuario con el resultado.
ACCIONES_AUDITADAS: dict[tuple[str, str], str] = {
    ("GET", "/api/v1/licitaciones/{codigo}"): "licitacion_consultada",
    ("GET", "/api/v1/licitaciones/exportar"): "licitaciones_exportadas",
    ("GET", "/api/v1/licitaciones/{codigo}/documentos"): "documentos_consultados",
    ("GET", "/api/v1/licitaciones/{codigo}/oferentes"): "oferentes_consultados",
    ("POST", "/api/v1/licitaciones/{codigo}/documentos"): "documento_subido",
    ("POST", "/api/v1/licitaciones/{codigo}/documentos/sincronizar"): "documentos_sincronizados",
    ("POST", "/api/v1/licitaciones/{codigo}/oferentes/sincronizar"): "oferentes_sincronizados",
    ("POST", "/api/v1/analisis/presente/{codigo}"): "analisis_solicitado",
    ("POST", "/api/v1/analisis/presente/{codigo}/regenerar"): "analisis_regenerado",
    ("POST", "/api/v1/analisis/presente/{codigo}/revision"): "analisis_revisado",
    ("GET", "/api/v1/analisis/presente/{codigo}"): "analisis_consultado",
    ("GET", "/api/v1/analisis/presente/{codigo}/preguntas"): "preguntas_consultadas",
    ("PUT", "/api/v1/analisis/presente/{codigo}/preguntas"): "pregunta_respondida",
    ("GET", "/api/v1/analisis/presente/{codigo}/preguntas/historial"): "historial_consultado",
    ("GET", "/api/v1/analisis/presente/{codigo}/preguntas/exportar"): "preguntas_exportadas",
    ("POST", "/api/v1/admin/usuarios"): "usuario_creado",
    ("PATCH", "/api/v1/admin/usuarios/{usuario_id}/estado"): "usuario_estado_cambiado",
    ("PATCH", "/api/v1/admin/usuarios/{usuario_id}/rol"): "usuario_rol_cambiado",
    ("POST", "/api/v1/admin/usuarios/{usuario_id}/password"): "usuario_password_cambiada",
    ("POST", "/api/v1/admin/usuarios/{usuario_id}/reset-link"): "usuario_reset_generado",
    ("PUT", "/api/v1/admin/configuracion-ia"): "configuracion_ia_guardada",
    ("POST", "/api/v1/admin/sincronizacion"): "sincronizacion_solicitada",
    ("PUT", "/api/v1/admin/configuracion-ia/claves/{proveedor}"): "ia_clave_guardada",
    ("DELETE", "/api/v1/admin/configuracion-ia/claves/{proveedor}"): "ia_clave_eliminada",
    ("PUT", "/api/v1/admin/vigilancia/criterios"): "criterios_vigilancia_guardados",
}

#: Rutas que nunca se auditan: registrar la consulta de la propia auditoría
#: llenaría la bitácora de ruido y el efecto se realimenta solo.
RUTAS_EXCLUIDAS = frozenset({"/api/v1/admin/actividad", "/api/v1/admin/logs"})


class AuditoriaService:
    """Registro y consulta de la actividad de los usuarios."""

    def __init__(self, repository: AuditoriaRepository) -> None:
        self._repo = repository

    def registrar(
        self,
        *,
        usuario_id: UUID | None,
        email: str | None,
        accion: str,
        ip: str | None = None,
        user_agent: str | None = None,
        detalle: dict | None = None,
        exito: bool = True,
    ) -> int:
        """Registra una acción. Nunca rompe la operación que la originó."""
        try:
            return self._repo.registrar(
                usuario_id=usuario_id,
                email=email,
                accion=accion,
                exito=exito,
                ip=ip,
                user_agent=(user_agent or "")[:500] or None,
                detalle=detalle,
            )
        except Exception:
            logger.warning("No se pudo registrar la actividad %s", accion, exc_info=True)
            return 0

    def listar(
        self,
        *,
        usuario_id: UUID | None = None,
        email: str | None = None,
        accion: str | None = None,
        desde: datetime | None = None,
        hasta: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Actividad], int]:
        if page < 1 or not 1 <= page_size <= 100:
            raise ReglaNegocio("El tamaño de página debe estar entre 1 y 100")
        return self._repo.listar(
            usuario_id=usuario_id,
            email=email,
            accion=accion,
            desde=desde,
            hasta=hasta,
            offset=(page - 1) * page_size,
            limit=page_size,
        )

    def acciones_registradas(self) -> list[str]:
        """Acciones que la aplicación sabe registrar (para la ayuda de la interfaz)."""
        return sorted(set(ACCIONES_AUDITADAS.values()))

    def depurar(self, *, dias: int) -> int:
        return self._repo.depurar(dias=dias)

    @staticmethod
    def ahora() -> datetime:
        return datetime.now(UTC)
