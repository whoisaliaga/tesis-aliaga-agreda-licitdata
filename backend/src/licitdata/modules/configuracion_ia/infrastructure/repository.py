"""Repositorio PostgreSQL de configuración de IA."""
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from licitdata.shared.db import requerida

from ..domain.models import ConfiguracionIACifrada


def _fila(row: dict) -> ConfiguracionIACifrada:
    return ConfiguracionIACifrada(
        proveedor=row["proveedor"],
        base_url=row["base_url"],
        modelo=row["modelo"],
        api_key_cifrada=row["api_key_cifrada"],
        actualizado_en=row["updated_at"],
    )


class PostgresConfiguracionIARepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def obtener(self) -> ConfiguracionIACifrada | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT proveedor, base_url, modelo, api_key_cifrada, updated_at "
                    "FROM system_ai_provider WHERE id = 1"
                )
                fila = cur.fetchone()
                return _fila(fila) if fila else None

    def guardar(
        self,
        *,
        proveedor: str,
        base_url: str,
        modelo: str,
        api_key_cifrada: str | None,
        actualizado_por: UUID,
    ) -> ConfiguracionIACifrada:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    """
                    INSERT INTO system_ai_provider
                        (id, proveedor, base_url, modelo, api_key_cifrada,
                         actualizado_por, updated_at)
                    VALUES (1, %s, %s, %s, %s, %s, now())
                    ON CONFLICT (id) DO UPDATE SET
                        proveedor = EXCLUDED.proveedor,
                        base_url = EXCLUDED.base_url,
                        modelo = EXCLUDED.modelo,
                        api_key_cifrada = EXCLUDED.api_key_cifrada,
                        actualizado_por = EXCLUDED.actualizado_por,
                        updated_at = now()
                    RETURNING proveedor, base_url, modelo, api_key_cifrada, updated_at
                    """,
                    (proveedor, base_url, modelo, api_key_cifrada, actualizado_por),
                )
                return _fila(requerida(cur.fetchone()))

    def claves_cifradas(self) -> dict[str, str]:
        with self._pool.connection() as conn:
            filas = conn.execute(
                "SELECT proveedor, api_key_cifrada FROM ia_claves"
            ).fetchall()
        return {proveedor: cifrada for proveedor, cifrada in filas}

    def guardar_clave(
        self, *, proveedor: str, api_key_cifrada: str, actualizado_por: UUID
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO ia_claves (proveedor, api_key_cifrada, actualizado_en, actualizado_por)
                VALUES (%s, %s, now(), %s)
                ON CONFLICT (proveedor) DO UPDATE SET
                    api_key_cifrada = EXCLUDED.api_key_cifrada,
                    actualizado_en = now(),
                    actualizado_por = EXCLUDED.actualizado_por
                """,
                (proveedor, api_key_cifrada, actualizado_por),
            )

    def borrar_clave(self, proveedor: str) -> bool:
        with self._pool.connection() as conn:
            cur = conn.execute("DELETE FROM ia_claves WHERE proveedor = %s", (proveedor,))
            return cur.rowcount > 0
