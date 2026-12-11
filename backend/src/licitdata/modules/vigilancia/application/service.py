"""Caso de uso de la vigilancia automática de oportunidades.

El costo está acotado por cuatro puertas, en este orden:

1. Horario laboral: fuera de la ventana no se llama al modelo ni se envía nada.
2. Pre-filtro determinístico: sólo se evalúan las licitaciones abiertas que
   cumplen los criterios y que cambiaron desde el último screening.
3. Score por reglas (``domain/scoring.py``): lo obvio se decide por código;
   solo la zona gris llega al modelo.
4. Tope diario: las llamadas al modelo nunca superan las configuradas. La zona
   gris sin cupo se pospone a la siguiente pasada, sin guardarse.
"""
from __future__ import annotations

import logging
from datetime import UTC, datetime

from ..domain.horario import dentro_de_horario
from ..domain.mensaje import formatear_mensaje
from ..domain.models import (
    Candidato,
    ConfiguracionVigilancia,
    ResultadoEnvios,
    ResultadoScreening,
    ResultadoVigilancia,
)
from ..domain.scoring import ALTA, GRIS, CriteriosScoring, puntuar
from .ports import (
    AnalizadorScreening,
    ClienteTelegram,
    ProveedorCriterios,
    VigilanciaRepository,
)

logger = logging.getLogger("licitdata.vigilancia")

CANAL = "telegram"
TIPO = "screening"
MODELO_REGLAS = "reglas"
_MAX_ERROR = 2000
_LOTE_ENVIOS = 20


class VigilanciaService:
    def __init__(
        self,
        repository: VigilanciaRepository,
        analizador: AnalizadorScreening,
        telegram: ClienteTelegram,
        config: ConfiguracionVigilancia,
        criterios: ProveedorCriterios | None = None,
    ) -> None:
        self._repo = repository
        self._analizador = analizador
        self._telegram = telegram
        self._config = config
        self._criterios = criterios

    def en_horario(self, ahora: datetime) -> bool:
        return dentro_de_horario(
            ahora,
            zona=self._config.zona,
            hora_inicio=self._config.hora_inicio,
            hora_fin=self._config.hora_fin,
            dias=self._config.dias,
        )

    def ejecutar(self, ahora: datetime | None = None) -> ResultadoVigilancia:
        ahora = ahora or datetime.now(UTC)

        if not self._config.enabled:
            return ResultadoVigilancia(omitidos_deshabilitado=True)
        if not self.en_horario(ahora):
            return ResultadoVigilancia(omitidos_horario=True)
        criterios = self._criterios.obtener() if self._criterios else None
        if criterios is None:
            return self._ejecutar_solo_ia()
        return self._ejecutar_por_bandas(criterios)

    def _ejecutar_solo_ia(self) -> ResultadoVigilancia:
        """Modo sin criterios de score: todo candidato pasa por el modelo."""
        if not self._analizador.disponible():
            return ResultadoVigilancia(sin_ia=True)

        cupo = self._cupo()
        if cupo <= 0:
            return ResultadoVigilancia(omitidos_cupo=True)

        candidatos = self._repo.candidatos(
            limite=max(1, min(self._config.lote, cupo)),
            areas=self._config.areas,
            keywords=self._config.keywords,
            monto_minimo=self._config.monto_minimo,
        )

        intentos = evaluados = notificados = errores = 0
        for candidato in candidatos:
            if intentos >= cupo:
                break
            huella = candidato.huella()
            if self._repo.existe_screening(candidato.licitacion_id, huella):
                continue
            intentos += 1
            estado = self._screening_ia(candidato, huella)
            if estado is None:
                errores += 1
                continue
            evaluados += 1
            notificados += estado

        return ResultadoVigilancia(
            candidatos=len(candidatos),
            evaluados=evaluados,
            notificados=notificados,
            errores=errores,
        )

    def _ejecutar_por_bandas(self, criterios: CriteriosScoring) -> ResultadoVigilancia:
        cupo = self._cupo()
        ia_disponible = self._analizador.disponible()
        candidatos = self._repo.candidatos(
            limite=max(1, self._config.lote),
            areas=[],
            keywords=list(criterios.keywords),
            monto_minimo=criterios.monto_minimo or 0.0,
        )

        intentos = evaluados = notificados = errores = reglas = pospuestos = 0
        for candidato in candidatos:
            huella = candidato.huella()
            if self._repo.existe_screening(candidato.licitacion_id, huella):
                continue

            puntaje = puntuar(candidato, criterios)
            if puntaje.banda != GRIS:
                notificar = puntaje.banda == ALTA
                self._repo.guardar_screening(
                    candidato.licitacion_id,
                    huella,
                    ResultadoScreening(
                        interes=puntaje.score,
                        decision="notificar" if notificar else "descartar",
                        motivos=puntaje.motivos,
                        senales=[],
                        modelo=MODELO_REGLAS,
                        tokens_entrada=0,
                        tokens_salida=0,
                        latencia_ms=0,
                    ),
                )
                reglas += 1
                evaluados += 1
                if notificar and self._encolar(candidato):
                    notificados += 1
                continue

            if not ia_disponible or intentos >= cupo:
                pospuestos += 1
                continue
            intentos += 1
            estado = self._screening_ia(candidato, huella)
            if estado is None:
                errores += 1
                continue
            evaluados += 1
            notificados += estado

        return ResultadoVigilancia(
            candidatos=len(candidatos),
            evaluados=evaluados,
            notificados=notificados,
            errores=errores,
            resueltos_reglas=reglas,
            pospuestos_ia=pospuestos,
            sin_ia=not ia_disponible and pospuestos > 0,
            omitidos_cupo=ia_disponible and cupo <= 0 and pospuestos > 0,
        )

    def _cupo(self) -> int:
        return self._config.max_screenings_dia - self._repo.screenings_hoy(
            self._config.zona
        )

    def _encolar(self, candidato: Candidato) -> bool:
        return self._repo.encolar_envio(candidato.licitacion_id, canal=CANAL, tipo=TIPO)

    def _screening_ia(self, candidato: Candidato, huella: str) -> int | None:
        """Llama al modelo. Devuelve 1 si notificó, 0 si no, None si falló."""
        try:
            resultado = self._analizador.puntuar(candidato)
        except Exception as exc:  # noqa: BLE001 - un fallo no corta la pasada
            logger.exception("El screening de %s falló", candidato.codigo)
            self._repo.guardar_error_screening(
                candidato.licitacion_id, huella, str(exc)[:_MAX_ERROR]
            )
            return None

        self._repo.guardar_screening(candidato.licitacion_id, huella, resultado)
        if (
            resultado.decision == "notificar"
            and resultado.interes >= self._config.umbral
            and self._encolar(candidato)
        ):
            return 1
        return 0

    def despachar(self, ahora: datetime | None = None) -> ResultadoEnvios:
        ahora = ahora or datetime.now(UTC)

        if not self._config.enabled or not self._config.telegram_enabled:
            return ResultadoEnvios(omitidos_deshabilitado=True)
        if not self.en_horario(ahora):
            return ResultadoEnvios(omitidos_horario=True)
        if not self._telegram.disponible():
            return ResultadoEnvios(omitidos_deshabilitado=True)

        pendientes = self._repo.envios_pendientes(_LOTE_ENVIOS)
        enviados = 0
        fallidos = 0

        for envio in pendientes:
            mensaje = formatear_mensaje(
                envio, zona=self._config.zona, app_url=self._config.app_url, ahora=ahora
            )
            try:
                self._telegram.enviar(mensaje.texto, mensaje.botones)
            except Exception as exc:  # noqa: BLE001 - un envío no corta la cola
                logger.warning("El envío %s falló: %s", envio.id, exc)
                self._repo.marcar_envio(
                    envio.id,
                    enviado=False,
                    error=str(exc)[:_MAX_ERROR],
                    max_intentos=self._config.telegram_max_intentos,
                )
                fallidos += 1
                continue

            self._repo.marcar_envio(
                envio.id,
                enviado=True,
                error=None,
                max_intentos=self._config.telegram_max_intentos,
            )
            enviados += 1

        return ResultadoEnvios(
            enviados=enviados,
            fallidos=fallidos,
            pendientes=len(pendientes),
        )
