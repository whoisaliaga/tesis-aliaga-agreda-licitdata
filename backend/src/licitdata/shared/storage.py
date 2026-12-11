"""Almacenamiento de objetos compartido (MinIO/S3)."""
import logging
from collections.abc import Iterator
from functools import lru_cache
from io import BytesIO
from typing import Protocol

from minio import Minio
from minio.error import S3Error

from .config import Settings, get_settings

logger = logging.getLogger("licitdata.storage")


class Almacenamiento(Protocol):
    def subir(self, key: str, data: bytes, content_type: str) -> None: ...

    def abrir(self, key: str) -> Iterator[bytes]: ...

    def eliminar(self, key: str) -> None: ...


class MinioStorage:
    def __init__(self, settings: Settings) -> None:
        endpoint = settings.s3_endpoint_url.replace("https://", "").replace("http://", "")
        self._client = Minio(
            endpoint,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            secure=settings.s3_endpoint_url.startswith("https://"),
        )
        self._bucket = settings.storage_bucket
        self._asegurar_bucket()

    def _asegurar_bucket(self) -> None:
        try:
            if not self._client.bucket_exists(self._bucket):
                self._client.make_bucket(self._bucket)
        except Exception:
            # El servicio puede tardar en arrancar; se reintenta al usar.
            logger.warning(
                "No se pudo verificar el bucket %s; se reintentará al usarlo",
                self._bucket,
                exc_info=True,
            )

    def subir(self, key: str, data: bytes, content_type: str) -> None:
        self._client.put_object(
            self._bucket,
            key,
            BytesIO(data),
            length=len(data),
            content_type=content_type,
        )

    def abrir(self, key: str) -> Iterator[bytes]:
        respuesta = self._client.get_object(self._bucket, key)
        try:
            while True:
                bloque = respuesta.read(64 * 1024)
                if not bloque:
                    break
                yield bloque
        finally:
            respuesta.close()
            respuesta.release_conn()

    def eliminar(self, key: str) -> None:
        try:
            self._client.remove_object(self._bucket, key)
        except S3Error:
            pass


@lru_cache(maxsize=1)
def get_almacenamiento() -> MinioStorage:
    """Almacenamiento único del proceso.

    Construirlo cuesta 2.7 ms y una ida y vuelta a `bucket_exists`; hacerlo
    por petición gastaba esa llamada en cada request de documentos o análisis.
    """
    return MinioStorage(get_settings())
