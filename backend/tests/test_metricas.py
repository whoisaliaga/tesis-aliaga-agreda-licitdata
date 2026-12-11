"""Métricas: agregación por plantilla y colector de estado."""
from prometheus_client import CollectorRegistry

from licitdata.shared.metrics import (
    HTTP_REQUESTS,
    REGISTRY,
    _ColectorEstado,
    plantilla_ruta,
)


class _PeticionFalsa:
    """Doble de la petición con la ruta ya resuelta por Starlette."""

    def __init__(self, ruta: str | None) -> None:
        self.scope = {"route": _Ruta(ruta) if ruta else None}


class _Ruta:
    def __init__(self, path: str) -> None:
        self.path = path


def test_la_plantilla_de_ruta_no_depende_de_los_datos():
    peticion = _PeticionFalsa("/api/v1/licitaciones/{codigo}")

    assert plantilla_ruta(peticion) == "/api/v1/licitaciones/{codigo}"


def test_sin_ruta_resuelta_devuelve_un_marcador():
    assert plantilla_ruta(_PeticionFalsa(None)) == "sin_plantilla"


def test_las_peticiones_se_agregan_por_plantilla():
    """Dos licitaciones distintas no pueden crear dos series."""
    REGISTRY.unregister(HTTP_REQUESTS)
    try:
        HTTP_REQUESTS.clear()
        for _codigo in ("CO1.1", "CO1.2", "CO1.3"):
            HTTP_REQUESTS.labels("GET", "/api/v1/licitaciones/{codigo}", "200").inc()
        series = HTTP_REQUESTS.collect()
    finally:
        REGISTRY.register(HTTP_REQUESTS)

    # Cada serie expone el contador y su serie _created: solo cuenta el total.
    muestras = [m for m in series[0].samples if m.name.endswith("_total")]
    assert len(muestras) == 1
    assert muestras[0].value == 3


def test_el_colector_de_estado_degrada_sin_base_de_datos():
    """Si la base no responde, el colector no lanza: el scrape sigue."""

    class _PoolQueFalla:
        def connection(self):
            raise RuntimeError("base caida")

    colector = _ColectorEstado(_PoolQueFalla)
    familias = list(colector.collect())

    assert familias == []


def test_el_colector_de_estado_lee_las_filas():
    class _Cursor:
        def __init__(self, filas) -> None:
            self._filas = filas

        def fetchall(self):
            return self._filas

    class _Conn:
        def __init__(self, filas) -> None:
            self._filas = filas

        def execute(self, _consulta):
            return _Cursor(self._filas)

        def __enter__(self):
            return self

        def __exit__(self, *_excepcion):
            return False

    class _Pool:
        def __init__(self, filas) -> None:
            self._filas = filas

        def connection(self):
            return _Conn(self._filas)

    # La primera consulta cuenta por estado; el resto devuelve un escalar.
    filas = {"pendiente": 3, "analizando": 1}

    class _PoolMultiple(_Pool):
        def connection(self):
            class _ConnMultiple(_Conn):
                def execute(self, consulta):
                    if "GROUP BY estado" in consulta:
                        return _Cursor([("pendiente", 3), ("analizando", 1)])
                    return _Cursor([(7,)])

            return _ConnMultiple(self._filas)

    colector = _ColectorEstado(lambda: _PoolMultiple(filas))
    familias = list(colector.collect())

    assert familias
    estados = {
        m.labels["estado"]: m.value
        for m in familias[0].samples
        if m.name.endswith("_created") is False and m.value is not None
    }
    # Los estados con datos vienen de la base; el resto se publica con cero.
    assert estados["pendiente"] == 3
    assert estados["analizando"] == 1
    assert estados["listo"] == 0


def test_el_registro_es_el_personalizado():
    assert isinstance(REGISTRY, CollectorRegistry)


def test_el_colector_publica_todos_los_estados_del_analisis():
    """Los estados vacíos se publican con cero: el panel no muestra "sin datos"."""
    class _Cursor:
        def __init__(self, filas) -> None:
            self._filas = filas

        def fetchall(self):
            return self._filas

    class _Conn:
        def execute(self, consulta):
            if "GROUP BY estado" in consulta:
                return _Cursor([("listo", 5)])
            return _Cursor([(0,)])

        def __enter__(self):
            return self

        def __exit__(self, *_excepcion):
            return False

    class _Pool:
        def connection(self):
            return _Conn()

    colector = _ColectorEstado(lambda: _Pool())
    familias = {f.name: f for f in colector.collect()}

    estados = {
        muestra.labels["estado"]: muestra.value
        for muestra in familias["analisis_en_cola"].samples
    }
    assert estados["listo"] == 5
    assert estados["pendiente"] == 0
    assert estados["error"] == 0
