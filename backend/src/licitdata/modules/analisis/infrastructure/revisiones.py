"""Historial de revisiones humanas (viven por licitación)."""
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

ACUERDOS = {"de_acuerdo", "parcial", "en_desacuerdo"}


class RevisionesRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def licitacion_id(self, codigo: str) -> int | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT id FROM licitaciones WHERE codigo_externo = %s", (codigo,)
            ).fetchone()
        return fila[0] if fila else None

    def agregar(
        self,
        licitacion_id: int,
        usuario_id: UUID,
        acuerdo: str | None,
        decision_ia: str | None,
        notas: str | None,
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "INSERT INTO analisis_revisiones "
                "(licitacion_id, revisado_por, acuerdo, decision_ia, notas) "
                "VALUES (%s, %s, %s, %s, %s)",
                (licitacion_id, usuario_id, acuerdo, decision_ia, notas),
            )

    def listar(self, licitacion_id: int) -> list[dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT r.id, u.nombre AS revisado_por, r.revisado_en, r.acuerdo, "
                    "r.decision_ia, r.notas FROM analisis_revisiones r "
                    "LEFT JOIN usuarios u ON u.id = r.revisado_por "
                    "WHERE r.licitacion_id = %s ORDER BY r.revisado_en DESC, r.id DESC",
                    (licitacion_id,),
                )
                return cur.fetchall()
