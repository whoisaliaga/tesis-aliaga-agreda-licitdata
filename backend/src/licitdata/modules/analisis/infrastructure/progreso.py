"""Avance de la extracción de texto de un proceso."""
from psycopg_pool import ConnectionPool


class ProgresoRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def texto(self, codigo: str) -> tuple[int, int] | None:
        """(documentos con texto procesado, documentos descargados) o None."""
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT count(*) FILTER (WHERE d.texto_extraido_en IS NOT NULL), count(*) "
                "FROM licitaciones l "
                "LEFT JOIN licitaciones_documentos d "
                "  ON d.licitacion_id = l.id AND d.estado = 'listo' "
                "WHERE l.codigo_externo = %s GROUP BY l.id",
                (codigo,),
            ).fetchone()
        return (fila[0], fila[1]) if fila else None
