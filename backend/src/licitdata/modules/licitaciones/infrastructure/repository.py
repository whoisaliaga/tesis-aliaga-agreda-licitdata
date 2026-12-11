"""Repositorio PostgreSQL del read model de licitaciones.

El SQL se construye con condiciones y parámetros; nunca se interpola entrada del usuario.
Las columnas de orden salen de una whitelist.
"""
from collections.abc import Iterator
from uuid import UUID, uuid4

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from licitdata.shared.db import requerida

from ..domain.filtros import SORT_COLUMNS
from ..domain.models import (
    EstadoConteo,
    FiltrosLicitacion,
    LicitacionDetalle,
    LicitacionResumen,
)

_EXPR_ABIERTA = (
    "(l.estado_codigo NOT IN (105, 106) "
    "AND COALESCE(l.estado_procedimiento, '') <> 'Cancelado' "
    "AND l.fecha_cierre IS NOT NULL "
    "AND (l.fecha_cierre AT TIME ZONE 'America/Bogota')::date "
    "    >= (now() AT TIME ZONE 'America/Bogota')::date)"
)

_EXPR_EN_CURSO = (
    "(l.estado_codigo NOT IN (105, 106) "
    "AND COALESCE(l.estado_procedimiento, '') <> 'Cancelado' "
    "AND l.fecha_ultima_publicacion >= now() - INTERVAL '30 days')"
)

_SELECT_RESUMEN = f"""
    SELECT l.id, l.codigo_externo, l.nombre, l.organismo,
           l.estado_codigo, e.nombre AS estado_nombre, l.estado_procedimiento,
           l.tipo_codigo, l.fecha_publicacion, l.fecha_cierre,
           l.fecha_ultima_publicacion, l.monto_estimado, l.moneda_iso,
           l.oferentes_count, l.respuestas_count,
           l.proveedores_unicos_count, l.manifestaciones_count, l.visualizaciones,
           l.numero_lotes, l.duracion, l.unidad_duracion, l.adjudicado,
           l.justificacion_modalidad, l.nombre_adjudicador,
           l.participamos,
           {_EXPR_ABIERTA} AS abierta,
           (sg.usuario_id IS NOT NULL) AS seguida
    FROM licitaciones l
    JOIN estados_licitacion e ON e.codigo = l.estado_codigo
    {{join}}
    WHERE {{where}}
"""

_JOIN_SEGUIDAS = (
    "LEFT JOIN licitaciones_seguidas sg "
    "ON sg.licitacion_id = l.id AND sg.usuario_id = %s"
)

# Umbral de similitud de la rama por parecido. Con el 0.3 por defecto de
# `pg_trgm` esa rama coincidía con el 43 % de la tabla (3.671 candidatos y
# 63 ms por búsqueda); con 0.5 el índice devuelve solo 1.128 filas (23 ms).
_SIMILITUD_MINIMA = 0.5

# Umbral de `pg_trgm` para la transacción de búsqueda. El predicado
# `similarity(...) > 0.5` no es indexable (PostgreSQL no puede usar el
# índice trigram con esa forma); el operador `%` sí lo es, y aplica el
# umbral de la sesión. Con `SET LOCAL` el índice trabaja con 0.5 y el
# predicado explícito deja el corte garantizado aunque el ajuste se pierda.
_UMBRAL_TRGM = "SET LOCAL pg_trgm.similarity_threshold = 0.5"

# Filas que trae cada página del export: el CSV se arma por tramos, sin
# materializar las 10.000 filas en memoria y sin retener la conexión del pool
# mientras el cliente consume el stream.
_LOTE_EXPORT = 500


def _resumen(row: dict) -> LicitacionResumen:
    return LicitacionResumen(
        id=row["id"],
        codigo_externo=row["codigo_externo"],
        nombre=row["nombre"],
        organismo=row["organismo"],
        estado_codigo=row["estado_codigo"],
        estado_nombre=row["estado_nombre"],
        estado_procedimiento=row["estado_procedimiento"],
        tipo_codigo=row["tipo_codigo"],
        fecha_publicacion=row["fecha_publicacion"],
        fecha_cierre=row["fecha_cierre"],
        fecha_ultima_publicacion=row["fecha_ultima_publicacion"],
        monto_estimado=row["monto_estimado"],
        moneda_iso=row["moneda_iso"],
        oferentes_count=row["oferentes_count"],
        respuestas_count=row["respuestas_count"],
        proveedores_unicos_count=row["proveedores_unicos_count"],
        manifestaciones_count=row["manifestaciones_count"],
        visualizaciones=row["visualizaciones"],
        numero_lotes=row["numero_lotes"],
        duracion=row["duracion"],
        unidad_duracion=row["unidad_duracion"],
        adjudicado=row["adjudicado"],
        justificacion_modalidad=row["justificacion_modalidad"],
        nombre_adjudicador=row["nombre_adjudicador"],
        abierta=bool(row["abierta"]),
        participamos=bool(row["participamos"]),
        seguida=bool(row["seguida"]),
    )


class PostgresLicitacionesRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    @staticmethod
    def _build(  # noqa: C901 - un ramo por filtro; dividirlo dispersaría la consulta
        filtros: FiltrosLicitacion, usuario_id: UUID
    ) -> tuple[str, str, list]:
        params: list = [usuario_id]
        where = ["l.deleted_at IS NULL"]

        if filtros.solo_seguidas:
            where.append("sg.usuario_id IS NOT NULL")

        if filtros.solo_abiertas:
            where.append(_EXPR_ABIERTA)

        if filtros.solo_en_curso:
            where.append(_EXPR_EN_CURSO)

        if filtros.solo_participadas:
            where.append("l.participamos IS TRUE")

        if filtros.respuestas_desde is not None:
            where.append("l.respuestas_count >= %s")
            params.append(filtros.respuestas_desde)

        if filtros.respuestas_hasta is not None:
            where.append("l.respuestas_count <= %s")
            params.append(filtros.respuestas_hasta)

        if filtros.search:
            # Cada rama es indexable: tsvector (GIN), `codigo_externo`
            # (trigram), `nit_entidad` (btree), `nombre` y `organismo`
            # (trigram sobre f_unaccent) y la similitud (trigram por el
            # operador `%`, que sí usa `ix_lic_nombre_trgm`).
            where.append(
                "(l.search_vector @@ websearch_to_tsquery('spanish', %s) "
                "OR l.codigo_externo ILIKE %s "
                "OR l.nit_entidad = %s "
                "OR f_unaccent(l.nombre) ILIKE f_unaccent(%s) "
                "OR f_unaccent(l.organismo) ILIKE f_unaccent(%s) "
                "OR (f_unaccent(l.nombre) %% f_unaccent(%s) "
                f"AND similarity(f_unaccent(l.nombre), f_unaccent(%s)) "
                f"> {_SIMILITUD_MINIMA}))"
            )
            patron = f"%{filtros.search}%"
            params.extend(
                [
                    filtros.search,
                    patron,
                    filtros.search.replace(".", "").replace("-", ""),
                    patron,
                    patron,
                    filtros.search,
                    filtros.search,
                ]
            )

        if filtros.estados:
            where.append("l.estado_codigo = ANY(%s)")
            params.append(list(filtros.estados))

        if filtros.tipo:
            where.append("l.tipo_codigo = %s")
            params.append(filtros.tipo)

        if filtros.organismo:
            where.append("l.organismo ILIKE %s")
            params.append(f"%{filtros.organismo}%")

        if filtros.fecha_desde:
            where.append("l.fecha_publicacion >= %s::date")
            params.append(filtros.fecha_desde)

        if filtros.fecha_hasta:
            where.append("l.fecha_publicacion < (%s::date + INTERVAL '1 day')")
            params.append(filtros.fecha_hasta)

        if filtros.area is not None:
            where.append("%s = ANY(l.area_codigos)")
            params.append(filtros.area)

        if filtros.sin_clasificar:
            where.append("COALESCE(cardinality(l.area_codigos), 0) = 0")

        if filtros.monto_desde is not None:
            where.append("l.monto_estimado >= %s")
            params.append(filtros.monto_desde)

        if filtros.monto_hasta is not None:
            where.append("l.monto_estimado <= %s")
            params.append(filtros.monto_hasta)

        if filtros.departamento:
            where.append("l.departamento_codigo = %s")
            params.append(filtros.departamento)

        if filtros.ciudad:
            where.append("l.ciudad = %s")
            params.append(filtros.ciudad)

        if filtros.con_fecha_cierre is True:
            where.append("l.fecha_cierre IS NOT NULL")
        elif filtros.con_fecha_cierre is False:
            where.append("l.fecha_cierre IS NULL")

        if filtros.oferentes_desde is not None:
            where.append("l.oferentes_count >= %s")
            params.append(filtros.oferentes_desde)

        if filtros.oferentes_hasta is not None:
            where.append("l.oferentes_count <= %s")
            params.append(filtros.oferentes_hasta)

        return _JOIN_SEGUIDAS, " AND ".join(where), params

    @staticmethod
    def _relevancia(filtros: FiltrosLicitacion) -> tuple[str, list]:
        """Con búsqueda y orden por defecto, los más pertinentes van primero."""
        if not filtros.search or filtros.sort_by != "fecha_publicacion":
            return "", []
        sql = (
            "(CASE WHEN l.codigo_externo ILIKE %s THEN 2 ELSE 0 END"
            " + ts_rank_cd(l.search_vector, websearch_to_tsquery('spanish', %s))"
            " + similarity(f_unaccent(l.nombre), f_unaccent(%s))) DESC, "
        )
        return sql, [filtros.search, filtros.search, filtros.search]

    def listar(
        self, filtros: FiltrosLicitacion, usuario_id: UUID
    ) -> tuple[list[LicitacionResumen], int]:
        join, where, params = self._build(filtros, usuario_id)
        columna = SORT_COLUMNS[filtros.sort_by]
        direccion = filtros.sort_dir.upper()
        offset = (filtros.page - 1) * filtros.page_size
        relevancia, params_orden = self._relevancia(filtros)
        orden = f"ORDER BY {relevancia}l.{columna} {direccion} NULLS LAST, l.id DESC"

        # El JOIN de "seguidas" solo hace falta si el filtro usa esa columna.
        # En el conteo y en la lista de identificadores estorba: `params[0]` es
        # el usuario del JOIN, así que sin JOIN el primer parámetro sobra.
        if filtros.solo_seguidas:
            join_consulta, params_consulta = join, params
        else:
            join_consulta, params_consulta = "", params[1:]

        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                if filtros.search:
                    conn.execute(_UMBRAL_TRGM)
                # El conteo no usa `estados_licitacion`: el JOIN solo hacía
                # falta para el nombre del estado en la página (4.9 ms y 1.940
                # buffers con el JOIN, 0.62 ms y 200 sin él).
                cur.execute(
                    f"SELECT count(*) AS total FROM licitaciones l {join_consulta} WHERE {where}",
                    params_consulta,
                )
                total = int(requerida(cur.fetchone())["total"])

                # La página se ordena sobre los identificadores: ordenar las 2.700
                # filas que casan con una búsqueda proyectando 30 columnas cada
                # una costaba más que el resto de la consulta junta. Primero la
                # lista estrecha y ya ordenada, después las filas de la página.
                cur.execute(
                    f"SELECT l.id FROM licitaciones l {join_consulta} WHERE {where} "
                    f"{orden} LIMIT %s OFFSET %s",
                    [*params_consulta, *params_orden, filtros.page_size, offset],
                )
                identificadores = [fila["id"] for fila in cur.fetchall()]

                filas: list[dict] = []
                if identificadores:
                    cur.execute(
                        _SELECT_RESUMEN.format(join=join, where="l.id = ANY(%s)") + f" {orden}",
                        [usuario_id, identificadores, *params_orden],
                    )
                    filas = cur.fetchall()

        return [_resumen(fila) for fila in filas], total

    def exportar(
        self, filtros: FiltrosLicitacion, usuario_id: UUID, limite: int = 10000
    ) -> Iterator[LicitacionResumen]:
        """Entrega las filas del export por páginas, sin retener la conexión.

        El cursor del servidor mantenía el resultado en PostgreSQL y la
        conexión del pool quedaba ocupada durante toda la transmisión: un
        cliente lento o desconectado retenía una conexión (y un cursor
        abierto) hasta que venciera el timeout, y 25 exports simultáneos
        agotaban el pool.

        Ahora el resultado se pagina: se leen los identificadores ordenados
        (una consulta corta) y cada página se lee con su propia conexión,
        que vuelve al pool antes de que el cliente consuma el siguiente
        tramo. Mientras el cliente consume el stream no hay ninguna conexión
        retenida.
        """
        join, where, params = self._build(filtros, usuario_id)
        columna = SORT_COLUMNS[filtros.sort_by]
        direccion = filtros.sort_dir.upper()
        orden = f"ORDER BY l.{columna} {direccion} NULLS LAST, l.id DESC"

        with self._pool.connection() as conn:
            if filtros.search:
                conn.execute(_UMBRAL_TRGM)
            # Cursor de servidor sobre los identificadores ordenados: fija la
            # foto del resultado (el export no cambia si entran filas nuevas
            # mientras el cliente consume el CSV) y se cierra en cuanto se
            # leen los identificadores.
            with conn.cursor(
                name=f"export_{uuid4().hex}", row_factory=dict_row
            ) as cur:
                cur.execute(
                    f"SELECT l.id FROM licitaciones l {join} WHERE {where} {orden} "
                    "LIMIT %s",
                    [*params, limite],
                )
                identificadores = [fila["id"] for fila in cur.fetchall()]

        for inicio in range(0, len(identificadores), _LOTE_EXPORT):
            pagina = identificadores[inicio : inicio + _LOTE_EXPORT]
            with self._pool.connection() as conn:
                with conn.cursor(row_factory=dict_row) as cur:
                    cur.execute(
                        _SELECT_RESUMEN.format(join=join, where="l.id = ANY(%s)")
                        + f" {orden}",
                        [usuario_id, pagina],
                    )
                    filas = cur.fetchall()
            por_id = {fila["id"]: fila for fila in filas}
            for licitacion_id in pagina:
                fila = por_id.get(licitacion_id)
                if fila is not None:
                    yield _resumen(fila)

    def obtener(self, codigo: str, usuario_id: UUID) -> LicitacionDetalle | None:
        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    f"""
                    SELECT l.*, e.nombre AS estado_nombre,
                           d.nombre AS departamento_nombre,
                           {_EXPR_ABIERTA} AS abierta,
                           EXISTS (
                               SELECT 1 FROM licitaciones_seguidas sg
                               WHERE sg.licitacion_id = l.id AND sg.usuario_id = %s
                           ) AS seguida
                    FROM licitaciones l
                    JOIN estados_licitacion e ON e.codigo = l.estado_codigo
                    LEFT JOIN departamentos d ON d.codigo = l.departamento_codigo
                    WHERE l.codigo_externo = %s AND l.deleted_at IS NULL
                    """,
                    (usuario_id, codigo),
                )
                fila = cur.fetchone()
                if fila is None:
                    return None

        return LicitacionDetalle(
            id=fila["id"],
            codigo_externo=fila["codigo_externo"],
            nombre=fila["nombre"],
            descripcion=fila["descripcion"],
            organismo=fila["organismo"],
            nit_entidad=fila["nit_entidad"],
            estado_codigo=fila["estado_codigo"],
            estado_nombre=fila["estado_nombre"],
            estado_procedimiento=fila["estado_procedimiento"],
            tipo_codigo=fila["tipo_codigo"],
            moneda_iso=fila["moneda_iso"],
            monto_estimado=fila["monto_estimado"],
            fecha_publicacion=fila["fecha_publicacion"],
            fecha_cierre=fila["fecha_cierre"],
            fecha_ultima_publicacion=fila["fecha_ultima_publicacion"],
            fecha_adjudicacion=fila["fecha_adjudicacion"],
            departamento_codigo=fila["departamento_codigo"],
            departamento_nombre=fila["departamento_nombre"],
            ciudad=fila["ciudad"],
            url_proceso=fila["url_proceso"],
            id_portafolio=fila["id_portafolio"],
            referencia_proceso=fila["referencia_proceso"],
            codigo_unspsc=fila["codigo_unspsc"],
            nombre_proveedor_adjudicado=fila["nombre_proveedor_adjudicado"],
            nit_proveedor_adjudicado=fila["nit_proveedor_adjudicado"],
            valor_adjudicado=fila["valor_adjudicado"],
            fase=fila["fase"],
            tipo_contrato=fila["tipo_contrato"],
            oferentes_count=fila["oferentes_count"],
            respuestas_count=fila["respuestas_count"],
            proveedores_unicos_count=fila["proveedores_unicos_count"],
            manifestaciones_count=fila["manifestaciones_count"],
            visualizaciones=fila["visualizaciones"],
            numero_lotes=fila["numero_lotes"],
            duracion=fila["duracion"],
            unidad_duracion=fila["unidad_duracion"],
            adjudicado=fila["adjudicado"],
            justificacion_modalidad=fila["justificacion_modalidad"],
            nombre_adjudicador=fila["nombre_adjudicador"],
            area_codigos=list(fila["area_codigos"] or []),
            abierta=bool(fila["abierta"]),
            participamos=bool(fila["participamos"]),
            seguida=bool(fila["seguida"]),
        )

    def _id_de(self, codigo: str) -> int | None:
        with self._pool.connection() as conn:
            fila = conn.execute(
                "SELECT id FROM licitaciones WHERE codigo_externo = %s AND deleted_at IS NULL",
                (codigo,),
            ).fetchone()
            return fila[0] if fila else None

    def seguir(self, usuario_id: UUID, codigo: str) -> bool:
        licitacion_id = self._id_de(codigo)
        if licitacion_id is None:
            return False
        with self._pool.connection() as conn:
            conn.execute(
                "INSERT INTO licitaciones_seguidas (usuario_id, licitacion_id) "
                "VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (usuario_id, licitacion_id),
            )
        return True

    def dejar_de_seguir(self, usuario_id: UUID, codigo: str) -> bool:
        licitacion_id = self._id_de(codigo)
        if licitacion_id is None:
            return False
        with self._pool.connection() as conn:
            conn.execute(
                "DELETE FROM licitaciones_seguidas "
                "WHERE usuario_id = %s AND licitacion_id = %s",
                (usuario_id, licitacion_id),
            )
        return True

    def estadisticas(
        self, area: int | None, sin_clasificar: bool | None
    ) -> list[EstadoConteo]:
        where = ["l.deleted_at IS NULL"]
        params: list = []
        if area is not None and not sin_clasificar:
            where.append("%s = ANY(l.area_codigos)")
            params.append(area)
        elif sin_clasificar:
            where.append("COALESCE(cardinality(l.area_codigos), 0) = 0")

        with self._pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(
                    "SELECT l.estado_codigo AS codigo, e.nombre, count(*)::int AS total "
                    "FROM licitaciones l "
                    "JOIN estados_licitacion e ON e.codigo = l.estado_codigo "
                    f"WHERE {' AND '.join(where)} "
                    "GROUP BY l.estado_codigo, e.nombre "
                    "ORDER BY l.estado_codigo",
                    params,
                )
                return [
                    EstadoConteo(
                        codigo=fila["codigo"],
                        nombre=fila["nombre"],
                        total=fila["total"],
                    )
                    for fila in cur.fetchall()
                ]
