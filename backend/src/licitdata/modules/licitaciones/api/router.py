"""Endpoints de licitaciones: listado, detalle, seguimiento y estadísticas."""
import csv
import io
import itertools
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Usuario
from licitdata.shared.csv_seguro import PREFIJOS_FORMULA, celda_segura
from licitdata.shared.db import get_pool

from ..application.service import LicitacionesService
from ..domain.models import FiltrosLicitacion
from ..infrastructure.repository import PostgresLicitacionesRepository
from .schemas import (
    EstadoConteoOut,
    LicitacionDetalleOut,
    PaginaLicitacionesOut,
)

router = APIRouter(prefix="/api/v1/licitaciones", tags=["licitaciones"])


_PREFIJOS_FORMULA = PREFIJOS_FORMULA

# Filas del CSV por fragmento: el export se transmite por tramos en lugar de
# armar un único `StringIO` con las 10.000 filas.
_LOTE_EXPORT = 200

_CABECERA_EXPORT = [
    "codigo_externo",
    "nombre",
    "organismo",
    "estado",
    "modalidad",
    "monto_estimado",
    "moneda",
    "fecha_publicacion",
    "fecha_cierre",
    "respuestas",
    "proveedores_unicos",
    "participamos",
    "seguida",
]


def _celda_segura(valor: object) -> object:
    """Neutraliza fórmulas (CSV injection): Excel ejecuta celdas que empiezan con = + - @."""
    return celda_segura(valor)


def get_service(pool: ConnectionPool = Depends(get_pool)) -> LicitacionesService:
    return LicitacionesService(PostgresLicitacionesRepository(pool))


@router.get("", response_model=PaginaLicitacionesOut)
def listar(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    search: str | None = None,
    estado: list[int] | None = Query(default=None),
    tipo: str | None = None,
    organismo: str | None = None,
    fecha_desde: date | None = Query(default=None, alias="fechaDesde"),
    fecha_hasta: date | None = Query(default=None, alias="fechaHasta"),
    area: int | None = None,
    sin_clasificar: bool | None = Query(default=None, alias="sinClasificar"),
    monto_desde: Decimal | None = Query(default=None, alias="montoDesde"),
    monto_hasta: Decimal | None = Query(default=None, alias="montoHasta"),
    departamento: str | None = None,
    ciudad: str | None = None,
    con_fecha_cierre: bool | None = Query(default=None, alias="conFechaCierre"),
    oferentes_desde: int | None = Query(default=None, alias="oferentesDesde", ge=0),
    oferentes_hasta: int | None = Query(default=None, alias="oferentesHasta", ge=0),
    sort_by: str = Query(default="fecha_publicacion", alias="sortBy"),
    sort_dir: str = Query(default="desc", alias="sortDir"),
    solo_seguidas: bool = Query(default=False, alias="soloSeguidas"),
    solo_abiertas: bool = Query(default=False, alias="soloAbiertas"),
    solo_en_curso: bool = Query(default=False, alias="soloEnCurso"),
    respuestas_desde: int | None = Query(default=None, alias="respuestasDesde", ge=0),
    respuestas_hasta: int | None = Query(default=None, alias="respuestasHasta", ge=0),
    solo_participadas: bool = Query(default=False, alias="soloParticipadas"),
    usuario: Usuario = Depends(get_current_user),
    service: LicitacionesService = Depends(get_service),
) -> PaginaLicitacionesOut:
    filtros = FiltrosLicitacion(
        page=page,
        page_size=page_size,
        search=search,
        estados=tuple(estado or ()),
        tipo=tipo,
        organismo=organismo,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        area=area,
        sin_clasificar=sin_clasificar,
        monto_desde=monto_desde,
        monto_hasta=monto_hasta,
        departamento=departamento,
        ciudad=ciudad,
        con_fecha_cierre=con_fecha_cierre,
        oferentes_desde=oferentes_desde,
        oferentes_hasta=oferentes_hasta,
        sort_by=sort_by,
        sort_dir=sort_dir,
        solo_seguidas=solo_seguidas,
        solo_abiertas=solo_abiertas,
        solo_en_curso=solo_en_curso,
        solo_participadas=solo_participadas,
        respuestas_desde=respuestas_desde,
        respuestas_hasta=respuestas_hasta,
    )
    pagina = service.listar(usuario_id=usuario.id, filtros=filtros)
    return PaginaLicitacionesOut.model_validate(pagina)


@router.get("/estadisticas-estado", response_model=list[EstadoConteoOut])
def estadisticas_por_estado(
    area: int | None = None,
    sin_clasificar: bool | None = Query(default=None, alias="sinClasificar"),
    _: Usuario = Depends(get_current_user),
    service: LicitacionesService = Depends(get_service),
) -> list[EstadoConteoOut]:
    conteos = service.estadisticas(area=area, sin_clasificar=sin_clasificar)
    return [EstadoConteoOut.model_validate(conteo) for conteo in conteos]


@router.get("/seguidas", response_model=PaginaLicitacionesOut)
def listar_seguidas(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    search: str | None = None,
    usuario: Usuario = Depends(get_current_user),
    service: LicitacionesService = Depends(get_service),
) -> PaginaLicitacionesOut:
    filtros = FiltrosLicitacion(
        page=page,
        page_size=page_size,
        search=search,
        solo_seguidas=True,
    )
    pagina = service.listar(usuario_id=usuario.id, filtros=filtros)
    return PaginaLicitacionesOut.model_validate(pagina)


@router.get("/exportar")
def exportar(
    search: str | None = None,
    estado: list[int] | None = Query(default=None),
    tipo: str | None = None,
    organismo: str | None = None,
    fecha_desde: date | None = Query(default=None, alias="fechaDesde"),
    fecha_hasta: date | None = Query(default=None, alias="fechaHasta"),
    area: int | None = None,
    sin_clasificar: bool | None = Query(default=None, alias="sinClasificar"),
    monto_desde: Decimal | None = Query(default=None, alias="montoDesde"),
    monto_hasta: Decimal | None = Query(default=None, alias="montoHasta"),
    departamento: str | None = None,
    ciudad: str | None = None,
    con_fecha_cierre: bool | None = Query(default=None, alias="conFechaCierre"),
    oferentes_desde: int | None = Query(default=None, alias="oferentesDesde", ge=0),
    oferentes_hasta: int | None = Query(default=None, alias="oferentesHasta", ge=0),
    respuestas_desde: int | None = Query(default=None, alias="respuestasDesde", ge=0),
    respuestas_hasta: int | None = Query(default=None, alias="respuestasHasta", ge=0),
    sort_by: str = Query(default="fecha_publicacion", alias="sortBy"),
    sort_dir: str = Query(default="desc", alias="sortDir"),
    solo_seguidas: bool = Query(default=False, alias="soloSeguidas"),
    solo_abiertas: bool = Query(default=False, alias="soloAbiertas"),
    solo_en_curso: bool = Query(default=False, alias="soloEnCurso"),
    solo_participadas: bool = Query(default=False, alias="soloParticipadas"),
    usuario: Usuario = Depends(get_current_user),
    service: LicitacionesService = Depends(get_service),
) -> StreamingResponse:
    filtros = FiltrosLicitacion(
        search=search,
        estados=tuple(estado or ()),
        tipo=tipo,
        organismo=organismo,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        area=area,
        sin_clasificar=sin_clasificar,
        monto_desde=monto_desde,
        monto_hasta=monto_hasta,
        departamento=departamento,
        ciudad=ciudad,
        con_fecha_cierre=con_fecha_cierre,
        oferentes_desde=oferentes_desde,
        oferentes_hasta=oferentes_hasta,
        respuestas_desde=respuestas_desde,
        respuestas_hasta=respuestas_hasta,
        sort_by=sort_by,
        sort_dir=sort_dir,
        solo_seguidas=solo_seguidas,
        solo_abiertas=solo_abiertas,
        solo_en_curso=solo_en_curso,
        solo_participadas=solo_participadas,
    )
    # La consulta se ejecuta ANTES de que empiece la respuesta: el repositorio
    # abre el cursor y pide el primer tramo aquí. Si la base falla, el error
    # sale como 500; si no, el cliente nunca recibe un 200 con un CSV truncado.
    iterador = iter(service.exportar(usuario_id=usuario.id, filtros=filtros))
    try:
        primera = next(iterador)
    except StopIteration:
        primera = None
    filas = itertools.chain((primera,) if primera is not None else (), iterador)

    def generar():
        buffer = io.StringIO()
        buffer.write("\ufeff")
        escritor = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
        escritor.writerow(_CABECERA_EXPORT)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)

        try:
            for indice, fila in enumerate(filas, start=1):
                escritor.writerow(
                    [
                        _celda_segura(fila.codigo_externo),
                        _celda_segura(fila.nombre),
                        _celda_segura(fila.organismo or ""),
                        fila.estado_nombre,
                        fila.tipo_codigo,
                        fila.monto_estimado if fila.monto_estimado is not None else "",
                        fila.moneda_iso or "",
                        fila.fecha_publicacion.isoformat() if fila.fecha_publicacion else "",
                        fila.fecha_cierre.isoformat() if fila.fecha_cierre else "",
                        fila.respuestas_count,
                        fila.proveedores_unicos_count,
                        "si" if fila.participamos else "no",
                        "si" if fila.seguida else "no",
                    ]
                )
                if indice % _LOTE_EXPORT == 0:
                    yield buffer.getvalue()
                    buffer.seek(0)
                    buffer.truncate(0)
            if buffer.tell():
                yield buffer.getvalue()
        finally:
            # Si el cliente se desconecta a media transmisión, el iterador del
            # repositorio se cierra aquí: no queda ninguna conexión del pool
            # retenida por el export.
            cerrar = getattr(iterador, "close", None)
            if callable(cerrar):
                cerrar()

    nombre = quote("licitaciones.csv")
    return StreamingResponse(
        generar(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{nombre}"},
    )


@router.get("/{codigo}", response_model=LicitacionDetalleOut)
def detalle(
    codigo: str,
    usuario: Usuario = Depends(get_current_user),
    service: LicitacionesService = Depends(get_service),
) -> LicitacionDetalleOut:
    licitacion = service.detalle(codigo=codigo, usuario_id=usuario.id)
    return LicitacionDetalleOut.model_validate(licitacion)


@router.put("/{codigo}/seguimiento", status_code=204)
def seguir(
    codigo: str,
    usuario: Usuario = Depends(get_current_user),
    service: LicitacionesService = Depends(get_service),
) -> Response:
    service.seguir(usuario_id=usuario.id, codigo=codigo)
    return Response(status_code=204)


@router.delete("/{codigo}/seguimiento", status_code=204)
def dejar_de_seguir(
    codigo: str,
    usuario: Usuario = Depends(get_current_user),
    service: LicitacionesService = Depends(get_service),
) -> Response:
    service.dejar_de_seguir(usuario_id=usuario.id, codigo=codigo)
    return Response(status_code=204)
