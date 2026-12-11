"""Endpoints de catálogos maestros."""
from fastapi import APIRouter, Depends, Response
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.shared.cache import cached_json
from licitdata.shared.config import get_settings
from licitdata.shared.db import get_pool

from ..application.listar_catalogos import ListarCatalogos
from ..infrastructure.repository import PostgresCatalogosRepository
from .schemas import (
    AreaNegocioOut,
    CatalogosOut,
    DepartamentoOut,
    EstadoLicitacionOut,
    MonedaOut,
    TipoLicitacionOut,
)

# Solo con sesión: incluye información comercial (las áreas de negocio de la
# empresa) y ningún flujo previo al login los necesita.
router = APIRouter(
    prefix="/api/v1/catalogos",
    tags=["catalogos"],
    dependencies=[Depends(get_current_user)],
)


def get_use_case(pool: ConnectionPool = Depends(get_pool)) -> ListarCatalogos:
    return ListarCatalogos(PostgresCatalogosRepository(pool))


@router.get("", response_model=CatalogosOut)
def obtener_catalogos(use_case: ListarCatalogos = Depends(get_use_case)) -> Response:
    # Los catálogos cambian con una migración o una ingesta, no por petición:
    # se sirven desde Redis unos minutos y se recalculan si no está.
    cuerpo = cached_json(
        "catalogos:v1",
        get_settings().catalogos_ttl_s,
        lambda: CatalogosOut.model_validate(use_case.completo()).model_dump_json(
            by_alias=True
        ),
    )
    return Response(content=cuerpo, media_type="application/json")


@router.get("/estados-licitacion", response_model=list[EstadoLicitacionOut])
def listar_estados(use_case: ListarCatalogos = Depends(get_use_case)):
    return [EstadoLicitacionOut.model_validate(item) for item in use_case.estados()]


@router.get("/tipos-licitacion", response_model=list[TipoLicitacionOut])
def listar_tipos(use_case: ListarCatalogos = Depends(get_use_case)):
    return [TipoLicitacionOut.model_validate(item) for item in use_case.tipos()]


@router.get("/monedas", response_model=list[MonedaOut])
def listar_monedas(use_case: ListarCatalogos = Depends(get_use_case)):
    return [MonedaOut.model_validate(item) for item in use_case.monedas()]


@router.get("/areas-negocio", response_model=list[AreaNegocioOut])
def listar_areas(use_case: ListarCatalogos = Depends(get_use_case)):
    return [AreaNegocioOut.model_validate(item) for item in use_case.areas()]


@router.get("/departamentos", response_model=list[DepartamentoOut])
def listar_departamentos(use_case: ListarCatalogos = Depends(get_use_case)):
    return [DepartamentoOut.model_validate(item) for item in use_case.departamentos()]
