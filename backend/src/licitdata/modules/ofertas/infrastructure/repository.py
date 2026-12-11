"""Repositorio PostgreSQL de oferentes."""
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from ..domain.models import ContextoLicitacion, Oferente, OferenteFuente

_COLUMNAS = (
    "id, licitacion_id, nit_proveedor, nombre_proveedor, "
    "codigo_proveedor, fecha_publicacion"
)


def _oferente(fila: dict) -> Oferente:
    return Oferente(
        id=fila["id"],
        licitacion_id=fila["licitacion_id"],
        nit=fila["nit_proveedor"],
        nombre=fila["nombre_proveedor"],
        codigo_proveedor=fila["codigo_proveedor"],
        fecha_publicacion=fila["fecha_publicacion"],
    )


class PostgresOfertasRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def ids_por_codigo(self, codigos: list[str]) -> dict[str, int]:
        if not codigos:
            return {}
        with self._pool.connection() as conn:
            filas = conn.execute(
                "SELECT codigo_externo, id FROM licitaciones "
                "WHERE codigo_externo = ANY(%s) AND deleted_at IS NULL",
                (codigos,),
            ).fetchall()
            return {codigo: licitacion_id for codigo, licitacion_id in filas}

    def contexto(self, codigo: str) -> ContextoLicitacion | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT id, codigo_externo FROM licitaciones "
                "WHERE codigo_externo = %s AND deleted_at IS NULL",
                (codigo,),
            ).fetchone()
            if fila is None:
                return None
            return ContextoLicitacion(licitacion_id=fila[0], codigo=fila[1])

    def upsert(self, licitacion_id: int, oferentes: list[OferenteFuente]) -> int:
        if not oferentes:
            return 0
        unicos = {oferente.nit: oferente for oferente in oferentes if oferente.nit}
        if not unicos:
            return 0
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO licitaciones_ofertas (
                        licitacion_id, nit_proveedor, nombre_proveedor,
                        codigo_proveedor, fecha_publicacion
                    ) VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (licitacion_id, nit_proveedor) DO UPDATE SET
                        nombre_proveedor = EXCLUDED.nombre_proveedor,
                        codigo_proveedor = EXCLUDED.codigo_proveedor,
                        fecha_publicacion = EXCLUDED.fecha_publicacion
                    """,
                    [
                        (
                            licitacion_id,
                            oferente.nit,
                            oferente.nombre,
                            oferente.codigo_proveedor,
                            oferente.fecha_publicacion,
                        )
                        for oferente in unicos.values()
                    ],
                )
        return len(unicos)

    def listar(self, licitacion_id: int) -> list[Oferente]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"SELECT {_COLUMNAS} FROM licitaciones_ofertas "
                    "WHERE licitacion_id = %s ORDER BY nombre_proveedor NULLS LAST, nit_proveedor",
                    (licitacion_id,),
                )
                return [_oferente(fila) for fila in cur.fetchall()]

    def actualizar_contadores(self, licitacion_ids: list[int]) -> None:
        if not licitacion_ids:
            return
        with self._pool.connection() as conn:
            conn.execute(
                """
                UPDATE licitaciones l
                SET oferentes_count = COALESCE(sub.total, 0)
                FROM unnest(%s::bigint[]) AS ids(id)
                LEFT JOIN (
                    SELECT licitacion_id, count(*) AS total
                    FROM licitaciones_ofertas
                    WHERE licitacion_id = ANY(%s)
                    GROUP BY licitacion_id
                ) sub ON sub.licitacion_id = ids.id
                WHERE l.id = ids.id
                """,
                (licitacion_ids, licitacion_ids),
            )

    def codigos_alcance(self) -> list[str]:
        with self._pool.connection() as conn:
            filas = conn.execute(
                """
                SELECT l.codigo_externo
                FROM licitaciones l
                WHERE l.deleted_at IS NULL
                  AND (
                    (l.estado_codigo NOT IN (105, 106)
                     AND COALESCE(l.estado_procedimiento, '') <> 'Cancelado'
                     AND l.fecha_cierre IS NOT NULL
                     AND (l.fecha_cierre AT TIME ZONE 'America/Bogota')::date
                         >= (now() AT TIME ZONE 'America/Bogota')::date)
                    OR l.participamos
                    OR EXISTS (
                        SELECT 1 FROM licitaciones_seguidas s
                        WHERE s.licitacion_id = l.id
                    )
                  )
                """
            ).fetchall()
            return [fila[0] for fila in filas]
