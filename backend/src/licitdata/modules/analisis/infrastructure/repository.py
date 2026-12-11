"""Repositorio PostgreSQL de análisis Presente."""
import hashlib
from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from licitdata.shared.db import requerida

from ..domain.models import Analisis, ContextoLicitacion, TextoDocumento

# Ventana de estancamiento, en minutos. Debe coincidir con
# `AnalisisService.PLAZO_ESTANCADO` y ser mayor que el timeout de la IA.
_PLAZO_ESTANCADO_MINUTOS = 5

_SELECT = """
    SELECT a.id, a.licitacion_id, l.codigo_externo, l.nombre, a.perfil, a.estado,
           a.input_hash, a.contexto, a.resultado, a.resumen, a.recomendacion,
           a.confianza, a.error, a.modelo, a.advertencias,
           u.nombre AS solicitado_por, a.created_at,
           a.updated_at, a.completed_at, r.nombre AS revisado_por,
           a.revisado_en, a.notas_revision
    FROM analisis_presente a
    JOIN licitaciones l ON l.id = a.licitacion_id
    LEFT JOIN usuarios u ON u.id = a.solicitado_por
    LEFT JOIN usuarios r ON r.id = a.revisado_por
"""


def _analisis(fila: dict) -> Analisis:
    return Analisis(
        id=fila["id"],
        licitacion_id=fila["licitacion_id"],
        codigo=fila["codigo_externo"],
        nombre=fila["nombre"],
        perfil=fila["perfil"],
        estado=fila["estado"],
        input_hash=fila["input_hash"],
        contexto=fila["contexto"],
        resultado=fila["resultado"],
        resumen=fila["resumen"],
        recomendacion=fila["recomendacion"],
        confianza=fila["confianza"],
        error=fila["error"],
        modelo=fila["modelo"],
        advertencias=fila["advertencias"],
        solicitado_por=fila["solicitado_por"],
        created_at=fila["created_at"],
        updated_at=fila["updated_at"],
        completed_at=fila["completed_at"],
        revisado_por=fila["revisado_por"],
        revisado_en=fila["revisado_en"],
        notas_revision=fila["notas_revision"],
    )


class PostgresAnalisisRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def licitacion(self, codigo: str) -> ContextoLicitacion | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                SELECT id, codigo_externo, nombre, descripcion, organismo,
                       estado_codigo, tipo_codigo, fecha_cierre, fecha_publicacion,
                       monto_estimado, moneda_iso, url_proceso, id_portafolio,
                       updated_at
                FROM licitaciones
                WHERE codigo_externo = %s AND deleted_at IS NULL
                """,
                (codigo,),
            ).fetchone()
            if fila is None:
                return None
            return ContextoLicitacion(*fila)

    def obtener(self, licitacion_id: int) -> Analisis | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    _SELECT + " WHERE a.licitacion_id = %s AND a.perfil = 'presente'",
                    (licitacion_id,),
                )
                fila = cur.fetchone()
                return _analisis(fila) if fila else None

    def preparar(
        self, licitacion_id: int, usuario_id: UUID
    ) -> tuple[Analisis, bool]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    """
                    INSERT INTO analisis_presente
                        (licitacion_id, perfil, estado, solicitado_por)
                    VALUES (%s, 'presente', 'pendiente', %s)
                    ON CONFLICT (licitacion_id, perfil) DO UPDATE SET
                        estado = 'pendiente',
                        solicitado_por = EXCLUDED.solicitado_por,
                        contexto = NULL,
                        resultado = NULL,
                        resumen = NULL,
                        recomendacion = NULL,
                        confianza = NULL,
                        error = NULL,
                        input_hash = NULL,
                        completed_at = NULL,
                        updated_at = now()
                    WHERE analisis_presente.estado IN ('listo', 'sin_ia', 'error')
                       OR (analisis_presente.estado IN
                               ('pendiente', 'recopilando', 'analizando')
                           AND analisis_presente.updated_at
                               < now() - make_interval(mins => %s))
                    RETURNING id
                    """,
                    (licitacion_id, usuario_id, _PLAZO_ESTANCADO_MINUTOS),
                )
                reclamado = cur.fetchone() is not None
                cur.execute(
                    _SELECT + " WHERE a.licitacion_id = %s AND a.perfil = 'presente'",
                    (licitacion_id,),
                )
                return _analisis(requerida(cur.fetchone())), reclamado

    def reclamar_siguiente(self) -> tuple[int, str, UUID | None] | None:
        """Toma el siguiente análisis en cola (o abandonado) sin pisar a otro worker."""
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                UPDATE analisis_presente a
                SET estado = 'recopilando', error = NULL, updated_at = now()
                FROM (
                    SELECT id FROM analisis_presente
                    WHERE estado = 'pendiente'
                       OR (estado IN ('recopilando', 'analizando')
                           AND updated_at < now() - make_interval(mins => %s))
                    ORDER BY updated_at
                    LIMIT 1
                    FOR UPDATE SKIP LOCKED
                ) siguiente
                WHERE a.id = siguiente.id
                RETURNING a.id,
                          (SELECT codigo_externo FROM licitaciones
                           WHERE id = a.licitacion_id),
                          a.solicitado_por
                """,
                (_PLAZO_ESTANCADO_MINUTOS,),
            ).fetchone()
        return (fila[0], fila[1], fila[2]) if fila else None

    def reanudar_interrumpidos(self) -> int:
        """Devuelve a la cola lo que quedó en curso al caer el worker anterior."""
        with self._pool.connection() as conn:
            filas = conn.execute(
                "UPDATE analisis_presente SET estado = 'pendiente', updated_at = now() "
                "WHERE estado IN ('recopilando', 'analizando') RETURNING id"
            ).fetchall()
        return len(filas)

    def actualizar_estado(
        self, analisis_id: int, estado: str, error: str | None = None
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE analisis_presente SET estado = %s, error = %s, "
                "updated_at = now() WHERE id = %s",
                (estado, error, analisis_id),
            )

    def refrescar_latido(self, analisis_id: int) -> None:
        """Refresca `updated_at` solo si el análisis sigue en curso.

        Un latido que llega tarde (el hilo se quedó esperando a la base) no
        puede devolver el análisis a 'analizando' ni pisar el estado final.
        """
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE analisis_presente SET updated_at = now() "
                "WHERE id = %s AND estado = 'analizando'",
                (analisis_id,),
            )

    def guardar_contexto(
        self, analisis_id: int, contexto: dict, input_hash: str
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE analisis_presente SET contexto = %s, input_hash = %s, "
                "updated_at = now() WHERE id = %s",
                (Jsonb(contexto), input_hash, analisis_id),
            )

    def guardar_resultado(
        self,
        analisis_id: int,
        resultado: dict,
        resumen: str | None,
        recomendacion: str | None,
        confianza: int | None,
        uso: dict | None = None,
        advertencias: list | None = None,
    ) -> None:
        uso = uso or {}
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE analisis_presente SET estado = 'listo', resultado = %s, "
                "resumen = %s, recomendacion = %s, confianza = %s, error = NULL, "
                "modelo = %s, prompt_version = %s, tokens_entrada = %s, "
                "tokens_salida = %s, latencia_ms = %s, advertencias = %s, "
                "completed_at = now(), updated_at = now() WHERE id = %s",
                (
                    Jsonb(resultado),
                    resumen,
                    recomendacion,
                    confianza,
                    uso.get("modelo"),
                    uso.get("prompt_version"),
                    uso.get("tokens_entrada"),
                    uso.get("tokens_salida"),
                    uso.get("latencia_ms"),
                    Jsonb(advertencias) if advertencias else None,
                    analisis_id,
                ),
            )

    def marcar_revisado(
        self, analisis_id: int, usuario_id: UUID, notas: str | None
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE analisis_presente SET revisado_por = %s, revisado_en = now(), "
                "notas_revision = %s, updated_at = now() WHERE id = %s",
                (usuario_id, notas, analisis_id),
            )

    def listar(self, limite: int) -> list[Analisis]:
        # Cota defensiva: el endpoint la valida, pero el repositorio no confía.
        limite = max(1, min(limite, 100))
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    _SELECT + " ORDER BY a.updated_at DESC LIMIT %s", (limite,)
                )
                return [_analisis(fila) for fila in cur.fetchall()]

    def oferentes(self, licitacion_id: int) -> list[dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT nit_proveedor AS nit, nombre_proveedor AS nombre "
                    "FROM licitaciones_ofertas WHERE licitacion_id = %s "
                    "ORDER BY nombre_proveedor NULLS LAST, nit_proveedor",
                    (licitacion_id,),
                )
                return list(cur.fetchall())

    def servicios_catalogo(self) -> list[dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT id, linea, nombre, descripcion, palabras_clave "
                    "FROM catalogo_servicios "
                    "ORDER BY linea, nombre"
                )
                return list(cur.fetchall())

    def documentos_contexto(self, licitacion_id: int) -> list[dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT id, nombre, estado, texto_metodo, texto_paginas, "
                    "length(texto) AS caracteres, texto_error "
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

    def textos(self, licitacion_id: int) -> list[TextoDocumento]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT nombre, texto, texto_paginas, texto_metodo, texto_error "
                    "FROM licitaciones_documentos WHERE licitacion_id = %s "
                    "AND texto IS NOT NULL AND texto <> '' ORDER BY nombre",
                    (licitacion_id,),
                )
                return [
                    TextoDocumento(
                        nombre=fila["nombre"],
                        texto=fila["texto"],
                        paginas=fila["texto_paginas"],
                        metodo=fila["texto_metodo"],
                        error=fila["texto_error"],
                    )
                    for fila in cur.fetchall()
                ]

    def hash_insumos(self, licitacion_id: int) -> str:
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                SELECT l.updated_at::text,
                       (SELECT count(*) FROM licitaciones_documentos d
                        WHERE d.licitacion_id = l.id),
                       COALESCE((SELECT max(d.updated_at)::text
                                 FROM licitaciones_documentos d
                                 WHERE d.licitacion_id = l.id), ''),
                       (SELECT count(*) FROM licitaciones_ofertas o
                        WHERE o.licitacion_id = l.id),
                       COALESCE((SELECT max(o.created_at)::text
                                 FROM licitaciones_ofertas o
                                 WHERE o.licitacion_id = l.id), ''),
                       (SELECT count(*) FROM catalogo_servicios)
                FROM licitaciones l WHERE l.id = %s
                """,
                (licitacion_id,),
            ).fetchone()
        base = "|".join(str(valor) for valor in requerida(fila))
        return hashlib.sha256(base.encode("utf-8")).hexdigest()
