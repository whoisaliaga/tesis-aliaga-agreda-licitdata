"""Endpoints de notificaciones y preferencias de alertas."""
from fastapi import APIRouter, Depends, Query, Response
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Usuario
from licitdata.shared.db import get_pool

from ..application.service import NotificacionesService
from ..infrastructure.repository import PostgresNotificacionesRepository
from .schemas import (
    MarcarOut,
    NoLeidasOut,
    NotificacionesOut,
    NotificacionOut,
    PreferenciaIn,
    PreferenciaOut,
)

router = APIRouter(prefix="/api/v1/notificaciones", tags=["notificaciones"])


def get_service(pool: ConnectionPool = Depends(get_pool)) -> NotificacionesService:
    return NotificacionesService(PostgresNotificacionesRepository(pool))


@router.get("", response_model=NotificacionesOut)
def listar(
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    usuario: Usuario = Depends(get_current_user),
    service: NotificacionesService = Depends(get_service),
) -> NotificacionesOut:
    items, total, no_leidas = service.listar(usuario.id, page, pageSize)
    return NotificacionesOut(
        items=[NotificacionOut.model_validate(item) for item in items],
        page=page,
        page_size=pageSize,
        total_records=total,
        no_leidas=no_leidas,
    )


@router.get("/no-leidas/count", response_model=NoLeidasOut)
def contar_no_leidas(
    usuario: Usuario = Depends(get_current_user),
    service: NotificacionesService = Depends(get_service),
) -> NoLeidasOut:
    return NoLeidasOut(no_leidas=service.no_leidas(usuario.id))


@router.get("/preferencias", response_model=PreferenciaOut)
def obtener_preferencias(
    usuario: Usuario = Depends(get_current_user),
    service: NotificacionesService = Depends(get_service),
) -> PreferenciaOut:
    return PreferenciaOut.model_validate(service.preferencia(usuario.id))


@router.put("/preferencias", response_model=PreferenciaOut)
def actualizar_preferencias(
    body: PreferenciaIn,
    usuario: Usuario = Depends(get_current_user),
    service: NotificacionesService = Depends(get_service),
) -> PreferenciaOut:
    preferencia = service.actualizar_preferencia(
        usuario.id,
        dias_antes=body.dias_antes,
        alcance=body.alcance,
        canal=body.canal,
    )
    return PreferenciaOut.model_validate(preferencia)


@router.post("/leer-todas", response_model=MarcarOut)
def marcar_todas(
    usuario: Usuario = Depends(get_current_user),
    service: NotificacionesService = Depends(get_service),
) -> MarcarOut:
    return MarcarOut(actualizadas=service.marcar_todas(usuario.id))


@router.post("/{notificacion_id}/leer", status_code=204)
def marcar_leida(
    notificacion_id: int,
    usuario: Usuario = Depends(get_current_user),
    service: NotificacionesService = Depends(get_service),
) -> Response:
    service.marcar_leida(usuario.id, notificacion_id)
    return Response(status_code=204)
