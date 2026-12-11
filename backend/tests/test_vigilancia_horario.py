"""Ventana de horario laboral para la vigilancia."""
from datetime import UTC, datetime

import pytest

from licitdata.modules.vigilancia.domain.horario import dentro_de_horario


def _bogota(*args) -> datetime:
    # Bogotá es UTC-5: 13:00 UTC == 08:00 local.
    return datetime(*args, tzinfo=UTC)


def test_dentro_de_horario_en_dia_habil():
    # Lunes 2026-11-09 13:00 UTC = 08:00 Bogotá.
    ahora = _bogota(2026, 11, 9, 13, 0)
    assert dentro_de_horario(
        ahora, zona="America/Bogota", hora_inicio=8, hora_fin=18, dias={1, 2, 3, 4, 5}
    )


def test_fuera_del_horario_por_hora():
    # Lunes 2026-11-09 23:30 UTC = 18:30 Bogotá.
    ahora = _bogota(2026, 11, 9, 23, 30)
    assert not dentro_de_horario(
        ahora, zona="America/Bogota", hora_inicio=8, hora_fin=18, dias={1, 2, 3, 4, 5}
    )


def test_fuera_del_horario_por_dia():
    # Sábado 2026-11-14 15:00 UTC = 10:00 Bogotá.
    ahora = _bogota(2026, 11, 14, 15, 0)
    assert not dentro_de_horario(
        ahora, zona="America/Bogota", hora_inicio=8, hora_fin=18, dias={1, 2, 3, 4, 5}
    )


def test_ventana_que_cruza_medianoche():
    # 22:00–06:00. Martes 02:00 local = 07:00 UTC.
    ahora = _bogota(2026, 11, 10, 7, 0)
    assert dentro_de_horario(
        ahora, zona="America/Bogota", hora_inicio=22, hora_fin=6, dias={2}
    )


def test_ventana_vacia_nunca_abre():
    ahora = _bogota(2026, 11, 9, 13, 0)
    assert not dentro_de_horario(
        ahora, zona="America/Bogota", hora_inicio=8, hora_fin=8, dias={1}
    )


def test_exige_datetime_con_zona():
    with pytest.raises(ValueError):
        dentro_de_horario(
            datetime(2026, 11, 9, 13, 0),
            zona="America/Bogota",
            hora_inicio=8,
            hora_fin=18,
            dias={1},
        )
