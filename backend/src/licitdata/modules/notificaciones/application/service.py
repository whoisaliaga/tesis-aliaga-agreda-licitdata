"""Caso de uso de notificaciones y alertas de cierre."""
from uuid import UUID

from licitdata.modules.identidad.domain.errors import ReglaNegocio

from ..domain.models import LicitacionAlerta, Notificacion, PreferenciaAlerta
from .ports import NotificacionesRepository

DIAS_VALIDOS = (1, 3, 5, 7, 10)
ALCANCES = ("seguidas", "participadas", "ambas")
DIAS_DEFAULT = [5, 3, 1]


class NotificacionesService:
    def __init__(self, repository: NotificacionesRepository) -> None:
        self._repo = repository

    def preferencia(self, usuario_id: UUID) -> PreferenciaAlerta:
        return self._repo.preferencia(usuario_id)

    def actualizar_preferencia(
        self,
        usuario_id: UUID,
        *,
        dias_antes: list[int],
        alcance: str,
        canal: str = "in-app",
    ) -> PreferenciaAlerta:
        dias = sorted({int(dia) for dia in dias_antes}, reverse=True)
        if not dias or any(dia not in DIAS_VALIDOS for dia in dias):
            raise ReglaNegocio(f"Días permitidos: {', '.join(map(str, DIAS_VALIDOS))}")
        if alcance not in ALCANCES:
            raise ReglaNegocio("Alcance inválido")
        if canal != "in-app":
            raise ReglaNegocio("Por ahora el único canal disponible es in-app")
        return self._repo.guardar_preferencia(
            usuario_id, dias_antes=dias, alcance=alcance, canal=canal
        )

    def generar_alertas(self) -> int:
        creadas = 0
        for preferencia in self._repo.preferencias_de_usuarios():
            for dias in preferencia.dias_antes:
                for licitacion in self._repo.licitaciones_para_alerta(
                    preferencia.usuario_id, dias, preferencia.alcance
                ):
                    if not self._repo.registrar_alerta(
                        preferencia.usuario_id,
                        licitacion.id,
                        dias,
                        licitacion.fecha_cierre.date(),
                    ):
                        continue
                    self._repo.crear_notificacion(
                        usuario_id=preferencia.usuario_id,
                        licitacion_id=licitacion.id,
                        licitacion_codigo=licitacion.codigo,
                        titulo=self._titulo(licitacion, dias),
                        mensaje=(
                            f"El proceso {licitacion.codigo} cierra en {dias} "
                            f"{'día' if dias == 1 else 'días'}."
                        ),
                    )
                    creadas += 1
        return creadas

    def listar(
        self, usuario_id: UUID, page: int, page_size: int
    ) -> tuple[list[Notificacion], int, int]:
        if page < 1 or not 1 <= page_size <= 100:
            raise ReglaNegocio("Paginación inválida")
        return self._repo.listar(usuario_id, (page - 1) * page_size, page_size)

    def no_leidas(self, usuario_id: UUID) -> int:
        return self._repo.contar_no_leidas(usuario_id)

    def marcar_leida(self, usuario_id: UUID, notificacion_id: int) -> None:
        if not self._repo.marcar_leida(usuario_id, notificacion_id):
            from licitdata.shared.errors import NotFoundError

            raise NotFoundError("Notificación no encontrada")

    def marcar_todas(self, usuario_id: UUID) -> int:
        return self._repo.marcar_todas(usuario_id)

    @staticmethod
    def _titulo(licitacion: LicitacionAlerta, dias: int) -> str:
        cuando = "hoy" if dias == 0 else f"en {dias} {'día' if dias == 1 else 'días'}"
        return f"Cierra {cuando}: {licitacion.nombre[:150]}"
