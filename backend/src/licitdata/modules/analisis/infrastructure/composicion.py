"""Composición del servicio de análisis (compartida por la API y el worker)."""
from functools import lru_cache

from psycopg_pool import ConnectionPool

from licitdata.modules.documentos.application.service import DocumentosService
from licitdata.modules.documentos.infrastructure.archivos import SecopArchivosClient
from licitdata.modules.documentos.infrastructure.repository import (
    PostgresDocumentosRepository,
)
from licitdata.modules.ingesta.infrastructure.soda import SodaClient
from licitdata.modules.ofertas.application.service import OfertasService
from licitdata.modules.ofertas.infrastructure.repository import PostgresOfertasRepository
from licitdata.modules.ofertas.infrastructure.soda import SodaOfertas
from licitdata.shared.config import get_settings
from licitdata.shared.storage import get_almacenamiento

from ...ia.infrastructure.analizador import crear_analizador
from ..application.extractor import ExtractorTextos
from ..application.service import AnalisisService
from .repository import PostgresAnalisisRepository


@lru_cache(maxsize=4)
def crear_servicio(pool: ConnectionPool) -> AnalisisService:
    """Servicio de análisis del proceso, uno por pool de conexiones.

    Antes se armaba uno por petición: eso abría dos clientes HTTP de SODA y
    un `MinioStorage` en cada request de análisis, sin cerrarlos nunca.
    """
    settings = get_settings()
    # Un solo cliente SODA para documentos y oferentes: la conexión HTTP es
    # compartida y se reutiliza entre ambos.
    soda = SodaClient(
        settings.secop_base_url,
        app_token=settings.secop_app_token,
        page_size=settings.soda_page_size,
        timeout=settings.soda_timeout,
    )
    almacenamiento = get_almacenamiento()
    documentos_repo = PostgresDocumentosRepository(pool)
    documentos = DocumentosService(
        fuente=SecopArchivosClient(soda),
        repository=documentos_repo,
        almacenamiento=almacenamiento,
        max_mb=settings.documento_max_mb,
        max_descarga=settings.documentos_max_descarga,
    )
    ofertas = OfertasService(SodaOfertas(soda), PostgresOfertasRepository(pool))
    return AnalisisService(
        repository=PostgresAnalisisRepository(pool),
        documentos=documentos,
        ofertas=ofertas,
        extractor=ExtractorTextos(documentos_repo, almacenamiento),
        analizador=crear_analizador(pool),
    )
