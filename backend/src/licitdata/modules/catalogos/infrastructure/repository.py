"""Repositorio PostgreSQL de catálogos.

SQL explícito y tipado. Sin procedimientos almacenados.
"""
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from ..domain.models import (
    AreaNegocio,
    Departamento,
    EstadoLicitacion,
    Moneda,
    TipoLicitacion,
)

_SQL_ESTADOS = """
    SELECT codigo, nombre, descripcion
    FROM estados_licitacion
    ORDER BY codigo
"""

_SQL_TIPOS = """
    SELECT codigo, nombre, slug, descripcion
    FROM tipos_licitacion
    ORDER BY codigo
"""

_SQL_MONEDAS = """
    SELECT codigo, nombre, simbolo, codigo_iso
    FROM monedas
    ORDER BY codigo
"""

_SQL_AREAS = """
    SELECT codigo, nombre
    FROM areas_negocio
    ORDER BY codigo
"""

_SQL_DEPARTAMENTOS = """
    SELECT codigo, nombre
    FROM departamentos
    ORDER BY nombre
"""


class PostgresCatalogosRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def _all(self, sql: str) -> list[dict]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(sql)
                return list(cur.fetchall())

    def estados_licitacion(self) -> list[EstadoLicitacion]:
        return [EstadoLicitacion(**row) for row in self._all(_SQL_ESTADOS)]

    def tipos_licitacion(self) -> list[TipoLicitacion]:
        return [TipoLicitacion(**row) for row in self._all(_SQL_TIPOS)]

    def monedas(self) -> list[Moneda]:
        return [Moneda(**row) for row in self._all(_SQL_MONEDAS)]

    def areas_negocio(self) -> list[AreaNegocio]:
        return [AreaNegocio(**row) for row in self._all(_SQL_AREAS)]

    def departamentos(self) -> list[Departamento]:
        return [Departamento(**row) for row in self._all(_SQL_DEPARTAMENTOS)]
