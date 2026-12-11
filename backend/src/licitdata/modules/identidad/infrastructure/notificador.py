"""Notificador de recuperación.

En local escribe el enlace en el log. En producción falla de forma explícita
hasta que exista un adaptador de email real: nunca se filtran tokens por logs.
"""
import logging

from licitdata.shared.config import Settings

logger = logging.getLogger("licitdata.identidad.notificador")


class LogNotificador:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def enviar_reset(self, *, email: str, token: str, expira_minutos: int) -> None:
        if not self._settings.expose_reset_links:
            raise RuntimeError(
                "No hay notificador de email configurado. "
                "Define EXPOSE_RESET_LINKS=true solo en desarrollo."
            )

        url = f"{self._settings.app_public_url}/reset-password?token={token}"
        logger.info(
            "Reset de contraseña para %s (válido %s min): %s", email, expira_minutos, url
        )
