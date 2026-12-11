"""Middleware que registra la actividad de los usuarios.

Dos cosas se registran en cada petición autenticada:

1. La **última actividad** de la sesión y del usuario, con un ritmo propio
   (una vez por minuto y sesión). Con eso se mide cuánto estuvo el usuario:
   la diferencia entre el inicio de la sesión y su última actividad.
2. La **acción** que corresponde a la ruta, cuando la ruta está en la lista
   curada de `ACCIONES_AUDITADAS`. La lista se compara por método y
   plantilla de ruta, así que el registro no depende de que cada handler se
   acuerde de auditar.

Las escrituras van a un hilo aparte (`run_in_threadpool`): el bucle de eventos
no espera a la base de datos y la respuesta no se retrasa más que lo que
tarda el registro.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any
from uuid import UUID

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import Response

from licitdata.shared.security import decodificar_access_token

from .service import ACCIONES_AUDITADAS, RUTAS_EXCLUIDAS, AuditoriaService

logger = logging.getLogger("licitdata.auditoria")

#: Cada cuánto se escribe la última actividad de una sesión. Una vez por
#: minuto alcanza para medir la permanencia y evita una escritura por petición.
VENTANA_ACTIVIDAD_SEGUNDOS = 60

#: Tamaño máximo del registro en memoria de "ya escribí esta sesión". El
#: mapa no crece sin límite: si se pasa del máximo, se limpian las entradas
#: viejas.
MAXIMO_SESIONES_EN_MEMORIA = 5000


class RegistroActividad:
    """Decide cuándo se escribe la última actividad de cada sesión."""

    def __init__(self, ventana: int = VENTANA_ACTIVIDAD_SEGUNDOS) -> None:
        self._ventana = ventana
        self._ultima: dict[str, float] = {}
        self._lock = threading.Lock()

    def toca(self, sesion_id: str | None) -> bool:
        """True si esta sesión ya puede escribir su última actividad."""
        if not sesion_id:
            return False
        ahora = time.monotonic()
        with self._lock:
            previa = self._ultima.get(sesion_id)
            if previa is not None and ahora - previa < self._ventana:
                return False
            self._ultima[sesion_id] = ahora
            if len(self._ultima) > MAXIMO_SESIONES_EN_MEMORIA:
                self._ultima = {
                    clave: valor
                    for clave, valor in self._ultima.items()
                    if ahora - valor < self._ventana
                }
        return True


def _detalle(request: Request) -> dict[str, Any] | None:
    """Lo relevante de la petición: los parámetros de la ruta."""
    parametros = request.scope.get("path_params") or {}
    if not parametros:
        return None
    return {clave: str(valor) for clave, valor in parametros.items()}


def _usuario_y_sesion(request: Request) -> tuple[UUID, UUID | None, str | None] | None:
    """El usuario y la sesión, leídos del token de acceso (sin tocar la base)."""
    autorizacion = request.headers.get("authorization", "")
    if not autorizacion.lower().startswith("bearer "):
        return None
    payload = decodificar_access_token(autorizacion.split(" ", 1)[1].strip())
    if not payload or not payload.get("sub"):
        return None
    try:
        usuario_id = UUID(payload["sub"])
    except (ValueError, TypeError):
        return None
    sesion_id = None
    if payload.get("sid"):
        try:
            sesion_id = UUID(payload["sid"])
        except (ValueError, TypeError):
            sesion_id = None
    email = payload.get("email")
    return usuario_id, sesion_id, email if isinstance(email, str) else None


def instalar_middleware_auditoria(
    app: Any,
    *,
    servicio: AuditoriaService,
    registro: RegistroActividad,
    marcar_sesion: Callable[[UUID, UUID | None], None],
) -> None:
    """Registra la actividad de las peticiones autenticadas."""

    @app.middleware("http")
    async def _auditoria(request: Request, call_next: Any) -> Response:
        respuesta = await call_next(request)
        await _registrar(request, respuesta)
        return respuesta

    async def _registrar(request: Request, respuesta: Response) -> None:
        """Registra la actividad. Un fallo aquí nunca rompe la petición."""
        try:
            await _registrar_actividad(request, respuesta)
        except Exception:
            logger.warning(
                "No se pudo registrar la actividad de %s %s",
                request.method,
                request.url.path,
                exc_info=True,
            )

    async def _registrar_actividad(request: Request, respuesta: Response) -> None:
        ruta = request.scope.get("route")
        plantilla = getattr(ruta, "path", None)
        if not plantilla or plantilla in RUTAS_EXCLUIDAS:
            return
        accion = ACCIONES_AUDITADAS.get((request.method, plantilla))
        if accion is None:
            return
        identified = _usuario_y_sesion(request)
        if identified is None:
            return
        usuario_id, sesion_id, email = identified
        ip = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent")

        if registro.toca(str(sesion_id) if sesion_id else None):
            try:
                await run_in_threadpool(marcar_sesion, usuario_id, sesion_id)
            except Exception:
                logger.warning("No se pudo actualizar la última actividad", exc_info=True)

        await run_in_threadpool(
            servicio.registrar,
            usuario_id=usuario_id,
            email=email,
            accion=accion,
            ip=ip,
            user_agent=user_agent,
            detalle=_detalle(request),
            exito=respuesta.status_code < 400,
        )
