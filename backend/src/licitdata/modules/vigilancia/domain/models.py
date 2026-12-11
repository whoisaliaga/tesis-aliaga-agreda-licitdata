"""Modelos del dominio de vigilancia de oportunidades."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Candidato:
    licitacion_id: int
    codigo: str
    nombre: str
    descripcion: str | None
    organismo: str | None
    monto_estimado: Decimal | None
    moneda_iso: str | None
    fecha_cierre: datetime | None
    area_codigos: list[int]
    participamos: bool
    url_proceso: str | None
    updated_at: datetime | None

    def huella(self) -> str:
        """Huella estable de los datos que el screening usa.

        Si cambia cualquier campo relevante (o la fecha de actualización), la
        huella cambia y la licitación vuelve a ser candidata. Así no se paga
        dos veces por el mismo estado del proceso.
        """
        payload = {
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "organismo": self.organismo,
            "monto": str(self.monto_estimado) if self.monto_estimado is not None else None,
            "moneda": self.moneda_iso,
            "cierre": self.fecha_cierre.isoformat() if self.fecha_cierre else None,
            "areas": sorted(self.area_codigos),
            "participamos": self.participamos,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        crudo = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(crudo.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class ResultadoScreening:
    interes: int
    decision: str
    motivos: list[str]
    senales: list[str]
    modelo: str | None
    tokens_entrada: int
    tokens_salida: int
    latencia_ms: int


@dataclass(frozen=True, slots=True)
class EnvioPendiente:
    id: int
    licitacion_id: int
    codigo: str
    nombre: str
    organismo: str | None
    monto_estimado: Decimal | None
    moneda_iso: str | None
    fecha_cierre: datetime | None
    interes: int | None
    motivos: list[str] | None
    url_proceso: str | None
    intentos: int


@dataclass(frozen=True, slots=True)
class ConfiguracionVigilancia:
    enabled: bool
    zona: str
    hora_inicio: int
    hora_fin: int
    dias: set[int]
    max_screenings_dia: int
    lote: int
    areas: list[int]
    keywords: list[str]
    monto_minimo: float
    umbral: int
    telegram_enabled: bool
    telegram_max_intentos: int
    app_url: str = "http://localhost:8183"

    @classmethod
    def from_settings(cls, settings) -> ConfiguracionVigilancia:
        return cls(
            enabled=settings.vigilancia_enabled,
            zona=settings.vigilancia_zona,
            hora_inicio=settings.vigilancia_hora_inicio,
            hora_fin=settings.vigilancia_hora_fin,
            dias=settings.vigilancia_dias_set,
            max_screenings_dia=settings.vigilancia_max_screenings_dia,
            lote=settings.vigilancia_lote,
            areas=settings.vigilancia_areas,
            keywords=settings.vigilancia_keyword_list,
            monto_minimo=settings.vigilancia_monto_minimo,
            umbral=settings.vigilancia_umbral,
            telegram_enabled=settings.telegram_enabled,
            telegram_max_intentos=settings.telegram_max_intentos,
            app_url=settings.app_public_url,
        )


@dataclass(frozen=True, slots=True)
class ResultadoVigilancia:
    candidatos: int = 0
    evaluados: int = 0
    notificados: int = 0
    errores: int = 0
    # Resueltos por reglas (sin IA) y zona gris pospuesta por falta de cupo/IA.
    resueltos_reglas: int = 0
    pospuestos_ia: int = 0
    omitidos_horario: bool = False
    omitidos_cupo: bool = False
    omitidos_deshabilitado: bool = False
    sin_ia: bool = False


@dataclass(frozen=True, slots=True)
class ResultadoEnvios:
    enviados: int = 0
    fallidos: int = 0
    pendientes: int = 0
    omitidos_horario: bool = False
    omitidos_deshabilitado: bool = False
