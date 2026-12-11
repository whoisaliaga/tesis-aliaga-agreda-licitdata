"""Pool de conexiones PostgreSQL.

Se abre de forma perezosa: importar la app o correr tests unitarios no toca la base
de datos. Solo el primer uso real (o un health check) abre el pool.
"""
from psycopg_pool import ConnectionPool

from .config import get_settings

_pool: ConnectionPool | None = None


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = ConnectionPool(
            settings.database_url,
            min_size=settings.db_pool_min,
            max_size=settings.db_pool_max,
            timeout=10.0,
            open=False,
        )
    if _pool.closed:
        _pool.open()
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None and not _pool.closed:
        _pool.close()
    _pool = None


def requerida[T](fila: T | None) -> T:
    """Fila que la consulta garantiza (RETURNING, agregados, SELECT por clave).

    `fetchone()` tipa `T | None`; en consultas que siempre devuelven fila, un
    `None` es un fallo del servidor y no un caso de negocio, y se señala aquí
    en lugar de reventar más adelante con un `TypeError` opaco.
    """
    if fila is None:
        raise RuntimeError("La consulta no devolvió la fila esperada")
    return fila
