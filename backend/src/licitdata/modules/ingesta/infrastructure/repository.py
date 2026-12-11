"""Repositorio PostgreSQL de ingesta."""
from datetime import date

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from licitdata.shared.db import requerida

from ..domain.errors import SincronizacionEnCurso
from ..domain.models import Proceso, ResultadoSincronizacion

_COLUMNAS = (
    "codigo_externo",
    "nombre",
    "descripcion",
    "organismo",
    "nit_entidad",
    "estado_codigo",
    "tipo_codigo",
    "moneda_iso",
    "monto_estimado",
    "fecha_publicacion",
    "fecha_cierre",
    "fecha_adjudicacion",
    "departamento_codigo",
    "ciudad",
    "url_proceso",
    "id_portafolio",
    "referencia_proceso",
    "codigo_unspsc",
    "nombre_proveedor_adjudicado",
    "nit_proveedor_adjudicado",
    "valor_adjudicado",
    "fase",
    "tipo_contrato",
    "adjudicado",
    "estado_procedimiento",
    "area_codigos",
    "manifestaciones_count",
    "respuestas_count",
    "proveedores_unicos_count",
    "visualizaciones",
    "fecha_ultima_publicacion",
    "numero_lotes",
    "duracion",
    "unidad_duracion",
    "justificacion_modalidad",
    "nombre_adjudicador",
    "datos_origen",
)

# Columnas que se refrescan en cada conflicto: todas menos la clave.
_COLUMNAS_ACTUALIZADAS = _COLUMNAS[1:]

# El `ON CONFLICT` solo reescribe la fila cuando algo cambió de verdad:
# sin este filtro cada sincronización reescribía las 5.837 filas, movía
# `updated_at` (por eso no servía de marca de agua) y recalculaba el
# `search_vector` con sus tres índices GIN (235 MB de WAL en 30 minutos).
# `deleted_at IS NOT NULL` mantiene el resuscitate de una fila borrada lógicamente.
_UPSERT = f"""
    INSERT INTO licitaciones (
        {", ".join(_COLUMNAS)}
    ) VALUES (
        {", ".join("%s" for _ in _COLUMNAS)}
    )
    ON CONFLICT (codigo_externo) DO UPDATE SET
        {", ".join(f"{columna} = EXCLUDED.{columna}" for columna in _COLUMNAS_ACTUALIZADAS)},
        updated_at = now(),
        deleted_at = NULL
    WHERE licitaciones.deleted_at IS NOT NULL
       OR ({", ".join(f"licitaciones.{columna}" for columna in _COLUMNAS_ACTUALIZADAS)})
          IS DISTINCT FROM ({", ".join(f"EXCLUDED.{columna}" for columna in _COLUMNAS_ACTUALIZADAS)})
"""

_CANDIDATAS_RETENCION = """
    SELECT l.id FROM licitaciones l
    WHERE l.deleted_at IS NULL
      AND l.participamos = FALSE
      AND NOT EXISTS (
          SELECT 1 FROM licitaciones_seguidas s WHERE s.licitacion_id = l.id
      )
      AND (
          (l.fecha_cierre IS NOT NULL
           AND l.fecha_cierre < now() - make_interval(months => %s))
          OR (l.fecha_cierre IS NULL
              AND l.estado_codigo IN (105, 106)
              AND l.updated_at < now() - make_interval(months => %s))
      )
"""


def _resultado(fila: dict) -> ResultadoSincronizacion:
    return ResultadoSincronizacion(
        id=fila["id"],
        estado=fila["estado"],
        inicio=fila["inicio"],
        fin=fila["fin"],
        ventana_desde=fila["ventana_desde"],
        ventana_hasta=fila["ventana_hasta"],
        filas_leidas=fila["filas_leidas"],
        filas_insertadas=fila["filas_insertadas"],
        filas_actualizadas=fila["filas_actualizadas"],
        errores=fila["errores"],
        mensaje=fila["mensaje"],
    )


def _valores(proceso: Proceso) -> tuple:
    return (
        proceso.codigo_externo,
        proceso.nombre,
        proceso.descripcion,
        proceso.organismo,
        proceso.nit_entidad,
        proceso.estado_codigo,
        proceso.tipo_codigo,
        proceso.moneda_iso,
        proceso.monto_estimado,
        proceso.fecha_publicacion,
        proceso.fecha_cierre,
        proceso.fecha_adjudicacion,
        proceso.departamento_codigo,
        proceso.ciudad,
        proceso.url_proceso,
        proceso.id_portafolio,
        proceso.referencia_proceso,
        proceso.codigo_unspsc,
        proceso.nombre_proveedor_adjudicado,
        proceso.nit_proveedor_adjudicado,
        proceso.valor_adjudicado,
        proceso.fase,
        proceso.tipo_contrato,
        proceso.adjudicado,
        proceso.estado_procedimiento,
        proceso.area_codigos,
        proceso.manifestaciones_count,
        proceso.respuestas_count,
        proceso.proveedores_unicos_count,
        proceso.visualizaciones,
        proceso.fecha_ultima_publicacion,
        proceso.numero_lotes,
        proceso.duracion,
        proceso.unidad_duracion,
        proceso.justificacion_modalidad,
        proceso.nombre_adjudicador,
        Jsonb(proceso.datos_origen),
    )


class PostgresIngestaRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def liberar_interrumpidas(self) -> int:
        """Cierra como error las sincronizaciones que quedaron en curso al caer el worker."""
        with self._pool.connection() as conn:
            filas = conn.execute(
                "UPDATE sincronizaciones SET estado = 'error', fin = now(), "
                "mensaje = 'Interrumpida por reinicio del proceso' "
                "WHERE estado = 'en_curso' RETURNING id"
            ).fetchall()
        return len(filas)

    def iniciar(self, desde: date, hasta: date) -> ResultadoSincronizacion:
        try:
            with self._pool.connection() as conn:
                conn.execute(
                    "UPDATE sincronizaciones SET estado = 'error', fin = now(), "
                    "mensaje = 'Interrumpida por reinicio del proceso' "
                    "WHERE estado = 'en_curso' AND inicio < now() - INTERVAL '2 hours'"
                )
                fila = conn.execute(
                    "INSERT INTO sincronizaciones (estado, ventana_desde, ventana_hasta) "
                    "VALUES ('en_curso', %s, %s) "
                    "RETURNING id, estado, inicio, fin, ventana_desde, ventana_hasta, "
                    "filas_leidas, filas_insertadas, filas_actualizadas, errores, mensaje",
                    (desde, hasta),
                ).fetchone()
                return _resultado_fila(requerida(fila))
        except psycopg.errors.UniqueViolation as exc:
            raise SincronizacionEnCurso("Ya hay una sincronización en curso") from exc

    def encolar(self, desde: date, hasta: date) -> ResultadoSincronizacion:
        """Deja la sincronización en la cola para que la reclame un worker.

        Solo puede haber una pendiente: encolar otra cancela la anterior, que
        queda en `error` con el motivo del reemplazo.
        """
        try:
            with self._pool.connection() as conn:
                conn.execute(
                    "UPDATE sincronizaciones SET estado = 'error', fin = now(), "
                    "mensaje = 'Reemplazada por una sincronización más reciente' "
                    "WHERE estado = 'pendiente'"
                )
                fila = conn.execute(
                    "INSERT INTO sincronizaciones (estado, ventana_desde, ventana_hasta) "
                    "VALUES ('pendiente', %s, %s) "
                    "RETURNING id, estado, inicio, fin, ventana_desde, ventana_hasta, "
                    "filas_leidas, filas_insertadas, filas_actualizadas, errores, mensaje",
                    (desde, hasta),
                ).fetchone()
                return _resultado_fila(requerida(fila))
        except psycopg.errors.UniqueViolation as exc:
            raise SincronizacionEnCurso(
                "Ya hay una sincronización esperando ser ejecutada"
            ) from exc

    def reclamar_pendiente(self) -> tuple[int, date, date] | None:
        """Toma la sincronización pendiente y la pasa a `en_curso`.

        Usa `FOR UPDATE SKIP LOCKED` para que dos workers no reclame la misma.
        """
        with self._pool.connection() as conn:
            fila = conn.execute(
                """
                UPDATE sincronizaciones s
                SET estado = 'en_curso'
                FROM (
                    SELECT id FROM sincronizaciones
                    WHERE estado = 'pendiente'
                    ORDER BY inicio
                    LIMIT 1
                    FOR UPDATE SKIP LOCKED
                ) pendiente
                WHERE s.id = pendiente.id
                RETURNING s.id, s.ventana_desde, s.ventana_hasta
                """
            ).fetchone()
        if fila is None:
            return None
        return int(fila[0]), fila[1], fila[2]

    def finalizar(
        self,
        sync_id: int,
        *,
        estado: str,
        leidas: int,
        insertadas: int,
        actualizadas: int,
        errores: int,
        mensaje: str | None = None,
    ) -> None:
        with self._pool.connection() as conn:
            conn.execute(
                "UPDATE sincronizaciones SET estado = %s, fin = now(), "
                "filas_leidas = %s, filas_insertadas = %s, filas_actualizadas = %s, "
                "errores = %s, mensaje = %s WHERE id = %s",
                (estado, leidas, insertadas, actualizadas, errores, mensaje, sync_id),
            )

    def upsert(self, procesos: list[Proceso]) -> tuple[int, int]:
        if not procesos:
            return 0, 0

        unicos = {proceso.codigo_externo: proceso for proceso in procesos}
        codigos = list(unicos)

        with self._pool.connection() as conn:
            existentes = {
                fila[0]
                for fila in conn.execute(
                    "SELECT codigo_externo FROM licitaciones "
                    "WHERE codigo_externo = ANY(%s)",
                    (codigos,),
                )
            }
            with conn.cursor() as cur:
                cur.executemany(_UPSERT, [_valores(p) for p in unicos.values()])

        insertadas = sum(1 for codigo in codigos if codigo not in existentes)
        return insertadas, len(codigos) - insertadas

    def marcar_participacion(self, codigos: list[str]) -> int:
        if not codigos:
            return 0
        with self._pool.connection() as conn:
            cursor = conn.execute(
                "UPDATE licitaciones SET participamos = TRUE, updated_at = now() "
                "WHERE codigo_externo = ANY(%s) AND NOT participamos",
                (codigos,),
            )
            return cursor.rowcount

    def retener_cerradas(self, meses: int = 24, hard: bool = False) -> int:
        with self._pool.connection() as conn:
            if hard:
                cursor = conn.execute(
                    f"DELETE FROM licitaciones l USING ({_CANDIDATAS_RETENCION}) c "
                    "WHERE l.id = c.id",
                    (meses, meses),
                )
            else:
                cursor = conn.execute(
                    f"WITH candidatas AS ({_CANDIDATAS_RETENCION}) "
                    "UPDATE licitaciones l SET deleted_at = now(), updated_at = now() "
                    "FROM candidatas c WHERE l.id = c.id",
                    (meses, meses),
                )
            return cursor.rowcount

    def listar(
        self, offset: int, limit: int
    ) -> tuple[list[ResultadoSincronizacion], int]:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("SELECT count(*) AS total FROM sincronizaciones")
                total = int(requerida(cur.fetchone())["total"])
                cur.execute(
                    "SELECT id, estado, inicio, fin, ventana_desde, ventana_hasta, "
                    "filas_leidas, filas_insertadas, filas_actualizadas, errores, mensaje "
                    "FROM sincronizaciones ORDER BY inicio DESC LIMIT %s OFFSET %s",
                    (limit, offset),
                )
                return [_resultado(fila) for fila in cur.fetchall()], total

    def obtener(self, sync_id: int) -> ResultadoSincronizacion | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT id, estado, inicio, fin, ventana_desde, ventana_hasta, "
                    "filas_leidas, filas_insertadas, filas_actualizadas, errores, mensaje "
                    "FROM sincronizaciones WHERE id = %s",
                    (sync_id,),
                )
                fila = cur.fetchone()
                return _resultado(fila) if fila else None

    def cargar_departamentos(self) -> dict[str, str]:
        from licitdata.modules.ingesta.domain.catalogos_secop import normalizar

        with self._pool.connection() as conn:
            filas = conn.execute("SELECT nombre, codigo FROM departamentos").fetchall()
            return {normalizar(nombre): codigo for nombre, codigo in filas}

    def cargar_areas(self) -> list[tuple[int, list[str]]]:
        with self._pool.connection() as conn:
            return [
                (codigo, list(palabras or []))
                for codigo, palabras in conn.execute(
                    "SELECT codigo, palabras_clave FROM areas_negocio ORDER BY codigo"
                )
            ]


def _resultado_fila(fila: tuple) -> ResultadoSincronizacion:
    return ResultadoSincronizacion(
        id=fila[0],
        estado=fila[1],
        inicio=fila[2],
        fin=fila[3],
        ventana_desde=fila[4],
        ventana_hasta=fila[5],
        filas_leidas=fila[6],
        filas_insertadas=fila[7],
        filas_actualizadas=fila[8],
        errores=fila[9],
        mensaje=fila[10],
    )
