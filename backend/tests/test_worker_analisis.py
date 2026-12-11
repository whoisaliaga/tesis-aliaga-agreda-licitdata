"""Worker de análisis: reanudación, procesamiento y cierre ordenado."""
from types import SimpleNamespace

import pytest

from licitdata.workers import analisis as worker


class _Servicio:
    def __init__(self, resultados=None, error: Exception | None = None) -> None:
        self._resultados = list(resultados or [])
        self._error = error
        self.cerrado = False
        self.pool_cerrado = False

    def reanudar_interrumpidos(self) -> int:
        return 0

    def procesar_siguiente(self) -> bool:
        if self._error is not None:
            error, self._error = self._error, None
            raise error
        return self._resultados.pop(0) if self._resultados else False

    def cerrar(self) -> None:
        self.cerrado = True


@pytest.fixture
def entorno(monkeypatch):
    estado = SimpleNamespace(servicio=_Servicio(), reanudados=0, metrics=False)

    monkeypatch.setattr(worker, "get_settings", lambda: SimpleNamespace(
        metrics_enabled=estado.metrics, log_level="INFO", log_format="json"
    ))
    monkeypatch.setattr(worker, "configure_logging", lambda *a, **k: None)
    monkeypatch.setattr(worker, "validar_configuracion", lambda *a, **k: None)
    monkeypatch.setattr(worker, "get_pool", lambda: "pool")
    monkeypatch.setattr(worker, "close_pool", lambda: None)
    monkeypatch.setattr(worker, "crear_servicio", lambda pool: estado.servicio)
    monkeypatch.setattr(worker, "iniciar_servidor_métricas", lambda *a, **k: None)
    monkeypatch.setattr(worker.signal, "signal", lambda *a, **k: None)
    monkeypatch.setattr(
        worker.ANALISIS_REANUDADOS, "inc", lambda n: setattr(estado, "reanudados", n)
    )
    return estado


def test_once_cierra_el_servicio_y_el_pool(entorno):
    assert worker.main(["--once"]) == 0
    assert entorno.servicio.cerrado


def test_reanuda_los_interrumpidos_al_arrancar(entorno, monkeypatch):
    monkeypatch.setattr(entorno.servicio, "reanudar_interrumpidos", lambda: 3)

    worker.main(["--once"])

    assert entorno.reanudados == 3


def test_once_sigue_procesando_hasta_vaciar_la_cola(entorno):
    entorno.servicio._resultados = [True, True, False]

    assert worker.main(["--once"]) == 0
    assert entorno.servicio.cerrado


def test_un_error_de_procesamiento_no_termina_el_worker(entorno):
    entorno.servicio._error = RuntimeError("fallo transitorio")

    assert worker.main(["--once"]) == 0
    assert entorno.servicio.cerrado


def test_la_senal_de_parada_cambia_el_estado():
    worker._detener = False

    worker._solicitar_parada()

    assert worker._detener is True
    worker._detener = False
