"""Cola de sincronización: la API encola y el worker ejecuta."""
from datetime import date

from licitdata.modules.ingesta.application.service import IngestaService
from licitdata.modules.ingesta.domain.errors import SincronizacionEnCurso
from licitdata.workers.sync_diario import ejecutar_pendiente

from .fakes.ingesta import FakeFuente, FakeIngestaRepository

DESDE = date(2026, 1, 1)
HASTA = date(2026, 1, 2)


def test_encolar_deja_la_sincronizacion_pendiente():
    repo = FakeIngestaRepository()

    resultado = repo.encolar(DESDE, HASTA)

    assert resultado.estado == "pendiente"
    assert repo.sincronizaciones[resultado.id].estado == "pendiente"


def test_encolar_cancela_la_pendiente_anterior():
    """Solo hay una sincronización pendiente: la nueva reemplaza a la anterior."""
    repo = FakeIngestaRepository()
    primera = repo.encolar(DESDE, HASTA)

    segunda = repo.encolar(DESDE, HASTA)

    assert repo.sincronizaciones[primera.id].estado == "error"
    assert (
        repo.sincronizaciones[primera.id].mensaje
        == "Reemplazada por una sincronización más reciente"
    )
    assert repo.sincronizaciones[segunda.id].estado == "pendiente"


def test_reclamar_toma_la_pendiente_y_la_pasa_a_en_curso():
    repo = FakeIngestaRepository()
    encolada = repo.encolar(DESDE, HASTA)

    reclamada = repo.reclamar_pendiente()

    assert reclamada == (encolada.id, DESDE, HASTA)
    assert repo.sincronizaciones[encolada.id].estado == "en_curso"


def test_reclamar_sin_pendientes_devuelve_none():
    repo = FakeIngestaRepository()

    assert repo.reclamar_pendiente() is None


def test_reclamar_toma_como_mucho_una():
    repo = FakeIngestaRepository()
    repo.encolar(DESDE, HASTA)

    primera = repo.reclamar_pendiente()
    segunda = repo.reclamar_pendiente()

    assert primera is not None
    assert segunda is None


def test_el_worker_ejecuta_la_sincronizacion_pendiente():
    repo = FakeIngestaRepository()
    encolada = repo.encolar(DESDE, HASTA)
    servicio = IngestaService(FakeFuente([]), repo)

    ejecutada = ejecutar_pendiente(repo=repo, servicio=servicio)

    assert ejecutada is True
    assert repo.sincronizaciones[encolada.id].estado == "ok"


def test_el_worker_no_hace_nada_sin_pendientes():
    repo = FakeIngestaRepository()
    servicio = IngestaService(FakeFuente([]), repo)

    ejecutada = ejecutar_pendiente(repo=repo, servicio=servicio)

    assert ejecutada is False
    assert repo.sincronizaciones == {}


def test_el_servicio_rechaza_la_ventana_invertida():
    repo = FakeIngestaRepository()
    servicio = IngestaService(FakeFuente([]), repo)

    try:
        servicio.encolar(HASTA, DESDE)
    except Exception as exc:  # noqa: BLE001 - se verifica el tipo
        assert exc.__class__.__name__ == "ReglaNegocio"
    else:  # pragma: no cover
        raise AssertionError("Debía rechazar la ventana invertida")


def test_el_repositorio_expone_la_sincronizacion_en_curso():
    """La restricción de una sola sincronización en curso sigue vigente."""
    repo = FakeIngestaRepository()

    try:
        repo.iniciar(DESDE, HASTA)
        repo.iniciar(DESDE, HASTA)
    except SincronizacionEnCurso:
        pass
    else:  # pragma: no cover
        raise AssertionError("Debía rechazar la segunda sincronización en curso")
