"""Dependencias de la vertical de identidad."""
from functools import lru_cache
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from licitdata.shared.config import get_settings
from licitdata.shared.db import get_pool
from licitdata.shared.security import decodificar_access_token
from licitdata.shared.storage import MinioStorage, get_almacenamiento

from ..application.service import IdentidadService
from ..domain.errors import NoAutenticado
from ..domain.models import Usuario
from ..infrastructure.hasher import Argon2Hasher
from ..infrastructure.notificador import LogNotificador
from ..infrastructure.repository import PostgresIdentidadRepository

_bearer = HTTPBearer(auto_error=False)


@lru_cache
def _hasher() -> Argon2Hasher:
    return Argon2Hasher()


@lru_cache
def _notificador() -> LogNotificador:
    return LogNotificador(get_settings())


@lru_cache
def _almacenamiento() -> MinioStorage:
    return get_almacenamiento()


def get_service() -> IdentidadService:
    return IdentidadService(
        repository=PostgresIdentidadRepository(get_pool()),
        hasher=_hasher(),
        notificador=_notificador(),
        settings=get_settings(),
        almacenamiento=_almacenamiento(),
    )


def get_current_user(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
    service: IdentidadService = Depends(get_service),
) -> Usuario:
    if credenciales is None:
        raise NoAutenticado("Sesión expirada")

    payload = decodificar_access_token(credenciales.credentials)
    if payload is None or not payload.get("sub"):
        raise NoAutenticado("Sesión expirada")

    try:
        usuario_id = UUID(payload["sub"])
    except ValueError as exc:
        raise NoAutenticado("Sesión expirada") from exc

    usuario = service.obtener_usuario(usuario_id)
    if usuario is None or not usuario.activo:
        raise NoAutenticado("Sesión expirada")
    return usuario
