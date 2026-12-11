"""Repositorio PostgreSQL de notificaciones."""
from datetime import date
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from licitdata.shared.db import requerida

from ..domain.models import (
    LicitacionAlerta,
    Notificacion,
    PreferenciaAlerta,
    PreferenciaUsuario,
)

_DIAS_DEFAULT = [5, 3, 1]


def _notificacion(fila: dict) -> Notificacion:
    return Notificacion(
        id=fila["id"],
        licitacion_id=fila["licitacion_id"],
        licitacion_codigo=fila["licitacion_codigo"],
        tipo=fila["tipo"],
        titulo=fila["titulo"],
        mensaje=fila["mensaje"],
        leida=fila["leida"],
        created_at=fila["created_at"],
    )


class PostgresNotificacionesRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def preferencia(self, usuario_id: UUID) -> PreferenciaAlerta:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT dias_antes, alcance, canal FROM preferencias_alerta_cierre "
                "WHERE usuario_id = %s",
                (usuario_id,),
            ).fetchone()
            if fila is None:
                return PreferenciaAlerta(
                    dias_antes=list(_DIAS_DEFAULT), alcance="ambas", canal="in-app"
                )
            return PreferenciaAlerta(
                dias_antes=list(fila[0]), alcance=fila[1], canal=fila[2]
            )

    def guardar_preferencia(
        self, usuario_id: UUID, *, dias_antes: list[int], alcance: str, canal: str
    ) -> PreferenciaAlerta:
        with self._pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO preferencias_alerta_cierre
                    (usuario_id, dias_antes, alcance, canal, updated_at)
                VALUES (%s, %s, %s, %s, now())
                ON CONFLICT (usuario_id) DO UPDATE SET
                    dias_antes = EXCLUDED.dias_antes,
                    alcance = EXCLUDED.alcance,
                    canal = EXCLUDED.canal,
                    updated_at = now()
                """,
                (usuario_id, dias_antes, alcance, canal),
            )
        return PreferenciaAlerta(dias_antes=dias_antes, alcance=alcance, canal=canal)

    def preferencias_de_usuarios(self) -> list[PreferenciaUsuario]:
        with self._pool.connection() as conn:
            filas = conn.execute(
                """
                SELECT u.id,
                       COALESCE(p.dias_antes, '{5,3,1}'::smallint[]) AS dias_antes,
                       COALESCE(p.alcance, 'ambas') AS alcance,
                       COALESCE(p.canal, 'in-app') AS canal
                FROM usuarios u
                LEFT JOIN preferencias_alerta_cierre p ON p.usuario_id = u.id
                WHERE u.activo AND u.deleted_at IS NULL
                """
            ).fetchall()
            return [
                PreferenciaUsuario(
                    usuario_id=fila[0],
                    dias_antes=list(fila[1]),
                    alcance=fila[2],
                    canal=fila[3],
                )
                for fila in filas
            ]

    def licitaciones_para_alerta(
        self, usuario_id: UUID, dias: int, alcance: str
    ) -> list[LicitacionAlerta]:
        condiciones = []
        params: list = [dias]

        if alcance in {"seguidas", "ambas"}:
            condiciones.append(
                "EXISTS (SELECT 1 FROM licitaciones_seguidas s "
                "WHERE s.licitacion_id = l.id AND s.usuario_id = %s)"
            )
            params.append(usuario_id)
        if alcance in {"participadas", "ambas"}:
            condiciones.append("l.participamos")

        with self._pool.connection() as conn:
            filas = conn.execute(
                f"""
                SELECT l.id, l.codigo_externo, l.nombre, l.fecha_cierre
                FROM licitaciones l
                WHERE l.deleted_at IS NULL
                  AND l.estado_codigo NOT IN (105, 106)
                  AND COALESCE(l.estado_procedimiento, '') <> 'Cancelado'
                  AND l.fecha_cierre IS NOT NULL
                  AND (l.fecha_cierre AT TIME ZONE 'America/Bogota')::date
                      = (now() AT TIME ZONE 'America/Bogota')::date + %s
                  AND ({' OR '.join(condiciones) if condiciones else 'FALSE'})
                """,
                params,
            ).fetchall()
            return [
                LicitacionAlerta(
                    id=fila[0], codigo=fila[1], nombre=fila[2], fecha_cierre=fila[3]
                )
                for fila in filas
            ]

    def registrar_alerta(
        self, usuario_id: UUID, licitacion_id: int, dias: int, fecha_cierre: date
    ) -> bool:
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                INSERT INTO alertas_cierre_enviadas
                    (usuario_id, licitacion_id, dias_antes, fecha_cierre_programada)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (usuario_id, licitacion_id, dias_antes, fecha_cierre_programada)
                DO NOTHING
                RETURNING id
                """,
                (usuario_id, licitacion_id, dias, fecha_cierre),
            ).fetchone()
            return fila is not None

    def crear_notificacion(
        self,
        *,
        usuario_id: UUID,
        licitacion_id: int | None,
        licitacion_codigo: str | None,
        titulo: str,
        mensaje: str | None,
    ) -> int:
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                INSERT INTO notificaciones
                    (usuario_id, licitacion_id, licitacion_codigo, titulo, mensaje)
                VALUES (%s, %s, %s, %s, %s) RETURNING id
                """,
                (usuario_id, licitacion_id, licitacion_codigo, titulo, mensaje),
            ).fetchone()
            return requerida(fila)[0]

    def listar(
        self, usuario_id: UUID, offset: int, limit: int
    ) -> tuple[list[Notificacion], int, int]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT count(*) AS total, "
                    "count(*) FILTER (WHERE NOT leida) AS no_leidas "
                    "FROM notificaciones WHERE usuario_id = %s",
                    (usuario_id,),
                )
                resumen = cur.fetchone()
                cur.execute(
                    "SELECT id, licitacion_id, licitacion_codigo, tipo, titulo, "
                    "mensaje, leida, created_at FROM notificaciones "
                    "WHERE usuario_id = %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
                    (usuario_id, limit, offset),
                )
                return (
                    [_notificacion(fila) for fila in cur.fetchall()],
                    int(requerida(resumen)["total"]),
                    int(requerida(resumen)["no_leidas"]),
                )

    def contar_no_leidas(self, usuario_id: UUID) -> int:
        with self._pool.connection() as conn:
            return int(
                requerida(
                    conn.execute(
                        "SELECT count(*) FROM notificaciones "
                        "WHERE usuario_id = %s AND NOT leida",
                        (usuario_id,),
                    ).fetchone()
                )[0]
            )

    def marcar_leida(self, usuario_id: UUID, notificacion_id: int) -> bool:
        with self._pool.connection() as conn:
            cursor = conn.execute(
                "UPDATE notificaciones SET leida = TRUE "
                "WHERE id = %s AND usuario_id = %s",
                (notificacion_id, usuario_id),
            )
            return cursor.rowcount > 0

    def marcar_todas(self, usuario_id: UUID) -> int:
        with self._pool.connection() as conn:
            cursor = conn.execute(
                "UPDATE notificaciones SET leida = TRUE "
                "WHERE usuario_id = %s AND NOT leida",
                (usuario_id,),
            )
            return cursor.rowcount
