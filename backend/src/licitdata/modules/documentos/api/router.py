"""Endpoints de documentos bajo demanda."""
import logging
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, UploadFile, status
from fastapi.responses import StreamingResponse
from psycopg_pool import ConnectionPool

from licitdata.modules.analisis.application.extractor import ExtractorTextos
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.errors import (
    PermisoDenegado,
    ReglaNegocio,
    exigir_analisis,
)
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.modules.ingesta.infrastructure.soda import SodaClient
from licitdata.shared.config import get_settings
from licitdata.shared.db import get_pool
from licitdata.shared.storage import get_almacenamiento

from ..application.service import DocumentosService, tipos_para
from ..infrastructure.archivos import SecopArchivosClient
from ..infrastructure.repository import PostgresDocumentosRepository
from .schemas import (
    DocumentoOut,
    DocumentosOut,
    SincronizacionDocumentosOut,
)

logger = logging.getLogger("licitdata.documentos")
_ROLES_CARGA = {Rol.ADMIN, Rol.SUPERADMIN, Rol.ANALISTA}

router = APIRouter(
    prefix="/api/v1/licitaciones/{codigo}/documentos", tags=["documentos"]
)


def get_service(pool: ConnectionPool = Depends(get_pool)) -> DocumentosService:
    settings = get_settings()
    soda = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    return DocumentosService(
        fuente=SecopArchivosClient(soda),
        repository=PostgresDocumentosRepository(pool),
        almacenamiento=get_almacenamiento(),
        max_mb=settings.documento_max_mb,
        max_descarga=settings.documentos_max_descarga,
        hosts_permitidos=settings.hosts_descarga,
    )


def get_extractor(pool: ConnectionPool = Depends(get_pool)) -> ExtractorTextos:
    return ExtractorTextos(PostgresDocumentosRepository(pool), get_almacenamiento())


def _extraer_en_fondo(extractor: ExtractorTextos, licitacion_id: int) -> None:
    try:
        extractor.extraer_pendientes(licitacion_id)
    except Exception:
        logger.exception("No se pudo extraer el texto del documento cargado")


def _descargar_en_fondo(servicio: DocumentosService, codigo: str) -> None:
    try:
        servicio.descargar_pendientes(codigo)
    finally:
        servicio.cerrar()


def _out(codigo: str, documento) -> DocumentoOut:
    return DocumentoOut(
        id=documento.id,
        id_documento=documento.id_documento,
        nombre=documento.nombre,
        descripcion=documento.descripcion,
        extension=documento.extension,
        tamano=documento.tamano,
        estado=documento.estado,
        error=documento.error,
        fecha_carga=documento.fecha_carga,
        origen=documento.origen,
        descarga_url=(
            f"/api/v1/licitaciones/{quote(codigo)}/documentos/{documento.id}/archivo"
            if documento.estado == "listo"
            else None
        ),
    )


@router.get("", response_model=DocumentosOut)
def listar_documentos(
    codigo: str,
    _: Usuario = Depends(get_current_user),
    service: DocumentosService = Depends(get_service),
) -> DocumentosOut:
    contexto, documentos = service.listar(codigo)
    return DocumentosOut(
        licitacion_id=contexto.licitacion_id,
        codigo=contexto.codigo,
        items=[_out(codigo, documento) for documento in documentos],
    )


@router.post(
    "",
    response_model=DocumentoOut,
    status_code=status.HTTP_201_CREATED,
)
async def subir_documento(
    codigo: str,
    background: BackgroundTasks,
    archivo: UploadFile = File(...),
    actor: Usuario = Depends(get_current_user),
    service: DocumentosService = Depends(get_service),
    extractor: ExtractorTextos = Depends(get_extractor),
) -> DocumentoOut:
    if actor.rol not in _ROLES_CARGA:
        raise PermisoDenegado("No puedes cargar documentos")
    # Se lee como máximo el límite configurado más un byte: un archivo mayor
    # nunca se carga entero en memoria, ni siquiera para rechazarlo.
    max_mb = get_settings().documento_max_mb
    limite = max_mb * 1024 * 1024 if max_mb > 0 else 0
    contenido = (
        await archivo.read(limite + 1) if limite else await archivo.read()
    )
    if limite and len(contenido) > limite:
        raise ReglaNegocio(f"El archivo supera el límite de {max_mb} MB")
    documento = service.subir(
        codigo,
        nombre=archivo.filename or "",
        contenido=contenido,
        subido_por=actor.id,
    )
    background.add_task(_extraer_en_fondo, extractor, documento.licitacion_id)
    return _out(codigo, documento)


@router.post(
    "/sincronizar",
    response_model=SincronizacionDocumentosOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def sincronizar_documentos(
    codigo: str,
    background: BackgroundTasks,
    actor: Usuario = Depends(get_current_user),
    service: DocumentosService = Depends(get_service),
) -> SincronizacionDocumentosOut:
    exigir_analisis(actor.rol)
    indexados = service.sincronizar(codigo)
    background.add_task(_descargar_en_fondo, service, codigo)
    return SincronizacionDocumentosOut(
        indexados=indexados, mensaje="Descarga de documentos programada"
    )


@router.get("/{documento_id}/archivo")
def descargar_documento(
    codigo: str,
    documento_id: int,
    _: Usuario = Depends(get_current_user),
    service: DocumentosService = Depends(get_service),
) -> StreamingResponse:
    documento, flujo = service.abrir(codigo, documento_id)
    nombre = quote(documento.nombre)
    return StreamingResponse(
        flujo,
        media_type=tipos_para(documento.extension),
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{nombre}"},
    )
