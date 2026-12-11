"""Endpoints admin de sincronización."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, status
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import PermisoDenegado
from licitdata.modules.identidad.domain.models import Usuario
from licitdata.shared.config import get_settings
from licitdata.shared.db import get_pool

from ..application.service import IngestaService
from ..infrastructure.repository import PostgresIngestaRepository
from ..infrastructure.soda import SodaClient
from .schemas import IniciarSincronizacionIn, PaginaSincronizacionesOut, SincronizacionOut

router = APIRouter(prefix="/api/v1/admin/sincronizacion", tags=["ingesta"])
publico_router = APIRouter(prefix="/api/v1/sincronizacion", tags=["ingesta"])


def get_service(pool: ConnectionPool = Depends(get_pool)) -> IngestaService:
    settings = get_settings()
    fuente = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    return IngestaService(
        fuente,
        PostgresIngestaRepository(pool),
        fuente_proponentes=fuente,
        nits_empresa=settings.nits_empresa,
        retencion_meses=settings.retencion_meses,
    )


def _requiere_admin(actor: Usuario) -> None:
    if not actor.rol.es_privilegiado:
        raise PermisoDenegado("Requiere rol administrador")


@router.post("", response_model=SincronizacionOut, status_code=status.HTTP_202_ACCEPTED)
def iniciar_sincronizacion(
    body: IniciarSincronizacionIn,
    actor: Usuario = Depends(get_current_user),
    service: IngestaService = Depends(get_service),
) -> SincronizacionOut:
    """Encola la sincronización; la ejecuta el worker de ingesta."""
    _requiere_admin(actor)
    settings = get_settings()

    hasta = body.hasta or date.today()
    desde = body.desde or (hasta - timedelta(days=settings.sync_dias_atras))

    encolada = service.encolar(desde, hasta)
    return SincronizacionOut.model_validate(encolada)


@router.get("", response_model=PaginaSincronizacionesOut)
def historial(
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=20, ge=1, le=100),
    actor: Usuario = Depends(get_current_user),
    service: IngestaService = Depends(get_service),
) -> PaginaSincronizacionesOut:
    _requiere_admin(actor)
    sincronizaciones, total = service.historial(page=page, page_size=pageSize)
    return PaginaSincronizacionesOut(
        items=[SincronizacionOut.model_validate(item) for item in sincronizaciones],
        page=page,
        page_size=pageSize,
        total_records=total,
    )


@publico_router.get("/ultima")
def ultima_sincronizacion(
    _actor: Usuario = Depends(get_current_user),
    pool: ConnectionPool = Depends(get_pool),
) -> dict:
    """Fin de la última sincronización exitosa, visible para cualquier usuario."""
    with pool.connection() as conn:
        fila = conn.execute(
            "SELECT max(fin) FROM sincronizaciones WHERE estado = 'ok'"
        ).fetchone()
    return {"fin": fila[0] if fila else None}
