"""Contrato HTTP de licitaciones con servicio en memoria."""
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.modules.licitaciones.api.router import get_service
from licitdata.modules.licitaciones.application.service import LicitacionesService
from licitdata.modules.licitaciones.domain.models import FiltrosLicitacion
from licitdata.modules.licitaciones.infrastructure.repository import (
    PostgresLicitacionesRepository,
)

from .fakes.licitaciones import FakeLicitacionesRepository


@pytest.fixture
def repo() -> FakeLicitacionesRepository:
    return FakeLicitacionesRepository()


@pytest.fixture
def api(repo):
    app = create_app()
    usuario = Usuario(
        id=uuid4(),
        email="ana@example.com",
        nombre="Ana",
        rol=Rol.ANALISTA,
        activo=True,
    )
    app.dependency_overrides[get_current_user] = lambda: usuario
    app.dependency_overrides[get_service] = lambda: LicitacionesService(repo)
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_listado_paginado(api):
    response = api.get("/api/v1/licitaciones?page=1&pageSize=20")

    assert response.status_code == 200
    body = response.json()
    assert body["totalRecords"] == 2
    assert body["totalPages"] == 1
    assert body["items"][0]["codigoExterno"] == "TEST-001"
    assert body["items"][0]["estadoNombre"] == "Presentación de oferta"
    assert body["items"][0]["montoEstimado"] == 1000000.0


def test_filtros_llegan_al_servicio(api, repo):
    response = api.get(
        "/api/v1/licitaciones?estado=101&estado=105&tipo=LIC-PUB"
        "&montoDesde=10&montoHasta=20&sortBy=monto_estimado&sortDir=asc"
    )

    assert response.status_code == 200
    assert response.json()["totalRecords"] == 2


def test_pagina_invalida_es_422(api):
    assert api.get("/api/v1/licitaciones?page=0").status_code == 422
    assert api.get("/api/v1/licitaciones?pageSize=101").status_code == 422


def test_rango_de_monto_invertido_es_regla_de_negocio(api):
    response = api.get("/api/v1/licitaciones?montoDesde=20&montoHasta=10")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "business_rule"


def test_detalle(api):
    response = api.get("/api/v1/licitaciones/TEST-001")

    assert response.status_code == 200
    body = response.json()
    assert body["codigoExterno"] == "TEST-001"
    assert body["departamentoNombre"] == "Antioquia"
    assert body["areaCodigos"] == [1]


def test_detalle_inexistente_404(api):
    response = api.get("/api/v1/licitaciones/NO-EXISTE")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_seguimiento_idempotente(api, repo):
    assert api.put("/api/v1/licitaciones/TEST-001/seguimiento").status_code == 204
    assert api.put("/api/v1/licitaciones/TEST-001/seguimiento").status_code == 204
    assert "TEST-001" in repo.seguidas

    assert api.delete("/api/v1/licitaciones/TEST-001/seguimiento").status_code == 204
    assert api.delete("/api/v1/licitaciones/TEST-001/seguimiento").status_code == 204
    assert "TEST-001" not in repo.seguidas


def test_seguimiento_inexistente_404(api):
    assert api.put("/api/v1/licitaciones/NO-EXISTE/seguimiento").status_code == 404


def test_listar_seguidas(api, repo):
    repo.seguidas.add("TEST-001")

    response = api.get("/api/v1/licitaciones/seguidas")

    assert response.status_code == 200
    assert response.json()["totalRecords"] == 1
    assert response.json()["items"][0]["seguida"] is True


def test_estadisticas(api, repo):
    response = api.get("/api/v1/licitaciones/estadisticas-estado?area=1")

    assert response.status_code == 200
    assert response.json() == [
        {"codigo": 101, "nombre": "Presentación de oferta", "total": 1},
        {"codigo": 105, "nombre": "Adjudicado", "total": 1},
    ]
    assert repo.estadisticas_llamadas == [(1, None)]


def test_requiere_autenticacion():
    app = create_app()
    app.dependency_overrides[get_service] = lambda: LicitacionesService(
        FakeLicitacionesRepository()
    )
    with TestClient(app) as client:
        response = client.get("/api/v1/licitaciones")

    assert response.status_code == 401


def test_solo_abiertas(api):
    response = api.get("/api/v1/licitaciones?soloAbiertas=true")

    assert response.status_code == 200
    assert response.json()["totalRecords"] == 1
    assert response.json()["items"][0]["codigoExterno"] == "TEST-001"
    assert response.json()["items"][0]["abierta"] is True


def test_solo_participadas(api):
    response = api.get("/api/v1/licitaciones?soloParticipadas=true")

    assert response.status_code == 200
    assert response.json()["totalRecords"] == 0


def test_respuesta_incluye_campos_de_oportunidad(api):
    body = api.get("/api/v1/licitaciones").json()["items"][0]

    assert body["participamos"] is False
    assert body["respuestasCount"] == 5
    assert body["proveedoresUnicosCount"] == 3
    assert body["numeroLotes"] == 1


def test_en_curso_y_respuestas_llegan_al_servicio(api, repo):
    response = api.get(
        "/api/v1/licitaciones?soloEnCurso=true&respuestasDesde=2&respuestasHasta=10"
    )

    assert response.status_code == 200
    assert repo.ultimos_filtros is not None
    assert repo.ultimos_filtros.solo_en_curso is True
    assert repo.ultimos_filtros.respuestas_desde == 2
    assert repo.ultimos_filtros.respuestas_hasta == 10


def test_exportar_csv(api, repo):
    response = api.get("/api/v1/licitaciones/exportar?soloAbiertas=true")

    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "attachment" in response.headers["content-disposition"]
    texto = response.content.decode("utf-8-sig")
    assert "codigo_externo;nombre" in texto
    assert "TEST-001" in texto
    assert repo.ultimos_filtros.solo_abiertas is True


def test_exportar_respeta_filtros(api, repo):
    api.get("/api/v1/licitaciones/exportar?estado=105&montoDesde=100")

    assert repo.ultimos_filtros.estados == (105,)
    assert str(repo.ultimos_filtros.monto_desde) == "100"


def test_el_export_devuelve_500_si_la_consulta_falla_antes_de_responder(repo, monkeypatch):
    """Si la base falla, el export responde 500: nunca un 200 con un CSV truncado."""
    app = create_app()
    usuario = Usuario(
        id=uuid4(),
        email="ana@example.com",
        nombre="Ana",
        rol=Rol.ANALISTA,
        activo=True,
    )
    app.dependency_overrides[get_current_user] = lambda: usuario
    app.dependency_overrides[get_service] = lambda: LicitacionesService(repo)

    def falla(*_args, **_kwargs):
        def generador():
            # El repositorio real devuelve un generador: la consulta se
            # ejecuta cuando el export empieza a transmitir.
            raise RuntimeError("base no disponible")
            yield  # pragma: no cover - nunca se alcanza

        return generador()

    monkeypatch.setattr(repo, "exportar", falla)

    with TestClient(app, raise_server_exceptions=False) as cliente:
        respuesta = cliente.get("/api/v1/licitaciones/exportar")

    assert respuesta.status_code == 500
    assert respuesta.json()["error"]["code"] == "internal_error"


def test_conteo_barato_con_page_size_uno(api):
    """El frontend usa pageSize=1 solo para leer totalRecords (tarjetas de resumen)."""
    response = api.get("/api/v1/licitaciones?page=1&pageSize=1")

    assert response.status_code == 200
    assert response.json()["totalRecords"] == 2


def test_filtros_de_vista_combinados_son_validos(api):
    response = api.get(
        "/api/v1/licitaciones?soloSeguidas=true&soloParticipadas=true&soloAbiertas=false"
    )

    assert response.status_code == 200
    assert "totalRecords" in response.json()


def test_valores_booleanos_invalidos_son_422(api):
    assert api.get("/api/v1/licitaciones?soloSeguidas=quizas").status_code == 422


def _csv(api, repo, nombre: str):
    original = repo._items

    def items():
        base = original()
        base[0] = replace(base[0], nombre=nombre)
        return base

    repo._items = items
    return api.get("/api/v1/licitaciones/exportar")


def test_csv_escapa_comas_comillas_y_saltos_de_linea(api, repo):
    import csv
    import io

    respuesta = _csv(api, repo, 'Equipos "premium"; con coma, y\nsalto')

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"].startswith("text/csv")
    texto = respuesta.content.decode("utf-8-sig")
    filas = list(csv.reader(io.StringIO(texto), delimiter=";"))
    assert filas[1][1] == 'Equipos "premium"; con coma, y\nsalto'
    assert len(filas[1]) == len(filas[0])


@pytest.mark.parametrize("peligroso", ["=HYPERLINK(\"http://x\")", "+cmd", "-1+1", "@SUM(A1)"])
def test_csv_neutraliza_formulas(api, repo, peligroso):
    import csv
    import io

    respuesta = _csv(api, repo, peligroso)

    texto = respuesta.content.decode("utf-8-sig")
    filas = list(csv.reader(io.StringIO(texto), delimiter=";"))
    assert filas[1][1] == f"'{peligroso}"


def test_csv_incluye_bom_y_cabecera(api):
    respuesta = api.get("/api/v1/licitaciones/exportar")

    assert respuesta.content.startswith("﻿".encode())
    assert "codigo_externo;nombre" in respuesta.content.decode("utf-8-sig")


# ── El export no puede retener la conexión del pool ──────────────────────────


def _fila_export(identificador: int, codigo: str) -> dict:
    return {
        "id": identificador,
        "codigo_externo": codigo,
        "nombre": f"Licitación {codigo}",
        "organismo": "ALCALDIA DE PRUEBA",
        "estado_codigo": 101,
        "estado_nombre": "Presentación de oferta",
        "estado_procedimiento": "Publicado",
        "tipo_codigo": "LIC-PUB",
        "fecha_publicacion": datetime(2026, 1, 1, tzinfo=UTC),
        "fecha_cierre": datetime(2026, 2, 1, tzinfo=UTC),
        "fecha_ultima_publicacion": datetime(2026, 1, 10, tzinfo=UTC),
        "monto_estimado": Decimal("1000000.00"),
        "moneda_iso": "COP",
        "oferentes_count": 3,
        "respuestas_count": 5,
        "proveedores_unicos_count": 3,
        "manifestaciones_count": 0,
        "visualizaciones": 10,
        "numero_lotes": 1,
        "duracion": 12,
        "unidad_duracion": "mes",
        "adjudicado": False,
        "justificacion_modalidad": None,
        "nombre_adjudicador": None,
        "participamos": False,
        "abierta": True,
        "seguida": False,
    }


class _PoolFalso:
    """Pool que anota cuántas conexiones están prestadas."""

    def __init__(self, filas: list[dict]) -> None:
        self.filas = filas
        self.activas = 0
        self.maximo = 0
        self.consultas: list[str] = []

    @contextmanager
    def connection(self):
        self.activas += 1
        self.maximo = max(self.maximo, self.activas)
        try:
            yield _ConexionFalsa(self)
        finally:
            self.activas -= 1

    def resolver(self, sql: str, params) -> list[dict]:
        if "SELECT l.id FROM licitaciones" in sql:
            return [{"id": fila["id"]} for fila in self.filas]
        if "SELECT l.id, l.codigo_externo" in sql:
            pedidos = params[-1] if params else []
            if isinstance(pedidos, int):
                pedidos = [fila["id"] for fila in self.filas][:pedidos]
            pedidos = set(pedidos)
            return [fila for fila in self.filas if fila["id"] in pedidos]
        return []


class _ConexionFalsa:
    def __init__(self, pool: _PoolFalso) -> None:
        self.pool = pool

    def execute(self, sql: str, params=None):
        self.pool.consultas.append(sql)
        return self

    def cursor(self, name=None, row_factory=None):
        return _CursorFalso(self.pool)

    def commit(self) -> None:
        return None

    def rollback(self) -> None:
        return None


class _CursorFalso:
    def __init__(self, pool: _PoolFalso) -> None:
        self.pool = pool
        self.filas: list[dict] = []

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> bool:
        return False

    def execute(self, sql: str, params=None):
        self.filas = self.pool.resolver(sql, params)
        return self

    def fetchall(self) -> list[dict]:
        return list(self.filas)

    def fetchmany(self, tamano: int) -> list[dict]:
        return self.filas[:tamano]


def test_el_export_no_retiene_la_conexion_durante_el_stream():
    """El export no puede quedarse con una conexión del pool mientras transmite.

    El cursor del servidor retenía la conexión hasta que el cliente acababa
    de consumir el stream: 25 exports lentos agotaban el pool y bloqueaban
    las peticiones ajenas. Ahora cada página se lee con su propia conexión,
    que vuelve al pool antes de entregar la fila.
    """
    filas = [_fila_export(1, "TEST-001"), _fila_export(2, "TEST-002")]
    pool = _PoolFalso(filas)
    repo = PostgresLicitacionesRepository(pool)

    iterador = repo.exportar(FiltrosLicitacion(), usuario_id=uuid4())

    primera = next(iterador)

    # La conexión ya se devolvió al pool: el generador está suspendido y no
    # tiene ninguna conexión abierta.
    assert primera.codigo_externo == "TEST-001"
    assert pool.activas == 0
    assert pool.maximo == 1

    restantes = list(iterador)

    assert [fila.codigo_externo for fila in restantes] == ["TEST-002"]
    assert pool.activas == 0


def test_el_export_del_router_no_retiene_la_conexion_durante_el_stream():
    """Lo mismo por HTTP: al empezar a transmitir no hay conexión retenida."""
    filas = [_fila_export(1, "TEST-001"), _fila_export(2, "TEST-002")]
    pool = _PoolFalso(filas)
    app = create_app()
    usuario = Usuario(
        id=uuid4(),
        email="ana@example.com",
        nombre="Ana",
        rol=Rol.ANALISTA,
        activo=True,
    )
    app.dependency_overrides[get_current_user] = lambda: usuario
    app.dependency_overrides[get_service] = lambda: LicitacionesService(
        PostgresLicitacionesRepository(pool)
    )

    with TestClient(app) as cliente:
        with cliente.stream("GET", "/api/v1/licitaciones/exportar") as respuesta:
            assert respuesta.status_code == 200
            # La respuesta ya empezó: el export no tiene ninguna conexión
            # del pool retenida.
            assert pool.activas == 0
            cuerpo = b"".join(respuesta.iter_bytes())

    app.dependency_overrides.clear()

    assert pool.activas == 0
    assert "TEST-001" in cuerpo.decode("utf-8-sig")
    assert "TEST-002" in cuerpo.decode("utf-8-sig")


@pytest.mark.parametrize("filas", [200, 201])
def test_el_export_no_trunca_el_ultimo_lote(filas):
    """El CSV entrega todas las filas, múltiplo del lote o no.

    El lote del CSV son 200 filas: el resto del buffer no puede perderse
    (ni cuando el total es múltiplo del lote ni cuando no lo es).
    """
    pool = _PoolFalso([_fila_export(i, f"TEST-{i}") for i in range(filas)])
    app = create_app()
    usuario = Usuario(
        id=uuid4(),
        email="ana@example.com",
        nombre="Ana",
        rol=Rol.ANALISTA,
        activo=True,
    )
    app.dependency_overrides[get_current_user] = lambda: usuario
    app.dependency_overrides[get_service] = lambda: LicitacionesService(
        PostgresLicitacionesRepository(pool)
    )

    with TestClient(app) as cliente:
        respuesta = cliente.get("/api/v1/licitaciones/exportar")

    app.dependency_overrides.clear()

    lineas = respuesta.content.decode("utf-8-sig").splitlines()
    assert respuesta.status_code == 200
    assert len(lineas) == filas + 1  # la cabecera más una línea por fila
    assert lineas[0].startswith("codigo_externo;nombre")
    assert lineas[-1].startswith(f"TEST-{filas - 1};")
