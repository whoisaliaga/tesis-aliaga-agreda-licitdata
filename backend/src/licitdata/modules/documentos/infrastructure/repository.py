"""Repositorio PostgreSQL de documentos."""
import logging
from collections.abc import Iterator

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from licitdata.shared.db import requerida

from ..domain.models import ContextoLicitacion, Documento, DocumentoFuente

logger = logging.getLogger("licitdata.documentos")

_COLUMNAS = (
    "id, licitacion_id, id_documento, nombre, descripcion, extension, url, "
    "tamano, hash, storage_key, estado, error, fecha_carga, origen"
)

# Documentos por sentencia: acota el tamaño del `unnest` y la memoria del
# lote sin partir el ciclo de ingesta en trozos que se pisan entre sí.
_LOTE_DOCUMENTOS = 2000


class LoteDocumentosError(RuntimeError):
    """Algún trozo del lote no se pudo indexar (el resto quedó guardado)."""


def _documento(fila: dict) -> Documento:
    return Documento(
        id=fila["id"],
        licitacion_id=fila["licitacion_id"],
        id_documento=fila["id_documento"],
        nombre=fila["nombre"],
        descripcion=fila["descripcion"],
        extension=fila["extension"],
        url=fila["url"],
        tamano=fila["tamano"],
        hash=fila["hash"],
        storage_key=fila["storage_key"],
        estado=fila["estado"],
        error=fila["error"],
        fecha_carga=fila["fecha_carga"],
        origen=fila.get("origen") or "oficial",
    )


class PostgresDocumentosRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def licitacion(self, codigo: str) -> ContextoLicitacion | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT id, codigo_externo, id_portafolio, "
                "extract(year from fecha_publicacion)::int "
                "FROM licitaciones WHERE codigo_externo = %s AND deleted_at IS NULL",
                (codigo,),
            ).fetchone()
            if fila is None:
                return None
            return ContextoLicitacion(
                licitacion_id=fila[0],
                codigo=fila[1],
                id_portafolio=fila[2],
                anio=fila[3],
            )

    def abiertas_para_indexar(
        self, limite: int | None = None
    ) -> list[ContextoLicitacion]:
        sql = (
            "SELECT l.id, l.codigo_externo, l.id_portafolio, "
            "extract(year from l.fecha_publicacion)::int "
            "FROM licitaciones l "
            "WHERE l.deleted_at IS NULL AND ("
            "l.fecha_cierre > now() "
            "OR (l.fecha_cierre IS NULL "
            "AND l.fecha_publicacion > now() - interval '30 days' "
            "AND NOT EXISTS (SELECT 1 FROM licitaciones_documentos d "
            "WHERE d.licitacion_id = l.id))"
            ") ORDER BY l.fecha_cierre NULLS LAST, l.id"
        )
        parametros: tuple = ()
        if limite:
            sql += " LIMIT %s"
            parametros = (limite,)

        with self._pool.connection() as conn:
            filas = conn.execute(sql, parametros).fetchall()
        return [
            ContextoLicitacion(
                licitacion_id=fila[0],
                codigo=fila[1],
                id_portafolio=fila[2],
                anio=fila[3],
            )
            for fila in filas
        ]

    def actualizar_portafolio(self, licitacion_id: int, portafolio: str) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE licitaciones SET id_portafolio = %s, updated_at = now() "
                "WHERE id = %s",
                (portafolio, licitacion_id),
            )

    def upsert(self, licitacion_id: int, documentos: list[DocumentoFuente]) -> int:
        """Indexa los documentos de una licitación y devuelve su total."""
        return self.upsert_lote([(licitacion_id, documentos)]).get(licitacion_id, 0)

    def upsert_lote(
        self, elementos: list[tuple[int, list[DocumentoFuente]]]
    ) -> dict[int, int]:
        """Indexa los documentos de varias licitaciones en una sola sentencia.

        Un `INSERT ... SELECT unnest(...)` para todo el lote y un único
        conteo agrupado: antes eran un `INSERT` por proceso y un `count(*)`
        por llamada (116.516 inserciones y 71.158 sondeos de llave foránea
        en un ciclo).

        El lote se trocea: un `INSERT ... ON CONFLICT` no admite dos filas con
        la misma clave en la misma sentencia ("cannot affect row a second
        time"), así que los duplicados se resuelven dentro de cada trozo
        (gana la última, como en el `executemany` anterior) y los trozos van
        en sentencias separadas, que sí se pisan entre sí con `DO UPDATE`.

        Cada trozo se confirma por separado: una fila que la base rechaza
        (clave duplicada, tipo inválido, restricción) descarta solo ese
        trozo, no lo ya insertado. Si algún trozo falla, se avisa al final
        con una excepción y el ciclo puede seguir con el resto del lote.
        """
        if not elementos:
            return {}

        licitaciones = sorted(
            {licitacion_id for licitacion_id, documentos in elementos for _ in documentos}
        )

        fallos: list[Exception] = []
        for trozo in self._trozos_documentos(elementos):
            try:
                # Cada trozo va en su propia conexión (y su propia
                # transacción): una fila que la base rechaza descarta solo ese
                # trozo, no lo ya insertado.
                with self._pool.connection() as conn:
                    conn.execute(
                        """
                        INSERT INTO licitaciones_documentos (
                            licitacion_id, id_documento, nombre, descripcion, extension,
                            url, tamano, fecha_carga
                        )
                        SELECT t.licitacion_id, t.id_documento, t.nombre, t.descripcion,
                               t.extension, t.url, t.tamano, t.fecha_carga
                        FROM unnest(
                            %s::bigint[], %s::text[], %s::text[], %s::text[],
                            %s::text[], %s::text[], %s::bigint[], %s::timestamptz[]
                        ) AS t(licitacion_id, id_documento, nombre, descripcion,
                               extension, url, tamano, fecha_carga)
                        ON CONFLICT (licitacion_id, id_documento) DO UPDATE SET
                            nombre = EXCLUDED.nombre,
                            descripcion = EXCLUDED.descripcion,
                            extension = EXCLUDED.extension,
                            url = EXCLUDED.url,
                            tamano = EXCLUDED.tamano,
                            fecha_carga = EXCLUDED.fecha_carga,
                            updated_at = now()
                        """,
                        (
                            [fila[0] for fila in trozo],
                            [fila[1] for fila in trozo],
                            [fila[2] for fila in trozo],
                            [fila[3] for fila in trozo],
                            [fila[4] for fila in trozo],
                            [fila[5] for fila in trozo],
                            [fila[6] for fila in trozo],
                            [fila[7] for fila in trozo],
                        ),
                    )
            except Exception as exc:  # noqa: BLE001 - se reporta al final
                fallos.append(exc)
                logger.exception("No se pudo indexar un trozo del lote de documentos")

        with self._pool.connection() as conn:
            conteo = conn.execute(
                "SELECT licitacion_id, count(*) FROM licitaciones_documentos "
                "WHERE licitacion_id = ANY(%s) GROUP BY licitacion_id",
                (licitaciones,),
            ).fetchall()

        if fallos:
            raise LoteDocumentosError(
                f"No se pudieron indexar {len(fallos)} trozos del lote de documentos"
            ) from fallos[0]

        return {int(licitacion_id): int(total) for licitacion_id, total in conteo}

    @staticmethod
    def _trozos_documentos(
        elementos: list[tuple[int, list[DocumentoFuente]]]
    ) -> Iterator[list[tuple]]:
        """Trocea el lote y quita los duplicados dentro de cada trozo.

        Gana la última fila de cada clave, como en el `executemany` anterior:
        un proceso repetido no puede abortar el ciclo completo. Un duplicado
        que cae en dos trozos distintos no es problema: son sentencias
        separadas y la segunda pisa a la primera con `DO UPDATE`, así que
        también gana la última fila del origen. El generador mantiene la
        memoria acotada al tamaño del trozo.
        """
        trozo: dict[tuple[int, str], tuple] = {}
        for licitacion_id, documentos in elementos:
            for documento in documentos:
                clave = (licitacion_id, documento.id_documento)
                fila = (
                    licitacion_id,
                    documento.id_documento,
                    documento.nombre,
                    documento.descripcion,
                    documento.extension,
                    documento.url,
                    documento.tamano,
                    documento.fecha_carga,
                )
                if clave not in trozo and len(trozo) >= _LOTE_DOCUMENTOS:
                    yield list(trozo.values())
                    trozo = {}
                # La última fila del origen gana; la posición en el trozo no
                # importa porque cada clave aparece una sola vez.
                trozo[clave] = fila
        if trozo:
            yield list(trozo.values())

    def crear_manual(
        self,
        licitacion_id: int,
        *,
        id_documento: str,
        nombre: str,
        extension: str | None,
        url: str,
        tamano: int,
        hash: str,
        storage_key: str,
        subido_por,
    ) -> Documento:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"""
                    INSERT INTO licitaciones_documentos (
                        licitacion_id, id_documento, nombre, descripcion, extension,
                        url, tamano, hash, storage_key, estado, origen, subido_por,
                        subido_en, fecha_carga
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'listo', 'manual',
                              %s, now(), now())
                    ON CONFLICT (licitacion_id, id_documento) DO UPDATE SET
                        nombre = EXCLUDED.nombre,
                        extension = EXCLUDED.extension,
                        url = EXCLUDED.url,
                        tamano = EXCLUDED.tamano,
                        hash = EXCLUDED.hash,
                        storage_key = EXCLUDED.storage_key,
                        estado = 'listo',
                        error = NULL,
                        origen = 'manual',
                        subido_por = EXCLUDED.subido_por,
                        subido_en = now(),
                        updated_at = now()
                    RETURNING {_COLUMNAS}
                    """,
                    (
                        licitacion_id,
                        id_documento,
                        nombre,
                        nombre,
                        extension,
                        url,
                        tamano,
                        hash,
                        storage_key,
                        subido_por,
                    ),
                )
                return _documento(requerida(cur.fetchone()))

    def listar(self, licitacion_id: int) -> list[Documento]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT {_COLUMNAS} FROM licitaciones_documentos "
                    "WHERE licitacion_id = %s "
                    "ORDER BY fecha_carga DESC NULLS LAST, nombre",
                    (licitacion_id,),
                )
                return [_documento(fila) for fila in cur.fetchall()]

    def pendientes(
        self, licitacion_id: int, limite: int | None = None
    ) -> list[Documento]:
        sql = (
            f"SELECT {_COLUMNAS} FROM licitaciones_documentos "
            "WHERE licitacion_id = %s AND estado IN ('pendiente', 'error') "
            "ORDER BY fecha_carga DESC NULLS LAST, id"
        )
        parametros: tuple = (licitacion_id,)
        if limite:
            sql += " LIMIT %s"
            parametros = (licitacion_id, limite)

        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(sql, parametros)
                return [_documento(fila) for fila in cur.fetchall()]

    def obtener(self, documento_id: int) -> Documento | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT {_COLUMNAS} FROM licitaciones_documentos WHERE id = %s",
                    (documento_id,),
                )
                fila = cur.fetchone()
                return _documento(fila) if fila else None

    def pendientes_texto(self, licitacion_id: int) -> list[Documento]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT {_COLUMNAS} FROM licitaciones_documentos "
                    "WHERE licitacion_id = %s AND estado = 'listo' "
                    "AND storage_key IS NOT NULL AND texto_extraido_en IS NULL "
                    "ORDER BY id",
                    (licitacion_id,),
                )
                return [_documento(fila) for fila in cur.fetchall()]

    def guardar_texto(
        self,
        documento_id: int,
        *,
        texto: str,
        metodo: str,
        paginas: int,
        texto_hash: str | None,
        error: str | None = None,
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE licitaciones_documentos SET texto = %s, texto_metodo = %s, "
                "texto_paginas = %s, texto_hash = %s, texto_extraido_en = now(), "
                "texto_error = %s, updated_at = now() WHERE id = %s",
                (texto, metodo, paginas, texto_hash, error, documento_id),
            )

    def textos(self, licitacion_id: int) -> list[dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT id, nombre, texto, texto_paginas, texto_metodo, texto_error "
                    "FROM licitaciones_documentos WHERE licitacion_id = %s "
                    "ORDER BY nombre",
                    (licitacion_id,),
                )
                return list(cur.fetchall())

    def faltantes(self, licitacion_id: int) -> list[dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT nombre, estado, texto_metodo, texto_error "
                    "FROM licitaciones_documentos WHERE licitacion_id = %s "
                    "AND (estado = 'error' OR texto_error IS NOT NULL "
                    "OR texto_metodo IN ('no_soportado', 'sin_texto')) "
                    "ORDER BY nombre",
                    (licitacion_id,),
                )
                return list(cur.fetchall())

    def marcar(
        self,
        documento_id: int,
        *,
        estado: str,
        hash: str | None = None,
        storage_key: str | None = None,
        error: str | None = None,
        tamano: int | None = None,
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE licitaciones_documentos SET estado = %s, hash = COALESCE(%s, hash), "
                "storage_key = COALESCE(%s, storage_key), error = %s, "
                "tamano = COALESCE(%s, tamano), updated_at = now() WHERE id = %s",
                (estado, hash, storage_key, error, tamano, documento_id),
            )
