"""Ventana de horario laboral para la vigilancia automática.

El analista de IA sólo trabaja dentro de esta ventana: fuera de ella no se
llama al modelo ni se envía nada. La ventana se evalúa en la zona horaria
configurada, nunca en UTC, porque el horario laboral es local.
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo


def dentro_de_horario(
    ahora: datetime,
    *,
    zona: str,
    hora_inicio: int,
    hora_fin: int,
    dias: set[int],
) -> bool:
    """Devuelve True si `ahora` cae dentro de la ventana laboral.

    `dias` usa la numeración ISO (1 = lunes … 7 = domingo). Una ventana con
    `hora_inicio == hora_fin` nunca abre. Si `hora_inicio > hora_fin` la
    ventana cruza la medianoche.
    """
    if ahora.tzinfo is None or ahora.utcoffset() is None:
        raise ValueError("La hora de evaluación debe incluir zona horaria")

    local = ahora.astimezone(ZoneInfo(zona))
    if local.isoweekday() not in dias:
        return False
    if hora_inicio == hora_fin:
        return False
    if hora_inicio < hora_fin:
        return hora_inicio <= local.hour < hora_fin
    return local.hour >= hora_inicio or local.hour < hora_fin
