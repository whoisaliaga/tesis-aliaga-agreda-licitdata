"""Repositorio PostgreSQL de la bitácora de actividad."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from licitdata.shared.db import requerida

from ..domain.models import Actividad


class PostgresAuditoriaRepository:
    def __init__(self, pool) -> None:  # noqa: ANN001 - ConnectionPool de psycopg
        self._pool = pool

    def registrar(
        self,
        *,
        usuario_id: UUID | None,
        email: str | None,
        accion: str,
        exito: bool,
        ip: str | None,
        user_agent: str | None,
        detalle: dict | None,
    ) -> int:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "INSERT INTO actividad "
                "(usuario_id, email, accion, exito, ip, user_agent, detalle) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (
                    usuario_id,
                    email,
                    accion,
                    exito,
                    ip,
                    user_agent,
                    Jsonb(detalle) if detalle is not None else None,
                ),
            ).fetchone()
            return int(requerida(fila)[0])

    def listar(
        self,
        *,
        usuario_id: UUID | None,
        email: str | None,
        accion: str | None,
        desde: datetime | None,
        hasta: datetime | None,
        offset: int,
        limit: int,
    ) -> tuple[list[Actividad], int]:
        condiciones: list[str] = []
        params: list = []
        if usuario_id is not None:
            condiciones.append("usuario_id = %s")
            params.append(usuario_id)
        if email:
            condiciones.append("lower(email) = lower(%s)")
            params.append(email)
        if accion:
            condiciones.append("accion = %s")
            params.append(accion)
        if desde is not None:
            condiciones.append("created_at >= %s")
            params.append(desde)
        if hasta is not None:
            condiciones.append("created_at <= %s")
            params.append(hasta)
        donde = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""

        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(f"SELECT count(*) AS total FROM actividad {donde}", params)
                total = int(requerida(cur.fetchone())["total"])
                cur.execute(
                    "SELECT id, usuario_id, email, accion, exito, ip, user_agent, detalle, "
                    f"created_at FROM actividad {donde} "
                    "ORDER BY created_at DESC, id DESC LIMIT %s OFFSET %s",
                    [*params, limit, offset],
                )
                filas = cur.fetchall()
        return [Actividad(**fila) for fila in filas], total

    def depurar(self, *, dias: int) -> int:
        with self._pool.connection() as conn:
            return conn.execute(
                "DELETE FROM actividad WHERE created_at < now() - make_interval(days => %s)",
                (dias,),
            ).rowcount
