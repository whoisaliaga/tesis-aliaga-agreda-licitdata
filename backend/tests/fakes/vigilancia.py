"""Dobles de prueba de la vigilancia de oportunidades."""
from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from licitdata.modules.vigilancia.domain.models import (
    Candidato,
    EnvioPendiente,
    ResultadoScreening,
)


def candidato(
    codigo: str = "L-1",
    *,
    licitacion_id: int = 1,
    monto: Decimal | None = Decimal("1000000"),
    nombre: str | None = None,
    descripcion: str | None = "Servicios de TI",
    organismo: str | None = "Entidad de prueba",
    areas: list[int] | None = None,
) -> Candidato:
    return Candidato(
        licitacion_id=licitacion_id,
        codigo=codigo,
        nombre=nombre or f"Proceso {codigo}",
        descripcion=descripcion,
        organismo=organismo,
        monto_estimado=monto,
        moneda_iso="COP",
        fecha_cierre=datetime(2026, 11, 20, 5, 0, tzinfo=UTC),
        area_codigos=[2] if areas is None else areas,
        participamos=False,
        url_proceso=f"https://licitdata.test/{codigo}",
        updated_at=datetime(2026, 11, 10, 12, 0, tzinfo=UTC),
    )


def screening(interes: int = 85, decision: str = "notificar") -> ResultadoScreening:
    return ResultadoScreening(
        interes=interes,
        decision=decision,
        motivos=["Encaja con servicios de TI", "Monto relevante"],
        senales=["Entidad recurrente"],
        modelo="deepseek-v4.1-flash-1017",
        tokens_entrada=500,
        tokens_salida=80,
        latencia_ms=1200,
    )


class FakeVigilanciaRepository:
    def __init__(self) -> None:
        self.candidatos_lista: list[Candidato] = []
        self.screenings: set[tuple[int, str]] = set()
        self.hoy = 0
        self.guardados: list[tuple] = []
        self.errores: list[tuple] = []
        self.encolados: set[tuple] = set()
        self.pendientes: list[EnvioPendiente] = []
        self.marcados: list[tuple] = []
        self.candidatos_llamados = 0

    def candidatos(self, *, limite, areas, keywords, monto_minimo):
        self.candidatos_llamados += 1
        return self.candidatos_lista[:limite]

    def existe_screening(self, licitacion_id, input_hash):
        return (licitacion_id, input_hash) in self.screenings

    def screenings_hoy(self, zona):
        return self.hoy

    def guardar_screening(self, licitacion_id, input_hash, resultado):
        self.guardados.append((licitacion_id, input_hash, resultado))
        return len(self.guardados)

    def guardar_error_screening(self, licitacion_id, input_hash, error):
        self.errores.append((licitacion_id, input_hash, error))
        return len(self.errores)

    def encolar_envio(self, licitacion_id, *, canal, tipo):
        clave = (licitacion_id, canal, tipo)
        if clave in self.encolados:
            return False
        self.encolados.add(clave)
        return True

    def envios_pendientes(self, limite):
        return self.pendientes[:limite]

    def marcar_envio(self, envio_id, *, enviado, error, max_intentos):
        self.marcados.append((envio_id, enviado, error))


class FakeAnalizador:
    def __init__(self, resultado=None, error: Exception | None = None) -> None:
        self.resultado = resultado or screening()
        self.error = error
        self.llamadas: list[str] = []

    def disponible(self) -> bool:
        return True

    def puntuar(self, candidato):
        self.llamadas.append(candidato.codigo)
        if self.error is not None:
            raise self.error
        return self.resultado


class FakeTelegram:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.mensajes: list[str] = []
        self.botones: list[tuple] = []

    def disponible(self) -> bool:
        return True

    def enviar(self, mensaje: str, botones: tuple = ()) -> None:
        if self.error is not None:
            raise self.error
        self.botones.append(botones)
        self.mensajes.append(mensaje)
