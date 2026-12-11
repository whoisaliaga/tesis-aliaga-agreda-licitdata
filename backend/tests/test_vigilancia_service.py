"""Caso de uso de la vigilancia: horario, cupo, dedupe y envío."""
from datetime import UTC, datetime

from licitdata.modules.vigilancia.application.service import VigilanciaService
from licitdata.modules.vigilancia.domain.models import (
    ConfiguracionVigilancia,
    EnvioPendiente,
)

from .fakes.vigilancia import (
    FakeAnalizador,
    FakeTelegram,
    FakeVigilanciaRepository,
    candidato,
    screening,
)

# Lunes 2026-11-09 13:00 UTC = 08:00 en Bogotá.
_LUNES_8AM = datetime(2026, 11, 9, 13, 0, tzinfo=UTC)
# Sábado 2026-11-14 15:00 UTC = 10:00 en Bogotá.
_SABADO = datetime(2026, 11, 14, 15, 0, tzinfo=UTC)


def _config(**overrides) -> ConfiguracionVigilancia:
    base = dict(
        enabled=True,
        zona="America/Bogota",
        hora_inicio=8,
        hora_fin=18,
        dias={1, 2, 3, 4, 5},
        max_screenings_dia=20,
        lote=10,
        areas=[],
        keywords=[],
        monto_minimo=0.0,
        umbral=70,
        telegram_enabled=True,
        telegram_max_intentos=3,
        app_url="http://localhost:8183",
    )
    base.update(overrides)
    return ConfiguracionVigilancia(**base)


def _servicio(config=None, *, analizador=None, telegram=None, repo=None):
    repo = repo or FakeVigilanciaRepository()
    analizador = analizador or FakeAnalizador()
    telegram = telegram or FakeTelegram()
    servicio = VigilanciaService(repo, analizador, telegram, config or _config())
    return servicio, repo, analizador, telegram


def test_deshabilitada_no_selecciona_ni_llama_al_modelo():
    servicio, repo, analizador, _ = _servicio(_config(enabled=False))

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.omitidos_deshabilitado
    assert repo.candidatos_llamados == 0
    assert analizador.llamadas == []


def test_fuera_de_horario_no_llama_al_modelo():
    servicio, repo, analizador, _ = _servicio()
    repo.candidatos_lista = [candidato()]

    resultado = servicio.ejecutar(_SABADO)

    assert resultado.omitidos_horario
    assert repo.candidatos_llamados == 0
    assert analizador.llamadas == []


def test_sin_ia_configurada_no_gasta_ni_selecciona():
    analizador = FakeAnalizador()
    analizador.disponible = lambda: False
    servicio, repo, _, _ = _servicio(analizador=analizador)

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.sin_ia
    assert repo.candidatos_llamados == 0


def test_cupo_agotado_omite_la_pasada():
    servicio, repo, analizador, _ = _servicio(_config(max_screenings_dia=3))
    repo.hoy = 3
    repo.candidatos_lista = [candidato()]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.omitidos_cupo
    assert analizador.llamadas == []


def test_notifica_cuando_supera_el_umbral():
    servicio, repo, analizador, _ = _servicio()
    repo.candidatos_lista = [candidato("L-1", licitacion_id=1)]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.evaluados == 1
    assert resultado.notificados == 1
    assert analizador.llamadas == ["L-1"]
    assert (1, "telegram", "screening") in repo.encolados
    assert repo.guardados


def test_no_notifica_si_la_decision_es_descartar():
    analizador = FakeAnalizador(screening(interes=95, decision="descartar"))
    servicio, repo, _, _ = _servicio(analizador=analizador)
    repo.candidatos_lista = [candidato()]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.evaluados == 1
    assert resultado.notificados == 0
    assert repo.encolados == set()


def test_no_notifica_si_queda_bajo_el_umbral():
    analizador = FakeAnalizador(screening(interes=40, decision="notificar"))
    servicio, repo, _, _ = _servicio(analizador=analizador)
    repo.candidatos_lista = [candidato()]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.notificados == 0
    assert repo.encolados == set()


def test_omite_licitacion_ya_evaluada_con_la_misma_huella():
    servicio, repo, analizador, _ = _servicio()
    licitacion = candidato("L-1", licitacion_id=1)
    repo.candidatos_lista = [licitacion]
    repo.screenings.add((1, licitacion.huella()))

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.evaluados == 0
    assert analizador.llamadas == []


def test_el_tope_diario_limita_las_llamadas():
    servicio, repo, analizador, _ = _servicio(_config(max_screenings_dia=1))
    repo.candidatos_lista = [
        candidato("L-1", licitacion_id=1),
        candidato("L-2", licitacion_id=2),
        candidato("L-3", licitacion_id=3),
    ]

    servicio.ejecutar(_LUNES_8AM)

    assert analizador.llamadas == ["L-1"]


def test_un_error_de_screening_no_corta_la_pasada():
    class AnalizadorQueFalla(FakeAnalizador):
        def puntuar(self, candidato):
            self.llamadas.append(candidato.codigo)
            if candidato.codigo == "L-1":
                raise RuntimeError("proveedor caído")
            return screening(interes=90)

    analizador = AnalizadorQueFalla()
    servicio, repo, _, _ = _servicio(analizador=analizador)
    repo.candidatos_lista = [
        candidato("L-1", licitacion_id=1),
        candidato("L-2", licitacion_id=2),
    ]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.errores == 1
    assert resultado.evaluados == 1
    assert analizador.llamadas == ["L-1", "L-2"]


def _envio(id_: int = 1) -> EnvioPendiente:
    return EnvioPendiente(
        id=id_,
        licitacion_id=1,
        codigo="L-1",
        nombre="<Proceso> & prueba",
        organismo="Entidad",
        monto_estimado=None,
        moneda_iso=None,
        fecha_cierre=None,
        interes=88,
        motivos=["Motivo <uno>"],
        url_proceso="https://licitdata.test/L-1",
        intentos=0,
    )


def test_despachar_envia_los_pendientes_y_escapa_html():
    servicio, repo, _, telegram = _servicio()
    repo.pendientes = [_envio()]

    resultado = servicio.despachar(_LUNES_8AM)

    assert resultado.enviados == 1
    assert "&lt;Proceso&gt; &amp; prueba" in telegram.mensajes[0]
    assert repo.marcados == [(1, True, None)]


def test_despachar_fuera_de_horario_no_envia():
    servicio, repo, _, telegram = _servicio()
    repo.pendientes = [_envio()]

    resultado = servicio.despachar(_SABADO)

    assert resultado.omitidos_horario
    assert telegram.mensajes == []


def test_despachar_telegram_deshabilitado_no_envia():
    servicio, repo, _, telegram = _servicio(_config(telegram_enabled=False))
    repo.pendientes = [_envio()]

    resultado = servicio.despachar(_LUNES_8AM)

    assert resultado.omitidos_deshabilitado
    assert telegram.mensajes == []


def test_un_envio_fallido_no_corta_la_cola():
    telegram = FakeTelegram(error=RuntimeError("caído"))
    servicio, repo, _, _ = _servicio(telegram=telegram)
    repo.pendientes = [_envio(1), _envio(2)]

    resultado = servicio.despachar(_LUNES_8AM)

    assert resultado.fallidos == 2
    assert len(repo.marcados) == 2
    assert all(marcado[1] is False for marcado in repo.marcados)


# --- Ruteo por bandas: el código decide lo obvio, la IA solo la zona gris ---

from decimal import Decimal  # noqa: E402

from licitdata.modules.vigilancia.domain.scoring import CriteriosScoring  # noqa: E402


class _Criterios:
    def __init__(self, criterios: CriteriosScoring) -> None:
        self._criterios = criterios

    def obtener(self) -> CriteriosScoring:
        return self._criterios


_CRITERIOS = CriteriosScoring(
    keywords={"ciberseguridad": 60, "mesa de servicio": 30},
    exclusiones=["obra civil"],
    entidades=["ministerio"],
    monto_minimo=100_000,
    banda_baja=30,
    banda_alta=80,
)


def _servicio_bandas(config=None, *, analizador=None):
    repo = FakeVigilanciaRepository()
    analizador = analizador or FakeAnalizador()
    servicio = VigilanciaService(
        repo, analizador, FakeTelegram(), config or _config(), _Criterios(_CRITERIOS)
    )
    return servicio, repo, analizador


def _alta(codigo="A", licitacion_id=1):
    return candidato(
        codigo,
        licitacion_id=licitacion_id,
        nombre="Ciberseguridad gestionada",
        organismo="Ministerio TIC",
        monto=Decimal("900000"),
    )


def _gris(codigo="G", licitacion_id=2):
    return candidato(
        codigo,
        licitacion_id=licitacion_id,
        nombre="Mesa de servicio",
        descripcion=None,
        monto=Decimal("900000"),
    )


def _baja(codigo="B", licitacion_id=3):
    return candidato(
        codigo, licitacion_id=licitacion_id, nombre="Sillas", descripcion=None, monto=None
    )


def test_banda_alta_notifica_sin_llamar_a_la_ia():
    servicio, repo, analizador = _servicio_bandas()
    repo.candidatos_lista = [_alta()]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert analizador.llamadas == []
    assert resultado.resueltos_reglas == 1
    assert resultado.notificados == 1
    assert (1, "telegram", "screening") in repo.encolados
    guardado = repo.guardados[0][2]
    assert guardado.modelo == "reglas"
    assert guardado.decision == "notificar"
    assert guardado.tokens_entrada == 0


def test_banda_baja_y_exclusion_se_descartan_sin_ia():
    servicio, repo, analizador = _servicio_bandas()
    excluida = candidato("X", licitacion_id=4, nombre="Obra civil y ciberseguridad")
    repo.candidatos_lista = [_baja(), excluida]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert analizador.llamadas == []
    assert resultado.resueltos_reglas == 2
    assert resultado.notificados == 0
    assert repo.encolados == set()
    assert all(g[2].decision == "descartar" for g in repo.guardados)


def test_solo_la_zona_gris_llega_a_la_ia():
    servicio, repo, analizador = _servicio_bandas()
    repo.candidatos_lista = [_alta(), _gris(), _baja()]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert analizador.llamadas == ["G"]
    assert resultado.resueltos_reglas == 2
    assert resultado.evaluados == 3


def test_zona_gris_sin_cupo_se_pospone_y_las_reglas_siguen():
    servicio, repo, analizador = _servicio_bandas(_config(max_screenings_dia=1))
    repo.hoy = 1
    repo.candidatos_lista = [_alta(), _gris()]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert analizador.llamadas == []
    assert resultado.resueltos_reglas == 1
    assert resultado.pospuestos_ia == 1
    assert resultado.omitidos_cupo
    # La gris no se guarda: vuelve a ser candidata en la próxima pasada.
    assert [g[0] for g in repo.guardados] == [1]


def test_zona_gris_respeta_el_tope_diario():
    servicio, repo, analizador = _servicio_bandas(_config(max_screenings_dia=1))
    repo.candidatos_lista = [_gris("G1", 2), _gris("G2", 5)]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert analizador.llamadas == ["G1"]
    assert resultado.pospuestos_ia == 1


def test_sin_ia_las_reglas_resuelven_y_la_gris_se_pospone():
    analizador = FakeAnalizador()
    analizador.disponible = lambda: False
    servicio, repo, _ = _servicio_bandas(analizador=analizador)
    repo.candidatos_lista = [_alta(), _gris()]

    resultado = servicio.ejecutar(_LUNES_8AM)

    assert resultado.resueltos_reglas == 1
    assert resultado.pospuestos_ia == 1
    assert resultado.sin_ia


def test_bandas_respeta_el_horario():
    servicio, repo, analizador = _servicio_bandas()
    repo.candidatos_lista = [_alta()]

    resultado = servicio.ejecutar(_SABADO)

    assert resultado.omitidos_horario
    assert repo.candidatos_llamados == 0
