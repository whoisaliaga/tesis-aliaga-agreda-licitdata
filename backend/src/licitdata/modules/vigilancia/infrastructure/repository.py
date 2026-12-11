"""Repositorio PostgreSQL de la vigilancia de oportunidades."""
from __future__ import annotations

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from licitdata.shared.db import requerida

from ..domain.models import Candidato, EnvioPendiente, ResultadoScreening

# Misma definición de "abierta" que usa la búsqueda de oportunidades: estado
# vigente, no cancelado y con cierre de hoy en adelante (hora de Bogotá).
_EXPR_ABIERTA = (
    "l.estado_codigo NOT IN (105, 106) "
    "AND COALESCE(l.estado_procedimiento, '') <> 'Cancelado' "
    "AND l.fecha_cierre IS NOT NULL "
    "AND (l.fecha_cierre AT TIME ZONE 'America/Bogota')::date "
    "    >= (now() AT TIME ZONE 'America/Bogota')::date"
)

_SELECT_CANDIDATO = f"""
    SELECT l.id, l.codigo_externo, l.nombre, l.descripcion, l.organismo,
           l.monto_estimado, l.moneda_iso, l.fecha_cierre, l.area_codigos,
           l.participamos, l.url_proceso, l.updated_at
    FROM licitaciones l
    WHERE l.deleted_at IS NULL
      AND {_EXPR_ABIERTA}
      AND NOT EXISTS (
          SELECT 1 FROM vigilancia_screenings s
          WHERE s.licitacion_id = l.id AND s.created_at >= l.updated_at
      )
"""

_SELECT_ENVIO = """
    SELECT e.id, e.licitacion_id, e.intentos, l.codigo_externo, l.nombre,
           l.organismo, l.monto_estimado, l.moneda_iso, l.fecha_cierre,
           l.url_proceso, s.interes, s.motivos
    FROM vigilancia_envios e
    JOIN licitaciones l ON l.id = e.licitacion_id
    LEFT JOIN LATERAL (
        SELECT interes, motivos, decision
        FROM vigilancia_screenings
        WHERE licitacion_id = e.licitacion_id
        ORDER BY created_at DESC, id DESC
        LIMIT 1
    ) s ON TRUE
    WHERE e.estado = 'pendiente'
    ORDER BY e.created_at
    LIMIT %s
"""


def _candidato(fila: dict) -> Candidato:
    return Candidato(
        licitacion_id=fila["id"],
        codigo=fila["codigo_externo"],
        nombre=fila["nombre"],
        descripcion=fila["descripcion"],
        organismo=fila["organismo"],
        monto_estimado=fila["monto_estimado"],
        moneda_iso=fila["moneda_iso"],
        fecha_cierre=fila["fecha_cierre"],
        area_codigos=list(fila["area_codigos"] or []),
        participamos=bool(fila["participamos"]),
        url_proceso=fila["url_proceso"],
        updated_at=fila["updated_at"],
    )


def _envio(fila: dict) -> EnvioPendiente:
    return EnvioPendiente(
        id=fila["id"],
        licitacion_id=fila["licitacion_id"],
        codigo=fila["codigo_externo"],
        nombre=fila["nombre"],
        organismo=fila["organismo"],
        monto_estimado=fila["monto_estimado"],
        moneda_iso=fila["moneda_iso"],
        fecha_cierre=fila["fecha_cierre"],
        interes=fila["interes"],
        motivos=fila["motivos"],
        url_proceso=fila["url_proceso"],
        intentos=fila["intentos"],
    )


class PostgresVigilanciaRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def candidatos(
        self,
        *,
        limite: int,
        areas: list[int],
        keywords: list[str],
        monto_minimo: float,
    ) -> list[Candidato]:
        condiciones: list[str] = []
        params: list = []

        if monto_minimo and monto_minimo > 0:
            condiciones.append("l.monto_estimado >= %s")
            params.append(monto_minimo)
        if areas:
            condiciones.append("l.area_codigos && %s::smallint[]")
            params.append(areas)
        if keywords:
            unidas = " OR ".join(
                ["l.search_vector @@ plainto_tsquery('spanish', %s)"] * len(keywords)
            )
            condiciones.append(f"({unidas})")
            params.extend(keywords)

        sql = _SELECT_CANDIDATO
        if condiciones:
            sql += " AND " + " AND ".join(condiciones)
        sql += " ORDER BY l.fecha_publicacion DESC NULLS LAST, l.id DESC LIMIT %s"
        params.append(limite)

        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(sql, params)
                return [_candidato(fila) for fila in cur.fetchall()]

    def existe_screening(self, licitacion_id: int, input_hash: str) -> bool:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT 1 FROM vigilancia_screenings "
                "WHERE licitacion_id = %s AND input_hash = %s LIMIT 1",
                (licitacion_id, input_hash),
            ).fetchone()
            return fila is not None

    def screenings_hoy(self, zona: str) -> int:
        with self._pool.connection() as conn:
            fila = conn.execute(
                # Solo cuentan las llamadas al modelo: lo resuelto por reglas
                # no consume cupo.
                "SELECT count(*) FROM vigilancia_screenings "
                "WHERE (created_at AT TIME ZONE %s)::date "
                "    = (now() AT TIME ZONE %s)::date "
                "  AND modelo IS DISTINCT FROM 'reglas'",
                (zona, zona),
            ).fetchone()
            return int(requerida(fila)[0])

    def guardar_screening(
        self,
        licitacion_id: int,
        input_hash: str,
        resultado: ResultadoScreening,
    ) -> int:
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                INSERT INTO vigilancia_screenings
                    (licitacion_id, input_hash, estado, interes, decision,
                     motivos, senales, modelo, tokens_entrada, tokens_salida,
                     latencia_ms, error, updated_at)
                VALUES (%s, %s, 'listo', %s, %s, %s, %s, %s, %s, %s, %s, NULL, now())
                ON CONFLICT (licitacion_id, input_hash) DO UPDATE SET
                    estado = 'listo',
                    interes = EXCLUDED.interes,
                    decision = EXCLUDED.decision,
                    motivos = EXCLUDED.motivos,
                    senales = EXCLUDED.senales,
                    modelo = EXCLUDED.modelo,
                    tokens_entrada = EXCLUDED.tokens_entrada,
                    tokens_salida = EXCLUDED.tokens_salida,
                    latencia_ms = EXCLUDED.latencia_ms,
                    error = NULL,
                    updated_at = now()
                RETURNING id
                """,
                (
                    licitacion_id,
                    input_hash,
                    resultado.interes,
                    resultado.decision,
                    Jsonb(resultado.motivos),
                    Jsonb(resultado.senales),
                    resultado.modelo,
                    resultado.tokens_entrada,
                    resultado.tokens_salida,
                    resultado.latencia_ms,
                ),
            ).fetchone()
            return int(requerida(fila)[0])

    def guardar_error_screening(
        self,
        licitacion_id: int,
        input_hash: str,
        error: str,
    ) -> int:
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                INSERT INTO vigilancia_screenings
                    (licitacion_id, input_hash, estado, error, updated_at)
                VALUES (%s, %s, 'error', %s, now())
                ON CONFLICT (licitacion_id, input_hash) DO UPDATE SET
                    estado = 'error',
                    error = EXCLUDED.error,
                    updated_at = now()
                RETURNING id
                """,
                (licitacion_id, input_hash, error),
            ).fetchone()
            return int(requerida(fila)[0])

    def encolar_envio(
        self,
        licitacion_id: int,
        *,
        canal: str,
        tipo: str,
    ) -> bool:
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                INSERT INTO vigilancia_envios (licitacion_id, canal, tipo)
                VALUES (%s, %s, %s)
                ON CONFLICT (licitacion_id, canal, tipo) DO NOTHING
                RETURNING id
                """,
                (licitacion_id, canal, tipo),
            ).fetchone()
            return fila is not None

    def envios_pendientes(self, limite: int) -> list[EnvioPendiente]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(_SELECT_ENVIO, (limite,))
                return [_envio(fila) for fila in cur.fetchall()]

    def marcar_envio(
        self,
        envio_id: int,
        *,
        enviado: bool,
        error: str | None,
        max_intentos: int,
    ) -> None:
        with self._pool.connection() as conn:
            if enviado:
                conn.execute(
                    "UPDATE vigilancia_envios SET estado = 'enviado', "
                    "enviado_en = now(), intentos = intentos + 1, "
                    "ultimo_error = NULL WHERE id = %s",
                    (envio_id,),
                )
                return
            conn.execute(
                """
                UPDATE vigilancia_envios
                SET intentos = intentos + 1,
                    ultimo_error = %s,
                    estado = CASE
                        WHEN intentos + 1 >= %s THEN 'error'
                        ELSE 'pendiente'
                    END
                WHERE id = %s
                """,
                (error, max_intentos, envio_id),
            )
