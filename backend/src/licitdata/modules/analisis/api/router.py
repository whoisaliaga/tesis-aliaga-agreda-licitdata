"""Endpoints del análisis Presente."""
import csv
import io
import logging

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse
from psycopg_pool import ConnectionPool

from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import DemasiadasSolicitudes, exigir_analisis
from licitdata.modules.identidad.domain.models import Usuario
from licitdata.shared.csv_seguro import celda_segura
from licitdata.shared.db import get_pool
from licitdata.shared.errors import NotFoundError, ServicioNoDisponible
from licitdata.shared.ratelimit import analisis_cuota
from licitdata.shared.schemas import ErrorOut

from ..application.service import AnalisisService
from ..infrastructure.composicion import crear_servicio
from ..infrastructure.progreso import ProgresoRepository
from ..infrastructure.respuestas import RespuestasRepository, hash_pregunta
from ..infrastructure.revisiones import RevisionesRepository
from .schemas import (
    AnalisisInicioOut,
    AnalisisListOut,
    AnalisisOut,
    PreguntaOut,
    ProgresoOut,
    RespuestaHistorialOut,
    RespuestaIn,
    RevisionHistorialOut,
    RevisionIn,
)

router = APIRouter(prefix="/api/v1/analisis/presente", tags=["analisis"])

logger = logging.getLogger("licitdata.analisis.api")


def get_service(pool: ConnectionPool = Depends(get_pool)) -> AnalisisService:
    return crear_servicio(pool)


def _clave_cuota(usuario: Usuario) -> str:
    return f"analisis:{usuario.id}"


def _consumir_cuota(usuario: Usuario) -> None:
    """Consume una unidad del cupo de regeneraciones.

    Encolar o regenerar un análisis consume tokens del proveedor de IA, así
    que hay un cupo por usuario. Si el cupero no se puede aplicar (Redis
    caído) la operación se rechaza: servirla sin el guard multiplicaría el
    consumo de IA justo cuando debe protegerse.
    """
    resultado = analisis_cuota.consumir(_clave_cuota(usuario))
    if resultado.degradado:
        raise ServicioNoDisponible(
            "No se puede aplicar el límite de regeneraciones en este momento. "
            "Reintente en unos segundos."
        )
    if not resultado.permitido:
        raise DemasiadasSolicitudes(
            f"Demasiadas regeneraciones de análisis. Reintente en {resultado.espera_s}s",
            headers={"Retry-After": str(resultado.espera_s)},
        )


def _devolver_cuota(usuario: Usuario) -> None:
    """Devuelve la unidad consumida cuando el trabajo no llegó a hacerse.

    El reembolso es *best effort*: si falla (Redis caído, error inesperado),
    se registra y se sigue. El error que tiene que ver el cliente es el del
    trabajo que falló, no el del reembolso.
    """
    try:
        analisis_cuota.devolver(_clave_cuota(usuario))
    except Exception:
        logger.warning(
            "No se pudo devolver la unidad de cupo del usuario %s", usuario.id, exc_info=True
        )


@router.get("", response_model=AnalisisListOut)
def listar_analisis(
    limite: int = Query(default=20, ge=1, le=100),
    _: Usuario = Depends(get_current_user),
    service: AnalisisService = Depends(get_service),
) -> AnalisisListOut:
    return AnalisisListOut(
        items=[AnalisisOut.desde(analisis) for analisis in service.listar(limite)]
    )


@router.post(
    "/{codigo}",
    response_model=AnalisisInicioOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        403: {"description": "El rol no permite iniciar el análisis", "model": ErrorOut},
        404: {"description": "La licitación no existe", "model": ErrorOut},
        429: {"description": "Se agotó el cupo de regeneraciones del usuario", "model": ErrorOut},
        503: {"description": "No se puede aplicar el cupo de regeneraciones", "model": ErrorOut},
    },
)
def iniciar_analisis(
    codigo: str,
    usuario: Usuario = Depends(get_current_user),
    service: AnalisisService = Depends(get_service),
) -> AnalisisInicioOut:
    """Encola el análisis de una licitación.

    Encolar dispara una llamada al proveedor de IA, así que consume una unidad del
    cupo del usuario: **20 regeneraciones por usuario y hora**, en ventana
    deslizante (una ráfaga que cruza el límite de la ventana no recupera el cupo
    entero). El cupo es por usuario, no por sesión ni por IP.

    - Si el trabajo no llega a hacerse (la aplicación falla, o se reutiliza un
      análisis que ya está en cola), la unidad consumida se devuelve.
    - `429` incluye la cabecera `Retry-After` con los segundos que faltan.
    - Si Redis no responde, la cuota **falla cerrada**: el endpoint responde `503`
      en vez de servir la operación sin el límite. La métrica
      `analisis_cuota_degradada_total` hace visible el modo degradado y la alerta
      A16 lo vigila.

    Exige el rol de análisis: un rol inferior recibe `403`.
    """
    exigir_analisis(usuario.rol)
    # Validar antes de consumir cupo: una licitación inexistente no lo gasta.
    service.verificar_licitacion(codigo)
    # Encolar el análisis dispara una llamada al proveedor de IA: hay cupo.
    _consumir_cuota(usuario)
    try:
        analisis, iniciado = service.iniciar(codigo, usuario.id)
    except Exception:
        _devolver_cuota(usuario)
        raise
    if not iniciado:
        # Se reutiliza el análisis existente: no hubo trabajo nuevo que cobre.
        _devolver_cuota(usuario)
    # El análisis queda en cola ('pendiente'); lo toma el worker de análisis.
    return AnalisisInicioOut(
        analisis=AnalisisOut.desde(analisis),
        iniciado=iniciado,
        mensaje=(
            "Análisis en curso"
            if iniciado
            else "Se reutiliza el análisis existente para este proceso"
        ),
    )


@router.get("/{codigo}", response_model=AnalisisOut)
def obtener_analisis(
    codigo: str,
    _: Usuario = Depends(get_current_user),
    service: AnalisisService = Depends(get_service),
) -> AnalisisOut:
    return AnalisisOut.desde(service.obtener(codigo))


@router.post(
    "/{codigo}/regenerar",
    response_model=AnalisisInicioOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        403: {"description": "El rol no permite regenerar el análisis", "model": ErrorOut},
        404: {"description": "La licitación no existe", "model": ErrorOut},
        429: {"description": "Se agotó el cupo de regeneraciones del usuario", "model": ErrorOut},
        503: {"description": "No se puede aplicar el cupo de regeneraciones", "model": ErrorOut},
    },
)
def regenerar_analisis(
    codigo: str,
    usuario: Usuario = Depends(get_current_user),
    service: AnalisisService = Depends(get_service),
) -> AnalisisInicioOut:
    """Vuelve a encolar el análisis de una licitación.

    Regenerar consume la misma cuota que encolar: 20 regeneraciones por usuario y
    hora, en ventana deslizante, con `Retry-After` en el `429` y fallo cerrado (`503`)
    cuando Redis no responde. El detalle está en `POST /{codigo}`.

    Exige el rol de análisis: un rol inferior recibe `403`.
    """
    exigir_analisis(usuario.rol)
    # Validar antes de consumir cupo: una licitación inexistente no debe gastarlo.
    service.verificar_licitacion(codigo)
    # Regenerar vuelve a consumir tokens del proveedor de IA: hay cupo por usuario.
    _consumir_cuota(usuario)
    try:
        analisis, iniciado = service.regenerar(codigo, usuario.id)
    except Exception:
        _devolver_cuota(usuario)
        raise
    if not iniciado:
        # No se creó trabajo nuevo: la unidad consumida se devuelve.
        _devolver_cuota(usuario)
    # El análisis queda en cola ('pendiente'); lo toma el worker de análisis.
    return AnalisisInicioOut(
        analisis=AnalisisOut.desde(analisis),
        iniciado=iniciado,
        mensaje=(
            "Análisis en curso"
            if iniciado
            else "Hay un análisis en curso; se conserva el existente"
        ),
    )


def _revisiones(pool: ConnectionPool = Depends(get_pool)) -> RevisionesRepository:
    return RevisionesRepository(pool)


@router.post(
    "/{codigo}/revision",
    response_model=AnalisisOut,
    responses={403: {"description": "El rol no permite revisar el análisis", "model": ErrorOut}},
)
def revisar_analisis(
    codigo: str,
    cuerpo: RevisionIn,
    usuario: Usuario = Depends(get_current_user),
    service: AnalisisService = Depends(get_service),
    revisiones: RevisionesRepository = Depends(_revisiones),
) -> AnalisisOut:
    exigir_analisis(usuario.rol)
    analisis = service.revisar(codigo, usuario.id, cuerpo.notas)
    revisiones.agregar(
        analisis.licitacion_id,
        usuario.id,
        cuerpo.acuerdo,
        analisis.recomendacion,
        cuerpo.notas,
    )
    return AnalisisOut.desde(analisis)


@router.get("/{codigo}/revisiones", response_model=list[RevisionHistorialOut])
def historial_revisiones(
    codigo: str,
    _usuario: Usuario = Depends(get_current_user),
    repo: RevisionesRepository = Depends(_revisiones),
) -> list[RevisionHistorialOut]:
    licitacion_id = repo.licitacion_id(codigo)
    if licitacion_id is None:
        raise NotFoundError("No existe la licitación")
    return [RevisionHistorialOut(**fila) for fila in repo.listar(licitacion_id)]


def _respuestas(pool: ConnectionPool = Depends(get_pool)) -> RespuestasRepository:
    return RespuestasRepository(pool)


def _preguntas(repo: RespuestasRepository, codigo: str) -> list[PreguntaOut]:
    licitacion_id = repo.licitacion_id(codigo)
    if licitacion_id is None:
        raise NotFoundError("No existe la licitación")
    guardadas = repo.listar(licitacion_id)
    salida: list[PreguntaOut] = []
    vistas: set[str] = set()
    for texto in repo.preguntas_actuales(licitacion_id):
        clave = hash_pregunta(texto)
        vistas.add(clave)
        previa = guardadas.get(clave)
        salida.append(
            PreguntaOut(
                hash=clave,
                pregunta=texto,
                respuesta=previa["respuesta"] if previa else None,
                respondido_por=previa["respondido_por"] if previa else None,
                respondido_en=previa["respondido_en"] if previa else None,
            )
        )
    for clave, previa in guardadas.items():
        if clave not in vistas:
            salida.append(
                PreguntaOut(
                    hash=clave,
                    pregunta=previa["pregunta"],
                    respuesta=previa["respuesta"],
                    respondido_por=previa["respondido_por"],
                    respondido_en=previa["respondido_en"],
                    vigente=False,
                )
            )
    return salida


@router.get("/{codigo}/preguntas", response_model=list[PreguntaOut])
def listar_preguntas(
    codigo: str,
    _usuario: Usuario = Depends(get_current_user),
    repo: RespuestasRepository = Depends(_respuestas),
) -> list[PreguntaOut]:
    return _preguntas(repo, codigo)


@router.get(
    "/{codigo}/preguntas/historial",
    response_model=list[RespuestaHistorialOut],
    responses={
        403: {"description": "El rol no permite leer el historial", "model": ErrorOut},
        404: {"description": "La licitación no existe", "model": ErrorOut},
    },
)
def historial_preguntas(
    codigo: str,
    usuario: Usuario = Depends(get_current_user),
    repo: RespuestasRepository = Depends(_respuestas),
) -> list[RespuestaHistorialOut]:
    """Versiones anteriores de las respuestas.

    Cada vez que un analista sobrescribe la respuesta de otro, o la borra, la
    versión anterior queda registrada con su autor y su fecha.

    Exige el mismo rol que la escritura de respuestas (`exigir_analisis`): el
    historial es material de análisis (quién respondió qué y cuándo), no una
    lectura general del proceso.

    Alcance: `listar_preguntas` sigue siendo de lectura para cualquier
    usuario autenticado (comportamiento preexistente, que este cambio no
    toca) y el historial no expone ningún dato que las preguntas vigentes no
    expongan: solo añade la metadata de la versión (`id` y `version`).
    """
    exigir_analisis(usuario.rol)
    licitacion_id = repo.licitacion_id(codigo)
    if licitacion_id is None:
        raise NotFoundError("No existe la licitación")
    return [
        RespuestaHistorialOut(**fila) for fila in repo.listar_historial(licitacion_id)
    ]


@router.put(
    "/{codigo}/preguntas",
    response_model=list[PreguntaOut],
    responses={
        403: {"description": "El rol no permite responder las preguntas", "model": ErrorOut},
        404: {"description": "La licitación no existe", "model": ErrorOut},
    },
)
def responder_pregunta(
    codigo: str,
    cuerpo: RespuestaIn,
    usuario: Usuario = Depends(get_current_user),
    repo: RespuestasRepository = Depends(_respuestas),
) -> list[PreguntaOut]:
    exigir_analisis(usuario.rol)
    licitacion_id = repo.licitacion_id(codigo)
    if licitacion_id is None:
        raise NotFoundError("No existe la licitación")
    if cuerpo.respuesta.strip():
        repo.guardar(licitacion_id, cuerpo.pregunta, cuerpo.respuesta.strip(), usuario.id)
    else:
        repo.borrar(licitacion_id, hash_pregunta(cuerpo.pregunta))
    return _preguntas(repo, codigo)


@router.get("/{codigo}/preguntas/exportar")
def exportar_preguntas(
    codigo: str,
    _usuario: Usuario = Depends(get_current_user),
    repo: RespuestasRepository = Depends(_respuestas),
) -> StreamingResponse:
    buffer = io.StringIO()
    buffer.write("\ufeff")
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(["Pregunta", "Respuesta", "Respondido por", "Fecha", "Vigente"])
    for p in _preguntas(repo, codigo):
        escritor.writerow(
            [
                celda_segura(p.pregunta),
                celda_segura(p.respuesta or ""),
                celda_segura(p.respondido_por or ""),
                p.respondido_en.isoformat(timespec="minutes") if p.respondido_en else "",
                "sí" if p.vigente else "no",
            ]
        )
    nombre = f"preguntas-{codigo}.csv"
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/{codigo}/progreso", response_model=ProgresoOut)
def progreso_extraccion(
    codigo: str,
    _usuario: Usuario = Depends(get_current_user),
    pool: ConnectionPool = Depends(get_pool),
) -> ProgresoOut:
    avance = ProgresoRepository(pool).texto(codigo)
    if avance is None:
        raise NotFoundError("No existe la licitación")
    return ProgresoOut(con_texto=avance[0], total=avance[1])
