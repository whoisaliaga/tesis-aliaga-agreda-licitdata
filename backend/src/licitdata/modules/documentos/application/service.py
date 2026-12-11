"""Caso de uso de documentos bajo demanda."""
import hashlib
import logging
from collections.abc import Iterator
from dataclasses import replace
from urllib.parse import urlparse

import httpx

from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.ingesta.domain.evidencia import ConsultaFuente, TrazaRecopilacion
from licitdata.shared.errors import NotFoundError
from licitdata.shared.metrics import DOCUMENTOS_DESCARGAS
from licitdata.shared.storage import Almacenamiento

from ..domain.models import ContextoLicitacion, Documento, DocumentoFuente
from .ports import DocumentosRepository, FuenteDocumentos

logger = logging.getLogger("licitdata.documentos")

FUENTE_PROCESOS = "SECOP II - Procesos"

_HEADERS_DESCARGA = {
    "User-Agent": "Mozilla/5.0 (compatible; LicitData/0.1)",
    "Referer": "https://community.secop.gov.co/",
    "Accept": "application/pdf,application/octet-stream,*/*",
}

# Dominios oficiales desde los que se descargan documentos. La lista se puede
# ampliar por `.env` (DESCARGA_HOSTS_PERMITIDOS) para el registro del cliente.
HOSTS_DESCARGA_POR_DEFECTO = (
    "secop.gov.co",
    "datos.gov.co",
    "colombia.gov.co",
    "contratacion.gov.co",
    "colombiacompra.gov.co",
)

_MAX_REDIRECCIONES = 3

# Documentos por llamada al repositorio al indexar. El lote del ciclo se
# persiste en trozos: un fallo en un trozo no puede descartar lo ya indexado
# (un lote de todo o nada repetía el mismo fallo en cada ciclo y no avanzaba).
_LOTE_INDEXACION = 2000

_CONTENT_TYPES = {
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "zip": "application/zip",
}


def _host_permitido(host: str | None, permitidos: tuple[str, ...]) -> bool:
    normalizado = (host or "").lower().rstrip(".")
    return any(
        normalizado == dominio or normalizado.endswith("." + dominio)
        for dominio in permitidos
    )


def validar_url_descarga(url: str, hosts_permitidos: tuple[str, ...]) -> None:
    """Rechaza esquemas y hosts fuera de la lista antes de abrir la conexión."""
    partes = urlparse(url)
    if partes.scheme != "https":
        raise ReglaNegocio("La descarga de documentos debe usar https")
    if not _host_permitido(partes.hostname, hosts_permitidos):
        raise ReglaNegocio(f"Host no permitido para descarga: {partes.hostname}")


def leer_documento(
    url: str,
    *,
    max_bytes: int,
    hosts_permitidos: tuple[str, ...],
    timeout: float = 60,
) -> bytes:
    """Descarga con tope, validando cada salto de redirección.

    El cuerpo se corta durante el streaming: si supera el límite no se sigue
    leyendo ni se acumula el resto en memoria.
    """
    actual = url
    for _ in range(_MAX_REDIRECCIONES + 1):
        validar_url_descarga(actual, hosts_permitidos)
        with httpx.stream(
            "GET",
            actual,
            timeout=timeout,
            follow_redirects=False,
            headers=_HEADERS_DESCARGA,
        ) as respuesta:
            if respuesta.is_redirect:
                destino = respuesta.headers.get("location")
                if not destino:
                    raise ReglaNegocio("Redirección de descarga sin destino")
                actual = str(httpx.URL(actual).join(destino))
                continue

            respuesta.raise_for_status()
            declarado = respuesta.headers.get("content-length")
            if max_bytes and declarado and int(declarado) > max_bytes:
                raise ReglaNegocio(_mensaje_limite(max_bytes))

            trozos: list[bytes] = []
            total = 0
            for trozo in respuesta.iter_bytes():
                total += len(trozo)
                if max_bytes and total > max_bytes:
                    raise ReglaNegocio(_mensaje_limite(max_bytes))
                trozos.append(trozo)
            return b"".join(trozos)

    raise ReglaNegocio("La descarga superó el máximo de redirecciones")


def _mensaje_limite(max_bytes: int) -> str:
    if max_bytes >= 1024 * 1024:
        return f"Archivo mayor a {max_bytes // (1024 * 1024)} MB"
    return f"Archivo mayor a {max(1, max_bytes // 1024)} KB"


class DocumentosService:
    def __init__(
        self,
        fuente: FuenteDocumentos,
        repository: DocumentosRepository,
        almacenamiento: Almacenamiento,
        max_mb: int = 50,
        max_descarga: int = 40,
        hosts_permitidos: tuple[str, ...] | None = None,
    ) -> None:
        self._fuente = fuente
        self._repo = repository
        self._almacenamiento = almacenamiento
        self._max_bytes = max_mb * 1024 * 1024 if max_mb > 0 else 0
        self._max_descarga = max_descarga
        self._hosts_permitidos = hosts_permitidos or HOSTS_DESCARGA_POR_DEFECTO

    def listar(self, codigo: str) -> tuple[ContextoLicitacion, list[Documento]]:
        contexto = self._contexto(codigo)
        return contexto, self._repo.listar(contexto.licitacion_id)

    def sincronizar(
        self, codigo: str, traza: TrazaRecopilacion | None = None
    ) -> int:
        contexto = self._contexto(codigo)
        portafolio = contexto.id_portafolio
        if portafolio:
            if traza is not None:
                traza.registrar(
                    ConsultaFuente(
                        fuente=FUENTE_PROCESOS,
                        dataset="p6dx-8zbt",
                        consulta=f"id_del_proceso='{codigo}'",
                        filas=1,
                        detalle="Portafolio resuelto desde la base local",
                        actualizado_en=self._fuente.actualizado_en("p6dx-8zbt"),
                    )
                )
        else:
            consulta = f"id_del_proceso='{codigo}'"
            try:
                portafolio = self._fuente.portafolio_de(codigo)
            except Exception as exc:
                if traza is not None:
                    traza.error(FUENTE_PROCESOS, "p6dx-8zbt", consulta, str(exc))
                raise
            if traza is not None:
                traza.registrar(
                    ConsultaFuente(
                        fuente=FUENTE_PROCESOS,
                        dataset="p6dx-8zbt",
                        consulta=consulta,
                        filas=1 if portafolio else 0,
                        detalle=(
                            None
                            if portafolio
                            else "El proceso no reporta portafolio asociado"
                        ),
                        actualizado_en=self._fuente.actualizado_en("p6dx-8zbt"),
                    )
                )
            if not portafolio:
                raise ReglaNegocio(
                    "El proceso no tiene portafolio asociado para consultar documentos"
                )
            self._repo.actualizar_portafolio(contexto.licitacion_id, portafolio)
            contexto = replace(contexto, id_portafolio=portafolio)

        documentos, evidencia = self._fuente.listar_con_evidencia(
            portafolio, contexto.anio
        )
        if traza is not None:
            for registro in evidencia:
                traza.registrar(registro)
        return self._repo.upsert(contexto.licitacion_id, documentos)

    def sincronizar_abiertas(
        self, limite: int | None = None, traza: TrazaRecopilacion | None = None
    ) -> dict:
        """Indexa metadatos de documentos de todos los procesos abiertos.

        Consulta el volcado oficial por lotes de portafolios: no descarga
        archivos. Sirve para la carga inicial y para la vigilancia diaria.
        """
        abiertas = self._resolver_portafolios(self._repo.abiertas_para_indexar(limite))

        por_anio: dict[int | None, list[ContextoLicitacion]] = {}
        for contexto in abiertas:
            if not contexto.id_portafolio:
                continue
            por_anio.setdefault(contexto.anio, []).append(contexto)

        procesos = 0
        archivos = 0
        errores = 0
        # Todo el ciclo se indexa en trozos: una sentencia de inserción y un
        # conteo por trozo, en lugar de una llamada al repositorio por
        # proceso. El troceo no es decorativo: si un trozo falla, el error
        # queda registrado y el ciclo sigue con los demás.
        lote: list[tuple[int, list[DocumentoFuente]]] = []
        for anio, grupo in por_anio.items():
            documentos, evidencia, error = self._documentos_del_ano(grupo, anio)
            if error:
                errores += 1
                continue

            if traza is not None:
                for consulta in evidencia:
                    traza.registrar(consulta)

            for contexto in grupo:
                encontrados = documentos.get(contexto.id_portafolio or "", [])
                if not encontrados:
                    continue
                lote.append((contexto.licitacion_id, encontrados))

        for trozo in self._trozos_indexacion(lote):
            try:
                self._repo.upsert_lote(trozo)
            except Exception:  # noqa: BLE001 - un trozo no frena el ciclo
                logger.exception(
                    "No se pudo indexar un trozo del lote de documentos "
                    "(%s procesos)",
                    len(trozo),
                )
                errores += 1
                continue
            procesos += len(trozo)
            archivos += sum(len(documentos) for _, documentos in trozo)

        logger.info(
            "Indexación de documentos: procesos=%s archivos=%s errores=%s",
            procesos,
            archivos,
            errores,
        )
        return {
            "procesos": procesos,
            "archivos": archivos,
            "errores": errores,
            "revisados": len(abiertas),
            "sinPortafolio": sum(1 for c in abiertas if not c.id_portafolio),
        }

    def subir(
        self,
        codigo: str,
        *,
        nombre: str,
        contenido: bytes,
        subido_por=None,
    ) -> Documento:
        """Registra un archivo subido por un analista como documento manual."""
        contexto = self._contexto(codigo)
        nombre_limpio = (nombre or "").replace("\\", "/").split("/")[-1].strip()[:500]
        if not nombre_limpio:
            raise ReglaNegocio("El archivo no tiene nombre")
        if not contenido:
            raise ReglaNegocio("El archivo está vacío")

        extension = nombre_limpio.rsplit(".", 1)[-1].lower() if "." in nombre_limpio else ""
        if extension not in _CONTENT_TYPES:
            permitidas = ", ".join(sorted(_CONTENT_TYPES))
            raise ReglaNegocio(
                f"Extensión no soportada: {extension or 'sin extensión'}. "
                f"Permitidas: {permitidas}"
            )
        if self._max_bytes and len(contenido) > self._max_bytes:
            raise ReglaNegocio(
                f"El archivo supera el límite de {self._max_bytes // (1024 * 1024)} MB"
            )

        digest = hashlib.sha256(contenido).hexdigest()
        id_documento = f"manual-{digest[:20]}"
        key = f"documentos/{contexto.codigo}/{id_documento}.{extension}"
        self._almacenamiento.subir(key, contenido, tipos_para(extension))
        documento = self._repo.crear_manual(
            contexto.licitacion_id,
            id_documento=id_documento,
            nombre=nombre_limpio,
            extension=extension,
            url=key,
            tamano=len(contenido),
            hash=digest,
            storage_key=key,
            subido_por=subido_por,
        )
        logger.info(
            "Documento manual cargado en %s: %s (%s bytes)",
            codigo,
            nombre_limpio,
            len(contenido),
        )
        return documento

    def descargar_pendientes(self, codigo: str) -> int:
        contexto = self._contexto(codigo)
        descargados = 0
        for documento in self._repo.pendientes(
            contexto.licitacion_id, self._max_descarga
        ):
            if self._descargar(contexto, documento):
                descargados += 1
        return descargados

    def abrir(self, codigo: str, documento_id: int) -> tuple[Documento, Iterator[bytes]]:
        contexto = self._contexto(codigo)
        documento = self._repo.obtener(documento_id)
        if documento is None or documento.licitacion_id != contexto.licitacion_id:
            raise NotFoundError("Documento no encontrado")
        if not documento.storage_key:
            raise ReglaNegocio("El documento todavía no está descargado")
        return documento, self._almacenamiento.abrir(documento.storage_key)

    def cerrar(self) -> None:
        cerrar = getattr(self._fuente, "close", None)
        if callable(cerrar):
            cerrar()

    # ── Internos ─────────────────────────────────────────────────────────────

    @staticmethod
    def _trozos_indexacion(
        lote: list[tuple[int, list[DocumentoFuente]]]
    ) -> Iterator[list[tuple[int, list[DocumentoFuente]]]]:
        """Trocea el lote en trozos de tamaño acotado, sin partir un proceso.

        Cada trozo se persiste con su propia llamada al repositorio (y su
        propia transacción): un trozo roto no puede tirar lo que ya se
        indexó en los trozos anteriores.
        """
        trozo: list[tuple[int, list[DocumentoFuente]]] = []
        documentos = 0
        for licitacion_id, encontrados in lote:
            if trozo and documentos + len(encontrados) > _LOTE_INDEXACION:
                yield trozo
                trozo = []
                documentos = 0
            trozo.append((licitacion_id, encontrados))
            documentos += len(encontrados)
        if trozo:
            yield trozo

    def _resolver_portafolios(
        self, abiertas: list[ContextoLicitacion]
    ) -> list[ContextoLicitacion]:
        """Completa el portafolio de los procesos que aún no lo tienen."""
        sin_portafolio = [c.codigo for c in abiertas if not c.id_portafolio]
        if not sin_portafolio:
            return abiertas
        try:
            resueltos = self._fuente.portafolios_de(sin_portafolio)
        except Exception:  # noqa: BLE001 - se reintenta en el próximo ciclo
            logger.exception("No se pudieron resolver portafolios faltantes")
            resueltos = {}
        actualizadas: list[ContextoLicitacion] = []
        for contexto in abiertas:
            if contexto.id_portafolio:
                actualizadas.append(contexto)
                continue
            portafolio = resueltos.get(contexto.codigo)
            if not portafolio:
                actualizadas.append(contexto)
                continue
            self._repo.actualizar_portafolio(contexto.licitacion_id, portafolio)
            actualizadas.append(replace(contexto, id_portafolio=portafolio))
        return actualizadas

    def _documentos_del_ano(
        self, grupo: list[ContextoLicitacion], anio: int | None
    ) -> tuple[dict, list, bool]:
        """Documentos de un año; el tercer valor indica si el año falló."""
        portafolios = [c.id_portafolio for c in grupo if c.id_portafolio]
        if not portafolios:
            return {}, [], False
        try:
            documentos, evidencia = self._fuente.listar_varios(portafolios, anio)
        except Exception:  # noqa: BLE001 - un año no debe frenar el resto
            logger.exception("No se pudo indexar el año %s", anio)
            return {}, [], True
        return documentos, evidencia, False

    def _contexto(self, codigo: str) -> ContextoLicitacion:
        contexto = self._repo.licitacion(codigo)
        if contexto is None:
            raise NotFoundError("Licitación no encontrada")
        return contexto

    def _descargar(self, contexto: ContextoLicitacion, documento: Documento) -> bool:
        try:
            data = leer_documento(
                documento.url,
                max_bytes=self._max_bytes,
                hosts_permitidos=self._hosts_permitidos,
            )
            DOCUMENTOS_DESCARGAS.labels("ok").inc()
            digest = hashlib.sha256(data).hexdigest()
            extension = documento.extension or "bin"
            key = (
                f"documentos/{contexto.codigo}/"
                f"{documento.id_documento}-{digest[:12]}.{extension}"
            )
            content_type = _CONTENT_TYPES.get(extension, "application/octet-stream")
            self._almacenamiento.subir(key, data, content_type)
            self._repo.marcar(
                documento.id,
                estado="listo",
                hash=digest,
                storage_key=key,
                tamano=len(data),
            )
            return True
        except Exception as exc:
            logger.exception("No se pudo descargar el documento %s", documento.id)
            self._repo.marcar(documento.id, estado="error", error=str(exc)[:500])
            return False


def tipos_para(extension: str | None) -> str:
    return _CONTENT_TYPES.get((extension or "").lower(), "application/octet-stream")


def documento_desde_fila(
    id_documento: str,
    nombre: str,
    descripcion: str | None,
    extension: str | None,
    url: str,
    tamano: int | None,
    fecha_carga,
) -> DocumentoFuente:
    return DocumentoFuente(
        id_documento=id_documento,
        nombre=nombre,
        descripcion=descripcion,
        extension=extension,
        url=url,
        tamano=tamano,
        fecha_carga=fecha_carga,
    )
