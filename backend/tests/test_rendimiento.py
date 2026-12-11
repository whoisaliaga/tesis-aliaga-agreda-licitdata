"""Tanda T1: consultas, lotes, singletons y knobs de rendimiento.

Cada prueba mira el efecto observable de la regla: el SQL que se arma, las
sentencias que llegan a la base, el número de instancias creadas y el
tamaño del payload.
"""
import httpx
import pytest

from licitdata.modules.documentos.domain.models import DocumentoFuente
from licitdata.modules.documentos.infrastructure.repository import (
    PostgresDocumentosRepository,
)
from licitdata.modules.ingesta.infrastructure import soda as soda_modulo
from licitdata.modules.ingesta.infrastructure.soda import SodaClient
from licitdata.modules.licitaciones.domain.models import FiltrosLicitacion
from licitdata.modules.licitaciones.infrastructure.repository import (
    PostgresLicitacionesRepository,
)
from licitdata.shared import config as config_modulo
from licitdata.shared import storage as storage_modulo
from licitdata.shared.config import Settings

# ── Dobles de base de datos que registran lo que se ejecuta ──────────────────


class CursorEspia:
    def __init__(self, registro, nombre=None, filas=None) -> None:
        self.registro = registro
        self.nombre = nombre
        self.filas_base = list(filas or [])
        self.filas = list(self.filas_base)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def execute(self, sql, params=None):
        self.registro["sentencias"].append(
            {"sql": sql, "params": params, "cursor": self.nombre}
        )
        if "count(*) AS total" in sql:
            self.filas = [{"total": 7}]
        elif "SELECT l.id FROM licitaciones" in sql and not self.filas_base:
            # La página se ordena por identificadores: el doble devuelve uno.
            self.filas = [{"id": 1}]
        else:
            self.filas = list(self.filas_base)
        return self

    def fetchone(self):
        return self.filas[0] if self.filas else None

    def fetchall(self):
        return self.filas

    def fetchmany(self, size):
        lote = self.filas[:size]
        self.filas = self.filas[size:]
        return lote


class ConexionEspia:
    def __init__(self, registro, filas_por_consulta=None) -> None:
        self.registro = registro
        self.filas_por_consulta = filas_por_consulta or {}

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def cursor(self, row_factory=None, name=None):
        return CursorEspia(self.registro, nombre=name)

    def execute(self, sql, params=None):
        self.registro["sentencias"].append(
            {"sql": sql, "params": params, "cursor": None}
        )
        filas: list = []
        for fragmento, resultado in self.filas_por_consulta.items():
            if fragmento in sql:
                filas = list(resultado)
                break
        cursor = CursorEspia(self.registro, filas=filas)
        return cursor


class PoolEspia:
    def __init__(self, filas_por_consulta=None) -> None:
        self.registro: dict = {"sentencias": []}
        self.filas_por_consulta = filas_por_consulta or {}

    def connection(self):
        return ConexionEspia(self.registro, self.filas_por_consulta)


def _filtros(**cambios) -> FiltrosLicitacion:
    base = {"search": None, "page": 1, "page_size": 20}
    base.update(cambios)
    return FiltrosLicitacion(**base)


# ── T1.1 · El conteo no necesita el JOIN de estados ────────────────────────


def _consulta_de_conteo(pool: PoolEspia) -> str:
    """SQL del conteo (después del ajuste de umbral, si lo hubo)."""
    for sentencia in pool.registro["sentencias"]:
        if "count(*) AS total" in sentencia["sql"]:
            return sentencia["sql"]
    raise AssertionError("no se ejecutó el conteo")


def _consulta_de_identificadores(pool: PoolEspia) -> str:
    """SQL de la lista estrecha que ordena la página."""
    for sentencia in pool.registro["sentencias"]:
        if "SELECT l.id FROM licitaciones" in sentencia["sql"]:
            return sentencia["sql"]
    raise AssertionError("no se ejecutó la consulta de identificadores")


def _consulta_de_filas(pool: PoolEspia) -> str:
    """SQL que trae las filas de la página."""
    for sentencia in pool.registro["sentencias"]:
        if "l.id = ANY(%s)" in sentencia["sql"]:
            return sentencia["sql"]
    raise AssertionError("no se ejecutó la consulta de filas")


def test_el_conteo_no_hace_join_con_estados_licitacion():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    repo.listar(_filtros(), usuario_id=None)

    conteo = _consulta_de_conteo(pool)
    filas = _consulta_de_filas(pool)
    assert "count(*)" in conteo
    assert "estados_licitacion" not in conteo
    # La página sí necesita el nombre del estado.
    assert "estados_licitacion" in filas


# ── T1.7 · El conteo y la lista de identificadores no pagan el JOIN ─────────


def test_el_conteo_no_hace_join_de_seguidas_sin_ese_filtro():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    repo.listar(_filtros(), usuario_id=None)

    conteo = _consulta_de_conteo(pool)
    assert "licitaciones_seguidas" not in conteo


def test_el_conteo_mantiene_el_join_de_seguidas_cuando_el_filtro_lo_pide():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    repo.listar(_filtros(solo_seguidas=True), usuario_id=None)

    conteo = _consulta_de_conteo(pool)
    assert "licitaciones_seguidas" in conteo


def test_la_pagina_se_ordena_por_identificadores_y_luego_trae_las_filas():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    repo.listar(_filtros(search="contrato"), usuario_id=None)

    identificadores = _consulta_de_identificadores(pool)
    filas = _consulta_de_filas(pool)
    # La lista ordenada proyecta solo el identificador: ordenar 2.700 filas con
    # 30 columnas cada una costaba más que el resto de la consulta junta.
    # (El nombre aparece en la expresión de relevancia, no en la proyección.)
    proyectado = identificadores.split("FROM licitaciones")[0]
    assert "l.nombre" not in proyectado
    assert "l.organismo" not in proyectado
    assert "l.id" in proyectado
    assert "l.id = ANY(%s)" in filas
    assert "l.nombre" in filas


# ── T1.6 · Todas las ramas de la búsqueda son indexables ───────────────────


def test_la_busqueda_usa_una_similitud_alta_y_indexable():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    repo.listar(_filtros(search="contrato"), usuario_id=None)

    where = _consulta_de_conteo(pool)
    assert "similarity(" in where
    assert "> 0.5" in where
    # La rama de similitud se apoya en el operador `%` de `pg_trgm`, que sí
    # es indexable (`%%` es el escape de psycopg para un `%` literal).
    assert "%% f_unaccent(%s)" in where
    assert "codigo_externo ILIKE" in where
    assert "nit_entidad =" in where
    assert "search_vector @@" in where


def test_la_busqueda_ajusta_el_umbral_de_pg_trgm_en_la_transaccion():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    repo.listar(_filtros(search="contrato"), usuario_id=None)

    ajuste = pool.registro["sentencias"][0]["sql"]
    assert "pg_trgm.similarity_threshold = 0.5" in ajuste


def test_sin_busqueda_no_se_ajusta_el_umbral_de_pg_trgm():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    repo.listar(_filtros(), usuario_id=None)

    assert not any(
        "pg_trgm.similarity_threshold" in sentencia["sql"]
        for sentencia in pool.registro["sentencias"]
    )


def test_el_umbral_de_similitud_es_el_acordado():
    from licitdata.modules.licitaciones.infrastructure import repository as modulo

    assert modulo._SIMILITUD_MINIMA == 0.5


# ── T1.2 · El upsert de ingesta solo reescribe lo que cambió ────────────────


def test_el_upsert_solo_reescribe_cuando_hay_cambios():
    from licitdata.modules.ingesta.infrastructure.repository import _UPSERT

    assert "IS DISTINCT FROM" in _UPSERT
    assert "licitaciones.deleted_at IS NOT NULL" in _UPSERT


# ── T1.5 · La migración de índices es aditiva y reversible ─────────────────


def _modulo_migracion():
    import importlib.util
    import pathlib

    ruta = (
        pathlib.Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "0025_indices_rendimiento.py"
    )
    spec = importlib.util.spec_from_file_location("migracion_0025", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_la_migracion_de_indices_cuelga_de_la_0024():
    modulo = _modulo_migracion()

    assert modulo.revision == "0025_indices_rendimiento"
    assert modulo.down_revision == "0024_elimina_historico"


def test_la_migracion_de_indices_es_reversible(monkeypatch):
    modulo = _modulo_migracion()
    ejecutadas: list[str] = []
    monkeypatch.setattr(modulo.op, "execute", ejecutadas.append)

    modulo.upgrade()
    creations = list(ejecutadas)
    ejecutadas.clear()
    modulo.downgrade()
    bajas = list(ejecutadas)

    assert creations
    for sql in creations:
        nombre = sql.split("ix_", 1)[1].split()[0].split("(")[0].strip()
        indice = f"ix_{nombre}"
        assert any(f"DROP INDEX IF EXISTS {indice}" in baja for baja in bajas), indice


def test_la_migracion_crea_los_indicies_pedidos(monkeypatch):
    modulo = _modulo_migracion()
    ejecutadas: list[str] = []
    monkeypatch.setattr(modulo.op, "execute", ejecutadas.append)

    modulo.upgrade()

    sql = "\n".join(ejecutadas)
    assert "ix_lic_codigo_trgm" in sql
    assert "gin_trgm_ops" in sql
    assert "ix_lic_nit_entidad" in sql
    assert "ix_lic_fecha_ultima_publicacion" in sql
    assert "ix_documentos_lic_estado" in sql
    assert "INCLUDE (texto_extraido_en)" in sql
    assert "ix_notificaciones_usuario_created" in sql
    # Un solo índice por clave: el que incluye la fecha de extracción
    # sustituye al simple.
    assert "ix_documentos_lic_estado_texto" not in sql


# ── T1.11 · El export se transmite por tramos ───────────────────────────────


def _fila_resumen(indice: int) -> dict:
    from datetime import UTC, datetime

    return {
        "id": indice,
        "codigo_externo": f"TEST-{indice}",
        "nombre": "Servicios",
        "organismo": "ALCALDIA",
        "estado_codigo": 101,
        "estado_nombre": "Presentación de oferta",
        "estado_procedimiento": "Publicado",
        "tipo_codigo": "LIC-PUB",
        "fecha_publicacion": datetime(2026, 1, 1, tzinfo=UTC),
        "fecha_cierre": None,
        "fecha_ultima_publicacion": None,
        "monto_estimado": None,
        "moneda_iso": "COP",
        "oferentes_count": 0,
        "respuestas_count": 0,
        "proveedores_unicos_count": 0,
        "manifestaciones_count": 0,
        "visualizaciones": 0,
        "numero_lotes": 1,
        "duracion": None,
        "unidad_duracion": None,
        "adjudicado": False,
        "justificacion_modalidad": None,
        "nombre_adjudicador": None,
        "participamos": False,
        "abierta": True,
        "seguida": False,
    }


def test_el_export_usa_un_cursor_de_servidor_y_trae_lotes():
    pool = PoolEspia()
    repo = PostgresLicitacionesRepository(pool)

    class ConexionConFilas(ConexionEspia):
        def cursor(self, row_factory=None, name=None):
            filas = [_fila_resumen(i) for i in range(3)]
            return CursorEspia(self.registro, nombre=name, filas=filas)

    pool.connection = lambda: ConexionConFilas(pool.registro)

    filas = repo.exportar(_filtros(), usuario_id=None)

    # El repositorio entrega un generador: no materializa las 10.000 filas.
    assert not isinstance(filas, list)
    assert [fila.codigo_externo for fila in filas] == ["TEST-0", "TEST-1", "TEST-2"]
    sentencia = pool.registro["sentencias"][0]
    assert sentencia["cursor"] is not None
    assert sentencia["cursor"].startswith("export_")


# ── T1.4 · Los documentos se indexan en un solo lote ────────────────────────


def _documento(indice: int) -> DocumentoFuente:
    from datetime import UTC, datetime

    return DocumentoFuente(
        id_documento=f"DOC-{indice}",
        nombre="pliego.pdf",
        descripcion="pliego",
        extension="pdf",
        url=f"https://example.test/{indice}",
        tamano=10,
        fecha_carga=datetime(2026, 1, 1, tzinfo=UTC),
    )


def test_el_lote_de_documentos_usa_una_sola_sentencia_de_insercion():
    pool = PoolEspia(
        filas_por_consulta={
            "GROUP BY licitacion_id": [(1, 2), (2, 1)],
        }
    )
    repo = PostgresDocumentosRepository(pool)

    totales = repo.upsert_lote(
        [
            (1, [_documento(1), _documento(2)]),
            (2, [_documento(3)]),
        ]
    )

    assert totales == {1: 2, 2: 1}
    assert len(pool.registro["sentencias"]) == 2
    insercion, conteo = pool.registro["sentencias"]
    assert "unnest(" in insercion["sql"]
    assert "INSERT INTO licitaciones_documentos" in insercion["sql"]
    assert "GROUP BY licitacion_id" in conteo["sql"]
    # Un solo parámetro de array por columna: no un INSERT por proceso.
    assert len(insercion["params"]) == 8


def test_el_lote_vacio_no_toca_la_base():
    pool = PoolEspia()
    repo = PostgresDocumentosRepository(pool)

    assert repo.upsert_lote([]) == {}
    assert pool.registro["sentencias"] == []


# ── T1.7 · El pool acompaña al pool de hilos ───────────────────────────────


def test_el_pool_por_defecto_cabe_con_el_pool_de_hilos():
    assert Settings().db_pool_max == 25


def test_el_tamano_del_pool_se_puede_ajustar_con_el_entorno(monkeypatch):
    monkeypatch.setenv("DB_POOL_MAX", "30")

    assert Settings().db_pool_max == 30


def test_el_pool_se_construye_con_el_tamano_configurado(monkeypatch):
    from licitdata.shared import db as db_modulo

    monkeypatch.setattr(db_modulo, "get_settings", lambda: Settings(db_pool_max=30))
    db_modulo.close_pool()
    try:
        pool = db_modulo.get_pool()
        assert pool.get_stats()["pool_max"] == 30
    finally:
        db_modulo.close_pool()


# ── T1.8 · Los clientes y el almacenamiento son singletons ───────────────────


def test_el_almacenamiento_es_un_singlet(monkeypatch):
    storage_modulo.get_almacenamiento.cache_clear()
    monkeypatch.setattr(storage_modulo, "MinioStorage", lambda settings: object())

    primero = storage_modulo.get_almacenamiento()
    segundo = storage_modulo.get_almacenamiento()

    assert primero is segundo
    storage_modulo.get_almacenamiento.cache_clear()


def test_los_clientes_http_de_soda_se_comparten():
    soda_modulo.cerrar_clientes()
    try:
        primero = SodaClient("https://example.test/resource", app_token="t")
        segundo = SodaClient("https://example.test/resource", app_token="t")
        otro = SodaClient("https://example.test/otro", app_token="t")

        assert primero._conexion() is segundo._conexion()
        assert primero._conexion() is not otro._conexion()
        assert isinstance(primero._conexion(), httpx.Client)
    finally:
        soda_modulo.cerrar_clientes()


def test_la_api_cierra_los_clientes_compartidos_al_apagar():
    from fastapi.testclient import TestClient

    from licitdata.main import create_app

    soda_modulo.cerrar_clientes()
    try:
        SodaClient("https://example.test/resource", app_token="t")._conexion()
        assert soda_modulo._CLIENTES

        with TestClient(create_app()):
            pass

        assert not soda_modulo._CLIENTES
    finally:
        soda_modulo.cerrar_clientes()


def test_el_servicio_de_analisis_se_reutiliza_por_proceso(monkeypatch):
    from licitdata.modules.analisis.infrastructure import composicion

    composicion.crear_servicio.cache_clear()
    monkeypatch.setattr(composicion, "crear_analizador", lambda pool: object())
    monkeypatch.setattr(composicion, "get_almacenamiento", lambda: object())

    pool = object()
    primero = composicion.crear_servicio(pool)
    segundo = composicion.crear_servicio(pool)

    assert primero is segundo
    composicion.crear_servicio.cache_clear()


def test_la_configuracion_no_expone_claves_nuevas():
    """El knob del pool es una variable de entorno, no una clave de la API."""
    assert "db_pool_max" in Settings.model_fields
    assert config_modulo._VALORES_POR_DEFECTO.keys() == {
        "JWT_SECRET",
        "SECRETS_KEY",
        "S3_ACCESS_KEY",
        "S3_SECRET_KEY",
    }


@pytest.mark.parametrize("nombre", ["db_pool_max", "db_pool_min"])
def test_los_knobs_del_pool_son_configurables_por_entorno(monkeypatch, nombre):
    monkeypatch.setenv(nombre.upper(), "12")

    assert getattr(Settings(), nombre) == 12
