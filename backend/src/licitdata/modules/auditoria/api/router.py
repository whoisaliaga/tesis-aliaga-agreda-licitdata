"""Endpoints de consulta de la actividad de los usuarios."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import PermisoDenegado
from licitdata.modules.identidad.domain.models import Usuario
from licitdata.shared.db import get_pool

from ..application.service import AuditoriaService
from ..infrastructure.repository import PostgresAuditoriaRepository
from .schemas import AccionesOut, ActividadOut, ActividadPaginaOut

router = APIRouter(prefix="/api/v1/admin/actividad", tags=["auditoria"])


def get_service(pool: ConnectionPool = Depends(get_pool)) -> AuditoriaService:
    return AuditoriaService(PostgresAuditoriaRepository(pool))


@router.get("", response_model=ActividadPaginaOut)
def listar_actividad(
    usuario: str | None = None,
    accion: str | None = None,
    desde: datetime | None = None,
    hasta: datetime | None = None,
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=100),
    actor: Usuario = Depends(get_current_user),
    service: AuditoriaService = Depends(get_service),
) -> ActividadPaginaOut:
    """Actividad registrada, con filtros por usuario, acción y fecha."""
    if not actor.rol.es_privilegiado:
        raise PermisoDenegado("Requiere rol administrador")

    usuario_id = None
    email = None
    if usuario:
        try:
            usuario_id = UUID(usuario)
        except (ValueError, TypeError):
            email = usuario.strip().lower()

    items, total = service.listar(
        usuario_id=usuario_id,
        email=email,
        accion=accion,
        desde=desde,
        hasta=hasta,
        page=page,
        page_size=pageSize,
    )
    return ActividadPaginaOut(
        items=[ActividadOut.model_validate(item) for item in items],
        page=page,
        page_size=pageSize,
        total_records=total,
    )


@router.get("/acciones", response_model=AccionesOut)
def listar_acciones(
    actor: Usuario = Depends(get_current_user),
    service: AuditoriaService = Depends(get_service),
) -> AccionesOut:
    """Acciones que la aplicación registra, para el filtro de la interfaz."""
    if not actor.rol.es_privilegiado:
        raise PermisoDenegado("Requiere rol administrador")
    return AccionesOut(acciones=service.acciones_registradas())
