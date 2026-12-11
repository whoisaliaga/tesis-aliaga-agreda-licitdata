"""Endpoints admin de configuración de IA."""
import logging

from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import PermisoDenegado
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.modules.identidad.infrastructure.repository import PostgresIdentidadRepository
from licitdata.shared.db import get_pool

from ..application.service import ConfiguracionIAService
from ..infrastructure.repository import PostgresConfiguracionIARepository
from .schemas import (
    ActualizarConfiguracionIAIn,
    ConfiguracionIAOut,
    GuardarClaveIn,
    PruebaIAOut,
)

logger = logging.getLogger("licitdata.configuracion_ia")

router = APIRouter(
    prefix="/api/v1/admin/configuracion-ia", tags=["configuracion-ia"]
)


def get_service(pool: ConnectionPool = Depends(get_pool)) -> ConfiguracionIAService:
    return ConfiguracionIAService(PostgresConfiguracionIARepository(pool))


def _requiere_admin(actor: Usuario) -> None:
    if not actor.rol.es_privilegiado:
        raise PermisoDenegado("Requiere rol administrador")


def _requiere_superadmin(actor: Usuario) -> None:
    if actor.rol is not Rol.SUPERADMIN:
        raise PermisoDenegado("Solo un superadmin puede cambiar las API keys")


class Auditor:
    """Registra en la auditoría los cambios de API keys (nunca la key)."""

    def __init__(self, pool: ConnectionPool) -> None:
        self._repo = PostgresIdentidadRepository(pool)

    def registrar(self, *, accion: str, exito: bool, actor: Usuario, proveedor: str) -> None:
        try:
            self._repo.registrar_evento(
                accion=accion,
                exito=exito,
                usuario_id=actor.id,
                email=actor.email,
                detalle={"proveedor": proveedor},
            )
        except Exception:  # noqa: BLE001 - la auditoría no corta la operación
            logger.warning("No se pudo auditar %s", accion, exc_info=True)


def get_auditor(pool: ConnectionPool = Depends(get_pool)) -> Auditor:
    return Auditor(pool)


@router.get("", response_model=ConfiguracionIAOut)
def obtener(
    actor: Usuario = Depends(get_current_user),
    service: ConfiguracionIAService = Depends(get_service),
) -> ConfiguracionIAOut:
    _requiere_admin(actor)
    return ConfiguracionIAOut.model_validate(service.obtener())


@router.put("", response_model=ConfiguracionIAOut)
def actualizar(
    body: ActualizarConfiguracionIAIn,
    actor: Usuario = Depends(get_current_user),
    service: ConfiguracionIAService = Depends(get_service),
) -> ConfiguracionIAOut:
    _requiere_admin(actor)
    configuracion = service.actualizar(
        actor_id=actor.id,
        modelo=body.modelo,
        api_key=body.api_key,
        proveedor_clave=body.proveedor,
    )
    return ConfiguracionIAOut.model_validate(configuracion)


@router.post("/probar", response_model=PruebaIAOut)
def probar(
    actor: Usuario = Depends(get_current_user),
    service: ConfiguracionIAService = Depends(get_service),
) -> PruebaIAOut:
    _requiere_admin(actor)
    ok, mensaje = service.probar()
    return PruebaIAOut(ok=ok, mensaje=mensaje)


@router.put("/claves/{proveedor}", response_model=ConfiguracionIAOut)
def guardar_clave(
    proveedor: str,
    body: GuardarClaveIn,
    actor: Usuario = Depends(get_current_user),
    service: ConfiguracionIAService = Depends(get_service),
    auditor: Auditor = Depends(get_auditor),
) -> ConfiguracionIAOut:
    """Valida la key contra el proveedor y, si responde bien, la guarda cifrada."""
    _requiere_superadmin(actor)
    try:
        configuracion = service.guardar_clave(
            actor_id=actor.id, proveedor_clave=proveedor, api_key=body.api_key
        )
    except Exception:
        auditor.registrar(accion="ia_clave_guardar", exito=False, actor=actor, proveedor=proveedor)
        raise
    auditor.registrar(accion="ia_clave_guardar", exito=True, actor=actor, proveedor=proveedor)
    return ConfiguracionIAOut.model_validate(configuracion)


@router.delete("/claves/{proveedor}", response_model=ConfiguracionIAOut)
def borrar_clave(
    proveedor: str,
    actor: Usuario = Depends(get_current_user),
    service: ConfiguracionIAService = Depends(get_service),
    auditor: Auditor = Depends(get_auditor),
) -> ConfiguracionIAOut:
    _requiere_superadmin(actor)
    configuracion = service.borrar_clave(proveedor_clave=proveedor)
    auditor.registrar(accion="ia_clave_borrar", exito=True, actor=actor, proveedor=proveedor)
    return ConfiguracionIAOut.model_validate(configuracion)
