"""Endpoints admin de los criterios de la vigilancia."""
from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import PermisoDenegado
from licitdata.modules.identidad.domain.models import Usuario
from licitdata.shared.db import get_pool

from ..application.criterios import CriteriosService
from ..domain.scoring import CriteriosScoring
from ..infrastructure.criterios import PostgresCriteriosRepository

router = APIRouter(prefix="/api/v1/admin/vigilancia/criterios", tags=["vigilancia"])


class CriteriosIO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    keywords: dict[str, int] = Field(default_factory=dict)
    exclusiones: list[str] = Field(default_factory=list)
    areas: list[int] = Field(default_factory=list)
    entidades: list[str] = Field(default_factory=list)
    monto_minimo: float | None = None
    monto_maximo: float | None = None
    banda_baja: int = 30
    banda_alta: int = 80
    configurados: bool = True


def get_criterios_service(pool: ConnectionPool = Depends(get_pool)) -> CriteriosService:
    return CriteriosService(PostgresCriteriosRepository(pool))


def _requiere_admin(actor: Usuario) -> None:
    if not actor.rol.es_privilegiado:
        raise PermisoDenegado("Requiere rol administrador")


def _salida(criterios: CriteriosScoring | None) -> CriteriosIO:
    if criterios is None:
        return CriteriosIO(configurados=False)
    return CriteriosIO(
        keywords=criterios.keywords,
        exclusiones=criterios.exclusiones,
        areas=criterios.areas,
        entidades=criterios.entidades,
        monto_minimo=criterios.monto_minimo,
        monto_maximo=criterios.monto_maximo,
        banda_baja=criterios.banda_baja,
        banda_alta=criterios.banda_alta,
    )


@router.get("", response_model=CriteriosIO)
def obtener(
    actor: Usuario = Depends(get_current_user),
    service: CriteriosService = Depends(get_criterios_service),
) -> CriteriosIO:
    _requiere_admin(actor)
    return _salida(service.obtener())


@router.put("", response_model=CriteriosIO)
def actualizar(
    body: CriteriosIO,
    actor: Usuario = Depends(get_current_user),
    service: CriteriosService = Depends(get_criterios_service),
) -> CriteriosIO:
    _requiere_admin(actor)
    criterios = service.actualizar(
        CriteriosScoring(
            keywords=body.keywords,
            exclusiones=body.exclusiones,
            areas=body.areas,
            entidades=body.entidades,
            monto_minimo=body.monto_minimo,
            monto_maximo=body.monto_maximo,
            banda_baja=body.banda_baja,
            banda_alta=body.banda_alta,
        ),
        actor_id=actor.id,
    )
    return _salida(criterios)
