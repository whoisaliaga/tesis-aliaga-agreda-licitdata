"""Caso de uso de sincronización con dobles en memoria."""
import threading
import time
from datetime import date

import httpx
import pytest

from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.modules.ingesta.application.service import IngestaService
from licitdata.modules.ingesta.domain.errors import SincronizacionEnCurso
from licitdata.modules.ingesta.infrastructure import soda as soda_modulo
from licitdata.modules.ingesta.infrastructure.soda import SodaClient

from .fakes.ingesta import FakeFuente, FakeIngestaRepository

DESDE = date(2026, 1, 1)
HASTA = date(2026, 1, 2)


def _fila(codigo: str, nombre: str = "Servicios de nube") -> dict:
    return {
        "id_del_proceso": codigo,
        "nombre_del_procedimiento": nombre,
        "descripci_n_del_procedimiento": "Servicios en la nube",
        "estado_resumen": "Presentación de oferta",
        "modalidad_de_contratacion": "Contratación directa",
        "entidad": "ALCALDIA DE PRUEBA",
        "nit_entidad": "900123",
        "precio_base": "1000",
        "fecha_de_publicacion_del": "2026-01-01T00:00:00.000",
        "departamento_entidad": "Antioquia",
        "ciudad_entidad": "Medellín",
        "urlproceso": {"url": "https://example.test"},
        "proveedores_que_manifestaron": "2",
        "visualizaciones_del": "5",
    }


def _servicio(paginas) -> tuple[IngestaService, FakeIngestaRepository]:
    repo = FakeIngestaRepository()
    return IngestaService(FakeFuente(paginas), repo), repo


def test_sincronizacion_completa():
    servicio, repo = _servicio([[_fila("A")], [_fila("B")]])

    resultado = servicio.sincronizar(DESDE, HASTA)

    assert resultado.estado == "ok"
    assert resultado.filas_leidas == 2
    assert resultado.filas_insertadas == 2
    assert resultado.filas_actualizadas == 0
    assert repo.procesos["A"].area_codigos == [1]


def test_segunda_corrida_actualiza():
    paginas = [[_fila("A")]]
    servicio, repo = _servicio(paginas)
    servicio.sincronizar(DESDE, HASTA)

    resultado = servicio.sincronizar(DESDE, HASTA)

    assert resultado.filas_insertadas == 0
    assert resultado.filas_actualizadas == 1


def test_limite_corta_la_fuente():
    servicio, repo = _servicio([[_fila("A"), _fila("B")]])

    resultado = servicio.sincronizar(DESDE, HASTA, limite=1)

    assert resultado.filas_leidas == 1
    assert list(repo.procesos) == ["A"]


def test_fila_invalida_cuenta_error_y_continua():
    servicio, repo = _servicio([[_fila("A"), {"sin": "datos"}, _fila("B")]])

    resultado = servicio.sincronizar(DESDE, HASTA)

    assert resultado.estado == "ok"
    assert resultado.filas_leidas == 3
    assert resultado.errores == 1
    assert set(repo.procesos) == {"A", "B"}


def test_fallo_de_fuente_marca_error():
    class FuenteRota:
        def iterar_actualizados(self, desde, hasta, limite=None):
            yield [_fila("A")]
            raise RuntimeError("SODA caído")

        def iterar_abiertos(self, limite=None):
            return
            yield  # pragma: no cover

    repo = FakeIngestaRepository()
    servicio = IngestaService(FuenteRota(), repo)

    with pytest.raises(RuntimeError, match="SODA"):
        servicio.sincronizar(DESDE, HASTA)

    resultado = repo.obtener(1)
    assert resultado.estado == "error"
    assert "SODA" in (resultado.mensaje or "")
    assert repo.en_curso is False


def test_no_permite_dos_sincronizaciones():
    servicio, repo = _servicio([])
    repo.en_curso = True

    with pytest.raises(SincronizacionEnCurso):
        servicio.sincronizar(DESDE, HASTA)


def test_ventana_invalida():
    servicio, _ = _servicio([])

    with pytest.raises(ReglaNegocio):
        servicio.sincronizar(HASTA, DESDE)


def test_historial_pagina():
    servicio, _ = _servicio([])
    servicio.sincronizar(DESDE, HASTA)

    items, total = servicio.historial(page=1, page_size=20)

    assert total == 1
    assert items[0].estado == "ok"


class _FuenteSolapada:
    """Las dos fases devuelven parte de los mismos procesos."""

    def __init__(self, actualizados, abiertos) -> None:
        self.actualizados = actualizados
        self.abiertos = abiertos

    def iterar_actualizados(self, desde, hasta, limite=None):
        yield from self.actualizados

    def iterar_abiertos(self, limite=None):
        yield from self.abiertos


def test_el_proceso_repetido_con_otro_contenido_guarda_la_ultima_version():
    """Si el origen manda el mismo proceso con otro contenido, gana la última.

    La fase de abiertos trae el estado vigente de un proceso que también
    apareció en la fase de actualizados: al deduplicar no se puede quedar con
    la versión vieja.
    """
    repo = FakeIngestaRepository()
    servicio = IngestaService(
        _FuenteSolapada(
            [[_fila("A")]],
            [[_fila("A", "Servicios de nube ACTUALIZADO")]],
        ),
        repo,
    )

    resultado = servicio.sincronizar(DESDE, HASTA)

    assert repo.procesos["A"].nombre == "Servicios de nube ACTUALIZADO"
    assert repo.upserts_por_codigo["A"] == 2
    assert resultado.filas_leidas == 2


def test_un_proceso_no_se_procesa_dos_veces():
    """`iterar_actualizados` y `iterar_abiertos` se solapan: el proceso se
    recupera e indexa una sola vez."""
    repo = FakeIngestaRepository()
    servicio = IngestaService(
        _FuenteSolapada([[_fila("A")]], [[_fila("A"), _fila("B")]]), repo
    )

    resultado = servicio.sincronizar(DESDE, HASTA)

    assert repo.upserts_por_codigo == {"A": 1, "B": 1}
    assert resultado.filas_leidas == 2
    assert resultado.filas_insertadas == 2


# ── El cliente HTTP compartido no se filtra entre hilos ──────────────────────


def _cliente_de_prueba(monkeypatch, manejador, instancias=None, demora=0.0):
    """Sustituye `httpx.Client` por una fábrica con transporte simulado."""
    original = httpx.Client

    def fabrica(*args, **kwargs):
        if instancias is not None:
            instancias.append(kwargs)
        if demora:
            time.sleep(demora)
        return original(*args, transport=httpx.MockTransport(manejador), **kwargs)

    monkeypatch.setattr(soda_modulo.httpx, "Client", fabrica)


def test_el_cliente_cerrado_se_vuelve_a_abrir(monkeypatch):
    """Tras `cerrar_clientes()` el `SodaClient` vivo reabre una conexión válida.

    El cliente compartido se cierra y sale del registro, pero el `SodaClient`
    conserva su referencia: si no comprueba `is_closed`, la siguiente
    petición usa un cliente cerrado y falla con RuntimeError.
    """
    peticiones = []

    def manejador(peticion):
        peticiones.append(peticion)
        return httpx.Response(200, json=[{"id": "1"}])

    _cliente_de_prueba(monkeypatch, manejador)
    soda_modulo.cerrar_clientes()
    try:
        cliente = SodaClient("https://example.test/resource", app_token="secreto")
        conexion = cliente._conexion()

        soda_modulo.cerrar_clientes()

        assert conexion.is_closed

        respuesta = cliente._conexion().get("/x.json")

        assert respuesta.status_code == 200
        assert len(peticiones) == 1
        assert not cliente._conexion().is_closed
    finally:
        soda_modulo.cerrar_clientes()


def test_el_registro_de_clientes_esta_protegido(monkeypatch):
    """Dos hilos que piden el mismo cliente obtienen el MISMO objeto.

    Sin candado, los dos hilos pueden crear dos clientes para la misma clave
    (base, token, timeout) y dejar uno sin cerrar en el registry.
    """
    instancias: list[dict] = []

    def manejador(_peticion):
        return httpx.Response(200, json=[])

    _cliente_de_prueba(monkeypatch, manejador, instancias, demora=0.05)
    soda_modulo.cerrar_clientes()
    try:
        resultados: list[httpx.Client] = []
        barrera = threading.Barrier(2)

        def pedir() -> None:
            barrera.wait(timeout=10)
            cliente = SodaClient("https://example.test/resource", app_token="t")
            resultados.append(cliente._conexion())

        hilos = [threading.Thread(target=pedir) for _ in range(2)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(timeout=30)

        assert len(resultados) == 2
        assert resultados[0] is resultados[1]
        assert len(instancias) == 1
        assert len(soda_modulo._CLIENTES) == 1
        assert all(not c.is_closed for c in soda_modulo._CLIENTES.values())
    finally:
        soda_modulo.cerrar_clientes()
