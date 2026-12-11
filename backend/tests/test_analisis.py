"""Análisis Presente: orquestación y contrato HTTP."""
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from licitdata.main import create_app
from licitdata.modules.analisis.api.router import _revisiones, get_service
from licitdata.modules.analisis.application.service import PLAZO_ESTANCADO, AnalisisService
from licitdata.modules.analisis.domain.models import TextoDocumento
from licitdata.modules.ia.domain.models import ResultadoIA, UsoIA
from licitdata.modules.identidad.api.dependencies import get_current_user
from licitdata.modules.identidad.domain.models import Rol, Usuario
from licitdata.shared.errors import NotFoundError

from .fakes.analisis import (
    FakeAnalisisRepository,
    FakeAnalizador,
    FakeDocumentosService,
    FakeExtractor,
    FakeOfertasService,
    FakeRevisiones,
)


def _servicio(
    *,
    disponible: bool = False,
    documentos_fallan: bool = False,
    ofertas_fallan: bool = False,
    extractor_falla: bool = False,
):
    repo = FakeAnalisisRepository()
    repo.documentos_datos = [
        {
            "id": 1,
            "nombre": "pliego.pdf",
            "estado": "listo",
            "texto_metodo": "pdf",
            "texto_paginas": 12,
            "caracteres": 4000,
            "texto_error": None,
        }
    ]
    repo.textos_extraidos = [
        TextoDocumento(
            nombre="pliego.pdf",
            texto="Contratar servicios de cloud y nube; SOC para la entidad.",
            paginas=12,
            metodo="pdf",
            error=None,
        )
    ]
    repo.servicios_datos = [
        {
            "id": 1,
            "linea": "Cloud",
            "nombre": "Cloud Services",
            "palabras_clave": ["cloud", "nube"],
        },
        {
            "id": 2,
            "linea": "Ciberseguridad",
            "nombre": "SOC",
            "palabras_clave": ["soc", "monitoreo"],
        },
    ]
    documentos = FakeDocumentosService(fallar=documentos_fallan)
    ofertas = FakeOfertasService(fallar=ofertas_fallan)
    extractor = FakeExtractor(fallar=extractor_falla)
    analizador = FakeAnalizador(disponible=disponible)
    servicio = AnalisisService(repo, documentos, ofertas, extractor, analizador)
    return servicio, repo, documentos, ofertas, extractor, analizador


def _usuario() -> Usuario:
    return Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )


def test_inicia_y_reutiliza_el_analisis():
    servicio, repo, *_ = _servicio()

    analisis, iniciado = servicio.iniciar("TEST-001", _usuario().id)

    assert iniciado is True
    assert analisis.estado == "pendiente"

    segundo, iniciado_segundo = servicio.iniciar("TEST-001", _usuario().id)

    assert iniciado_segundo is False
    assert segundo.id == analisis.id
    assert analisis.licitacion_id in repo.analisis


def test_ejecuta_recopilacion_y_termina_sin_ia():
    servicio, repo, documentos, ofertas, extractor, _ = _servicio()
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)

    servicio.ejecutar(analisis.id, "TEST-001", _usuario().id)

    guardado = repo.obtener(1)
    assert guardado is not None
    assert guardado.estado == "sin_ia"
    assert "API key" in (guardado.error or "")
    assert guardado.contexto is not None
    assert guardado.contexto["totales"]["documentos"] == 1
    assert guardado.contexto["totales"]["conTexto"] == 1
    assert guardado.contexto["catalogo"][0]["nombre"] in {"Cloud Services", "SOC"}

    recopilacion = guardado.contexto["recopilacion"]
    assert {item["dataset"] for item in recopilacion} == {"dmgg-8hin", "hgi6-6wh3"}
    archivos = next(item for item in recopilacion if item["dataset"] == "dmgg-8hin")
    assert archivos["filas"] == 1
    assert archivos["estado"] == "ok"
    assert archivos["consultadoEn"]
    assert archivos["datasetActualizadoEn"]
    proponentes = next(item for item in recopilacion if item["dataset"] == "hgi6-6wh3")
    assert proponentes["filas"] == 2
    assert documentos.cerrado is True
    assert ofertas.cerrado is True
    assert extractor.ejecutado is True


def test_registra_incidencias_cuando_falla_la_recopilacion():
    servicio, repo, *_ = _servicio(
        documentos_fallan=True, ofertas_fallan=True, extractor_falla=True
    )
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)

    servicio.ejecutar(analisis.id, "TEST-001", _usuario().id)

    guardado = repo.obtener(1)
    assert guardado is not None
    faltantes = " ".join(guardado.contexto["faltantes"])
    assert "Documentos:" in faltantes
    assert "Oferentes:" in faltantes
    assert "Texto:" in faltantes

    recopilacion = guardado.contexto["recopilacion"]
    errores = [item for item in recopilacion if item["estado"] == "error"]
    assert {item["fuente"] for item in errores} == {
        "SECOP Archivos",
        "SECOP II - Proponentes",
    }
    assert all(item["detalle"] for item in errores)


def test_guarda_resultado_cuando_la_ia_esta_disponible():
    servicio, repo, _, _, _, analizador = _servicio(disponible=True)
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)

    servicio.ejecutar(analisis.id, "TEST-001", _usuario().id)

    guardado = repo.obtener(1)
    assert guardado is not None
    assert guardado.estado == "listo"
    assert guardado.recomendacion == "participar"
    assert guardado.confianza == 72
    assert guardado.resumen == "Proceso viable con aliado de SOC."
    assert analizador.contexto is not None
    assert analizador.contexto["textos"][0]["documento"] == "pliego.pdf"
    assert "recopilacion" not in analizador.contexto


def test_marca_desactualizado_cuando_cambian_los_insumos():
    servicio, repo, *_ = _servicio()
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)
    servicio.ejecutar(analisis.id, "TEST-001", _usuario().id)

    vigente = servicio.obtener("TEST-001")
    assert vigente.desactualizado is False

    repo.hash = "hash-nuevo"

    assert servicio.obtener("TEST-001").desactualizado is True


def test_regenerar_reclama_un_analisis_terminado():
    servicio, _, *_ = _servicio()
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)
    servicio.ejecutar(analisis.id, "TEST-001", _usuario().id)

    regenerado, iniciado = servicio.regenerar("TEST-001", _usuario().id)

    assert iniciado is True
    assert regenerado.estado == "pendiente"
    assert regenerado.input_hash is None


def _estancar(repo, minutos: int) -> None:
    from dataclasses import replace
    from datetime import UTC, datetime, timedelta

    actual = repo.analisis[1]
    repo.analisis[1] = replace(
        actual,
        estado="recopilando",
        updated_at=datetime.now(UTC) - timedelta(minutes=minutos),
    )


def test_iniciar_reclama_un_analisis_estancado():
    servicio, repo, *_ = _servicio()
    servicio.iniciar("TEST-001", _usuario().id)
    _estancar(repo, 30)

    analisis, iniciado = servicio.iniciar("TEST-001", _usuario().id)

    assert iniciado is True
    assert analisis.estado == "pendiente"


def test_regenerar_no_pisa_un_analisis_con_actividad_reciente():
    servicio, repo, *_ = _servicio()
    servicio.iniciar("TEST-001", _usuario().id)
    _estancar(repo, 1)

    analisis, iniciado = servicio.regenerar("TEST-001", _usuario().id)

    assert iniciado is False
    assert analisis.estado == "recopilando"


def test_revisa_analisis():
    servicio, repo, *_ = _servicio()
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)
    servicio.ejecutar(analisis.id, "TEST-001", _usuario().id)

    revisor = _usuario()
    revisado = servicio.revisar("TEST-001", revisor.id, "Validado con el equipo")

    assert revisado.revisado_por == str(revisor.id)
    assert revisado.notas_revision == "Validado con el equipo"
    assert revisado.revisado_en is not None


def test_licitacion_inexistente():
    servicio, *_ = _servicio()

    with pytest.raises(NotFoundError):
        servicio.iniciar("NO-EXISTE", _usuario().id)

    with pytest.raises(NotFoundError):
        servicio.obtener("NO-EXISTE")


@pytest.fixture
def api():
    servicio, *_ = _servicio()
    app = create_app()
    app.dependency_overrides[get_current_user] = _usuario
    app.dependency_overrides[get_service] = lambda: servicio
    app.dependency_overrides[_revisiones] = lambda: FakeRevisiones()
    with TestClient(app) as client:
        client.servicio = servicio  # type: ignore[attr-defined]
        yield client
    app.dependency_overrides.clear()


def test_api_inicia_y_consulta(api):
    respuesta = api.post("/api/v1/analisis/presente/TEST-001")

    assert respuesta.status_code == 202
    cuerpo = respuesta.json()
    assert cuerpo["iniciado"] is True
    assert cuerpo["analisis"]["estado"] == "pendiente"

    assert api.servicio.procesar_siguiente() is True  # lo que hace el worker
    consulta = api.get("/api/v1/analisis/presente/TEST-001")
    assert consulta.status_code == 200
    assert consulta.json()["estado"] == "sin_ia"
    assert consulta.json()["contexto"]["totales"]["documentos"] == 1

    segunda = api.post("/api/v1/analisis/presente/TEST-001")
    assert segunda.status_code == 202
    assert segunda.json()["iniciado"] is False


def test_api_regenerar_y_revisar(api):
    api.post("/api/v1/analisis/presente/TEST-001")
    api.servicio.procesar_siguiente()

    regenerar = api.post("/api/v1/analisis/presente/TEST-001/regenerar")
    assert regenerar.status_code == 202
    assert regenerar.json()["iniciado"] is True

    revision = api.post(
        "/api/v1/analisis/presente/TEST-001/revision",
        json={"notas": "Revisado"},
    )
    assert revision.status_code == 200
    assert revision.json()["notasRevision"] == "Revisado"


def test_api_lista(api):
    api.post("/api/v1/analisis/presente/TEST-001")

    listado = api.get("/api/v1/analisis/presente")

    assert listado.status_code == 200
    assert len(listado.json()["items"]) == 1
    assert listado.json()["items"][0]["codigo"] == "TEST-001"


def test_api_inexistente(api):
    assert api.get("/api/v1/analisis/presente/NO-EXISTE").status_code == 404
    assert api.post("/api/v1/analisis/presente/NO-EXISTE").status_code == 404


def test_api_requiere_autenticacion():
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/api/v1/analisis/presente/TEST-001").status_code == 401


def test_procesa_la_cola_en_orden_y_termina_vacia():
    servicio, repo, *_ = _servicio()
    servicio.iniciar("TEST-001", _usuario().id)

    assert servicio.procesar_siguiente() is True
    assert repo.analisis[1].estado == "sin_ia"
    assert servicio.procesar_siguiente() is False


def test_reanuda_los_analisis_interrumpidos():
    servicio, repo, *_ = _servicio()
    servicio.iniciar("TEST-001", _usuario().id)
    _estancar(repo, 1)

    assert servicio.reanudar_interrumpidos() == 1
    assert repo.analisis[1].estado == "pendiente"
    assert servicio.procesar_siguiente() is True


def test_un_fallo_inesperado_deja_el_analisis_en_error(monkeypatch):
    servicio, repo, *_ = _servicio()
    servicio.iniciar("TEST-001", _usuario().id)
    monkeypatch.setattr(
        type(servicio), "ejecutar", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
    )

    assert servicio.procesar_siguiente() is True
    assert repo.analisis[1].estado == "error"
    assert "boom" in (repo.analisis[1].error or "")


# ── T1.10 · Latido durante la llamada a la IA ──────────────────────────────


def test_la_ventana_de_estancamiento_supera_el_timeout_de_la_ia():
    """Un análisis en curso no puede reclamarse mientras la IA trabaja."""
    from licitdata.modules.ia.infrastructure.cliente import TIMEOUT_SEGUNDOS

    assert PLAZO_ESTANCADO.total_seconds() > TIMEOUT_SEGUNDOS


class _AnalizadorLento:
    """Observa el `updated_at` del análisis mientras la IA 'responde'."""

    def __init__(self, repo) -> None:
        self.repo = repo
        self.observado: tuple = ()

    def disponible(self) -> bool:
        return True

    def analizar(self, contexto: dict) -> ResultadoIA:
        antes = self.repo.obtener(1).updated_at
        time.sleep(0.05)
        despues = self.repo.obtener(1).updated_at
        self.observado = (antes, despues)
        return ResultadoIA(
            datos={
                "resumenEjecutivo": "Proceso viable.",
                "recomendacion": {"decision": "participar", "confianza": 70},
            },
            uso=UsoIA(modelo="fake", prompt_version="test"),
        )


def test_un_latido_no_devuelve_el_analisis_a_analizando():
    """Un latido tardío no puede pisar el estado final del análisis.

    El hilo del latido puede quedarse esperando a la base y escribir después
    de que el análisis terminó: si escribiera el estado, dejaría el análisis
    colgado hasta la ventana de estancamiento.
    """
    servicio, repo, documentos, ofertas, extractor, _ = _servicio()
    servicio = AnalisisService(
        repo, documentos, ofertas, extractor, FakeAnalizador(), intervalo_latido_s=0.01
    )
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)
    repo.actualizar_estado(analisis.id, "listo")

    with servicio._latido(analisis.id):
        time.sleep(0.05)

    assert repo.analisis[1].estado == "listo"


def test_el_analisis_se_mantiene_vivo_durante_la_llamada_a_la_ia():
    servicio, repo, documentos, ofertas, extractor, _ = _servicio()
    analizador = _AnalizadorLento(repo)
    servicio = AnalisisService(
        repo, documentos, ofertas, extractor, analizador, intervalo_latido_s=0.01
    )
    analisis, _ = servicio.iniciar("TEST-001", _usuario().id)

    servicio.ejecutar(analisis.id, "TEST-001", _usuario().id)

    antes, despues = analizador.observado
    assert antes is not None and despues is not None
    assert despues > antes
    assert repo.analisis[1].estado == "listo"


class RespuestasFalsas:
    """Repositorio de respuestas mínimo para probar el export CSV."""

    def licitacion_id(self, codigo: str) -> int | None:
        return 1

    def preguntas_actuales(self, licitacion_id: int) -> list[str]:
        return ["¿Cuál es el objeto?"]

    def listar(self, licitacion_id: int) -> dict[str, dict]:
        from licitdata.modules.analisis.infrastructure.respuestas import hash_pregunta

        return {
            hash_pregunta("¿Cuál es el objeto?"): {
                "pregunta": "¿Cuál es el objeto?",
                "respuesta": "=CMD('calc')",
                "respondido_por": "analista",
                "respondido_en": None,
            }
        }

    def listar_historial(self, licitacion_id: int) -> list[dict]:
        from datetime import UTC, datetime

        from licitdata.modules.analisis.infrastructure.respuestas import hash_pregunta

        return [
            {
                "id": 1,
                "hash": hash_pregunta("¿Cuál es el objeto?"),
                "pregunta": "¿Cuál es el objeto?",
                "respuesta": "Prestación de servicios de nube",
                "respondido_por": "Ana",
                "respondido_en": datetime(2026, 11, 1, 9, 0, tzinfo=UTC),
                "version": 1,
            }
        ]


def test_api_historial_de_respuestas(api):
    """El historial expone las versiones anteriores con su autor."""
    from licitdata.modules.analisis.api.router import _respuestas

    api.app.dependency_overrides[_respuestas] = lambda: RespuestasFalsas()

    respuesta = api.get("/api/v1/analisis/presente/TEST-001/preguntas/historial")

    assert respuesta.status_code == 200
    versiones = respuesta.json()
    assert len(versiones) == 1
    assert versiones[0]["respuesta"] == "Prestación de servicios de nube"
    assert versiones[0]["respondidoPor"] == "Ana"
    assert versiones[0]["version"] == 1


class _RolSinAnalisis:
    """Doble de rol sin permiso de análisis.

    Hoy `Rol.puede_analizar` es True para todos los roles (el rol base del
    sistema es `analista` y no queda un rol de solo lectura), así que el
    control del historial solo se puede observar con un doble que represente
    ese rol de solo lectura.
    """

    puede_analizar = False


def test_el_historial_exige_el_mismo_rol_que_las_respuestas(api):
    """Leer el historial exige el mismo rol que escribir las respuestas."""
    from licitdata.modules.analisis.api.router import _respuestas

    api.app.dependency_overrides[_respuestas] = lambda: RespuestasFalsas()

    lector = Usuario(
        id=uuid4(),
        email="lector@example.com",
        nombre="Lector",
        rol=_RolSinAnalisis(),  # type: ignore[arg-type]
        activo=True,
    )
    api.app.dependency_overrides[get_current_user] = lambda: lector

    respuesta = api.get("/api/v1/analisis/presente/TEST-001/preguntas/historial")

    assert respuesta.status_code == 403
    assert respuesta.json()["error"]["code"] == "forbidden"

    api.app.dependency_overrides[get_current_user] = _usuario

    respuesta = api.get("/api/v1/analisis/presente/TEST-001/preguntas/historial")

    assert respuesta.status_code == 200
    assert respuesta.json()[0]["respondidoPor"] == "Ana"


def test_el_historial_no_expone_mas_datos_que_las_preguntas_vigentes():
    """El historial no puede revelar más que las preguntas vigentes.

    `listar_preguntas` es de lectura para cualquier usuario autenticado
    (comportamiento preexistente que este cambio no toca). El historial solo
    puede añadir la metadata de las versiones, no datos nuevos.
    """
    from licitdata.modules.analisis.api.schemas import PreguntaOut, RespuestaHistorialOut

    campos_vigentes = set(PreguntaOut.model_fields)
    campos_historial = set(RespuestaHistorialOut.model_fields)

    assert campos_historial - campos_vigentes <= {"id", "version"}


def test_api_lista_rechaza_limite_fuera_de_rango(api):
    assert api.get("/api/v1/analisis/presente?limite=0").status_code == 422
    assert api.get("/api/v1/analisis/presente?limite=1000").status_code == 422


def test_api_regenerar_respeta_la_cuota_por_usuario(api, monkeypatch):
    """El cupo se agota y la respuesta usa el código del contrato."""
    from licitdata.modules.analisis.api import router as router_modulo
    from licitdata.shared.ratelimit import CuotaLlamadas

    usuario_fijo = Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )
    api.app.dependency_overrides[get_current_user] = lambda: usuario_fijo
    monkeypatch.setattr(
        router_modulo,
        "analisis_cuota",
        CuotaLlamadas("analisis_prueba", maximo=3, window_seconds=60),
    )
    # Encolar el análisis consume cupo: dispara una llamada al proveedor de IA.
    assert api.post("/api/v1/analisis/presente/TEST-001").status_code == 202
    api.servicio.procesar_siguiente()

    assert api.post("/api/v1/analisis/presente/TEST-001/regenerar").status_code == 202
    api.servicio.procesar_siguiente()
    assert api.post("/api/v1/analisis/presente/TEST-001/regenerar").status_code == 202
    api.servicio.procesar_siguiente()

    tercera = api.post("/api/v1/analisis/presente/TEST-001/regenerar")
    assert tercera.status_code == 429
    assert tercera.json()["error"]["code"] == "rate_limited"
    assert int(tercera.headers["Retry-After"]) > 0


def test_la_cuota_se_devuelve_si_no_se_hizo_trabajo(api, monkeypatch):
    """Reutilizar un análisis en cola no consume una segunda unidad."""
    from licitdata.modules.analisis.api import router as router_modulo
    from licitdata.shared.ratelimit import CuotaLlamadas

    usuario_fijo = Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )
    api.app.dependency_overrides[get_current_user] = lambda: usuario_fijo
    monkeypatch.setattr(
        router_modulo,
        "analisis_cuota",
        CuotaLlamadas("analisis_prueba_reutilizacion", maximo=2, window_seconds=60),
    )

    primera = api.post("/api/v1/analisis/presente/TEST-001")
    assert primera.status_code == 202
    assert primera.json()["iniciado"] is True

    # La segunda reutiliza el análisis en cola: no hay trabajo nuevo, así que
    # la unidad consumida se devuelve.
    segunda = api.post("/api/v1/analisis/presente/TEST-001")
    assert segunda.status_code == 202
    assert segunda.json()["iniciado"] is False

    # Con maximo=2, si la unidad no se devolviera esta llamada sería 429.
    assert api.post("/api/v1/analisis/presente/TEST-001/regenerar").status_code == 202


def test_la_cuota_se_devuelve_si_el_servicio_falla(api, monkeypatch):
    """Si preparar el análisis falla, la unidad consumida se devuelve."""
    from licitdata.modules.analisis.api import router as router_modulo
    from licitdata.shared.ratelimit import CuotaLlamadas

    usuario_fijo = Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )
    api.app.dependency_overrides[get_current_user] = lambda: usuario_fijo
    monkeypatch.setattr(
        router_modulo,
        "analisis_cuota",
        CuotaLlamadas("analisis_prueba_fallo", maximo=1, window_seconds=60),
    )
    original = api.servicio.regenerar

    def fallar(*args, **kwargs):
        raise RuntimeError("la base de datos no responde")

    monkeypatch.setattr(api.servicio, "regenerar", fallar)

    with pytest.raises(RuntimeError):
        api.post("/api/v1/analisis/presente/TEST-001/regenerar")

    monkeypatch.setattr(api.servicio, "regenerar", original)

    # La unidad se devolvió: con maximo=1 el siguiente intento entra.
    assert api.post("/api/v1/analisis/presente/TEST-001/regenerar").status_code == 202


def test_regenerar_crea_el_analisis_si_no_existe(api, monkeypatch):
    """Regenerar sobre una licitación sin análisis lo crea: no es un 404.

    La validación previa al consumo de cupo debe comprobar que la licitación
    existe, no que el análisis existe: una licitación nueva se analiza igual.
    """
    from licitdata.modules.analisis.api import router as router_modulo
    from licitdata.shared.ratelimit import CuotaLlamadas

    monkeypatch.setattr(
        router_modulo,
        "analisis_cuota",
        CuotaLlamadas("analisis_prueba_bootstrap", maximo=5, window_seconds=60),
    )

    respuesta = api.post("/api/v1/analisis/presente/TEST-001/regenerar")

    assert respuesta.status_code == 202
    assert respuesta.json()["iniciado"] is True


def test_el_endpoint_falla_cerrado_si_redis_cae(api, monkeypatch):
    """Sin Redis la cuota no se puede aplicar: 503 y no un análisis sin límite."""
    import redis

    from licitdata.modules.analisis.api import router as router_modulo
    from licitdata.shared import ratelimit

    class RedisCaido:
        def eval(self, *args, **kwargs):
            raise redis.RedisError("conexión perdida")

    monkeypatch.setattr(ratelimit, "get_redis", lambda: RedisCaido())
    monkeypatch.setattr(
        router_modulo,
        "analisis_cuota",
        ratelimit.CuotaLlamadas("analisis_prueba_caida", maximo=5, window_seconds=60),
    )

    respuesta = api.post("/api/v1/analisis/presente/TEST-001/regenerar")

    assert respuesta.status_code == 503
    assert respuesta.json()["error"]["code"] == "service_unavailable"


def test_export_de_preguntas_neutraliza_formulas(api):
    from licitdata.modules.analisis.api.router import _respuestas

    api.app.dependency_overrides[_respuestas] = lambda: RespuestasFalsas()

    respuesta = api.get("/api/v1/analisis/presente/TEST-001/preguntas/exportar")

    assert respuesta.status_code == 200
    cuerpo = respuesta.text
    assert "'=CMD('calc')" in cuerpo
    assert ",=CMD('calc')" not in cuerpo


def test_regenerar_inexistente_no_gasta_la_cuota(api, monkeypatch):
    """Una licitación inexistente responde 404 y no consume cupo.

    La identidad debe ser la misma en todas las peticiones: con un usuario
    nuevo por petición la clave de cuota cambiaba y la prueba pasaba aunque el
    orden de validación y consumo fuera el equivocado.
    """
    from licitdata.modules.analisis.api import router as router_modulo
    from licitdata.shared.ratelimit import CuotaLlamadas

    usuario_fijo = Usuario(
        id=uuid4(), email="ana@example.com", nombre="Ana", rol=Rol.ANALISTA, activo=True
    )
    api.app.dependency_overrides[get_current_user] = lambda: usuario_fijo
    monkeypatch.setattr(
        router_modulo,
        "analisis_cuota",
        CuotaLlamadas("analisis_prueba_vacio", maximo=2, window_seconds=60),
    )

    assert api.post("/api/v1/analisis/presente/NO-EXISTE/regenerar").status_code == 404

    api.post("/api/v1/analisis/presente/TEST-001")
    api.servicio.procesar_siguiente()

    # Con maximo=2, si el 404 hubiera gastado cupo esta llamada sería 429.
    assert api.post("/api/v1/analisis/presente/TEST-001/regenerar").status_code == 202
