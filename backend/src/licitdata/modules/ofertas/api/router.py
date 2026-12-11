"""Endpoints de oferentes por licitación."""
from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import exigir_analisis
from licitdata.modules.identidad.domain.models import Usuario
from licitdata.modules.ingesta.infrastructure.soda import SodaClient
from licitdata.shared.config import get_settings
from licitdata.shared.db import get_pool

from ..application.service import OfertasService
from ..infrastructure.repository import PostgresOfertasRepository
from ..infrastructure.soda import SodaOfertas
from .schemas import OferenteOut, OferentesOut, SincronizacionOferentesOut

router = APIRouter(
    prefix="/api/v1/licitaciones/{codigo}/oferentes", tags=["ofertas"]
)


def get_service(pool: ConnectionPool = Depends(get_pool)) -> OfertasService:
    settings = get_settings()
    soda = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    return OfertasService(SodaOfertas(soda), PostgresOfertasRepository(pool))


@router.get("", response_model=OferentesOut)
def listar_oferentes(
    codigo: str,
    _: Usuario = Depends(get_current_user),
    service: OfertasService = Depends(get_service),
) -> OferentesOut:
    contexto, oferentes = service.listar(codigo)
    return OferentesOut(
        licitacion_id=contexto.licitacion_id,
        codigo=contexto.codigo,
        items=[OferenteOut.model_validate(oferente) for oferente in oferentes],
    )


@router.post("/sincronizar", response_model=SincronizacionOferentesOut)
def sincronizar_oferentes(
    codigo: str,
    actor: Usuario = Depends(get_current_user),
    service: OfertasService = Depends(get_service),
) -> SincronizacionOferentesOut:
    exigir_analisis(actor.rol)
    try:
        sincronizados = service.sincronizar_licitacion(codigo)
    finally:
        service.cerrar()
    return SincronizacionOferentesOut(
        sincronizados=sincronizados, mensaje="Oferentes actualizados"
    )
