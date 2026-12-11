"""Repositorio PostgreSQL de los criterios del score (fila única id = 1)."""
from __future__ import annotations

from uuid import UUID

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from ..application.criterios import criterios_a_dict, criterios_desde_dict
from ..domain.scoring import CriteriosScoring


class PostgresCriteriosRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def obtener(self) -> CriteriosScoring | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT criterios FROM vigilancia_criterios WHERE id = 1"
            ).fetchone()
        if fila is None or not fila[0]:
            return None
        return criterios_desde_dict(fila[0])

    def guardar(self, criterios: CriteriosScoring, *, actor_id: UUID) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO vigilancia_criterios (id, criterios, actualizado_en, actualizado_por)
                VALUES (1, %s, now(), %s)
                ON CONFLICT (id) DO UPDATE SET
                    criterios = EXCLUDED.criterios,
                    actualizado_en = now(),
                    actualizado_por = EXCLUDED.actualizado_por
                """,
                (Jsonb(criterios_a_dict(criterios)), actor_id),
            )
