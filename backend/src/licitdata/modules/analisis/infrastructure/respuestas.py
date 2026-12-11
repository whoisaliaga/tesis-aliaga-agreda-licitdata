"""Respuestas a las preguntas para la entidad (viven por licitación)."""
import hashlib
import unicodedata
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def hash_pregunta(texto: str) -> str:
    normal = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    compacto = " ".join(normal.lower().split())
    return hashlib.sha256(compacto.encode("utf-8")).hexdigest()[:32]


class RespuestasRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def licitacion_id(self, codigo: str) -> int | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT id FROM licitaciones WHERE codigo_externo = %s", (codigo,)
            ).fetchone()
        return fila[0] if fila else None

    def preguntas_actuales(self, licitacion_id: int) -> list[str]:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT resultado->'preguntasEntidad' FROM analisis_presente "
                "WHERE licitacion_id = %s AND perfil = 'presente'",
                (licitacion_id,),
            ).fetchone()
        return [p for p in (fila[0] or []) if isinstance(p, str)] if fila else []

    def listar(self, licitacion_id: int) -> dict[str, dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT r.pregunta_hash, r.pregunta, r.respuesta, r.respondido_en, "
                    "u.nombre AS respondido_por FROM analisis_respuestas r "
                    "LEFT JOIN usuarios u ON u.id = r.respondido_por "
                    "WHERE r.licitacion_id = %s",
                    (licitacion_id,),
                )
                return {fila["pregunta_hash"]: fila for fila in cur.fetchall()}

    def guardar(
        self, licitacion_id: int, pregunta: str, respuesta: str, usuario_id: UUID
    ) -> None:
        """Guarda la respuesta y conserva la versión anterior en el historial.

        La tabla de respuestas guarda una sola versión por pregunta: sin
        historial, la respuesta de un analista desaparece cuando otro la
        sobrescribe y se pierde quién la escribió.
        """
        hash_ = hash_pregunta(pregunta)
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                previa = self._version_actual(cur, licitacion_id, hash_)
                if previa is not None:
                    self._archivar(cur, licitacion_id, hash_, previa)
                cur.execute(
                    """
                    INSERT INTO analisis_respuestas
                        (licitacion_id, pregunta_hash, pregunta, respuesta, respondido_por)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (licitacion_id, pregunta_hash) DO UPDATE SET
                        respuesta = EXCLUDED.respuesta,
                        respondido_por = EXCLUDED.respondido_por,
                        respondido_en = now()
                    """,
                    (licitacion_id, hash_, pregunta, respuesta, usuario_id),
                )

    def borrar(self, licitacion_id: int, hash_: str) -> None:
        """Borra la respuesta vigente y la deja en el historial."""
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                previa = self._version_actual(cur, licitacion_id, hash_)
                if previa is not None:
                    self._archivar(cur, licitacion_id, hash_, previa)
                cur.execute(
                    "DELETE FROM analisis_respuestas "
                    "WHERE licitacion_id = %s AND pregunta_hash = %s",
                    (licitacion_id, hash_),
                )

    def listar_historial(self, licitacion_id: int) -> list[dict]:
        """Versiones anteriores de las respuestas de una licitación."""
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT h.id, h.pregunta_hash AS hash, h.pregunta, h.respuesta, "
                    "h.version, h.respondido_en, u.nombre AS respondido_por "
                    "FROM analisis_respuestas_historial h "
                    "LEFT JOIN usuarios u ON u.id = h.respondido_por "
                    "WHERE h.licitacion_id = %s "
                    "ORDER BY h.pregunta_hash, h.version",
                    (licitacion_id,),
                )
                return list(cur.fetchall())

    @staticmethod
    def _version_actual(cur, licitacion_id: int, hash_: str) -> dict | None:
        """Fila vigente de la respuesta, bloqueada para no perder versiones."""
        cur.execute(
            "SELECT pregunta, respuesta, respondido_por, respondido_en "
            "FROM analisis_respuestas "
            "WHERE licitacion_id = %s AND pregunta_hash = %s FOR UPDATE",
            (licitacion_id, hash_),
        )
        return cur.fetchone()

    @staticmethod
    def _archivar(cur, licitacion_id: int, hash_: str, previa: dict) -> None:
        """Guarda la versión que se va a reemplazar o borrar."""
        cur.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 AS version "
            "FROM analisis_respuestas_historial "
            "WHERE licitacion_id = %s AND pregunta_hash = %s",
            (licitacion_id, hash_),
        )
        version = int(cur.fetchone()["version"])
        cur.execute(
            """
            INSERT INTO analisis_respuestas_historial
                (licitacion_id, pregunta_hash, pregunta, respuesta, respondido_por,
                 respondido_en, version)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                licitacion_id,
                hash_,
                previa["pregunta"],
                previa["respuesta"],
                previa["respondido_por"],
                previa["respondido_en"],
                version,
            ),
        )
