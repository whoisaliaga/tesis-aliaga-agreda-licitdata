"""Evidencia auditable de las consultas realizadas a fuentes oficiales.

Cada recopilación de insumos registra qué conjunto de datos se consultó, con qué
filtro, cuántas filas devolvió y cuándo se actualizó ese conjunto. La evidencia se
persiste junto al contexto del análisis para que la interfaz pueda mostrar al
usuario que la ausencia de documentos u oferentes no es un fallo técnico.
"""
from dataclasses import dataclass, field
from datetime import UTC, datetime

ESTADO_OK = "ok"
ESTADO_ERROR = "error"


@dataclass(frozen=True, slots=True)
class ConsultaFuente:
    """Resultado de una consulta a un conjunto de datos oficial."""

    fuente: str
    dataset: str
    consulta: str
    filas: int
    estado: str = ESTADO_OK
    detalle: str | None = None
    consultado_en: datetime = field(default_factory=lambda: datetime.now(UTC))
    actualizado_en: datetime | None = None

    def como_dict(self) -> dict:
        return {
            "fuente": self.fuente,
            "dataset": self.dataset,
            "consulta": self.consulta,
            "filas": self.filas,
            "estado": self.estado,
            "detalle": self.detalle,
            "consultadoEn": self.consultado_en.isoformat(),
            "datasetActualizadoEn": (
                self.actualizado_en.isoformat() if self.actualizado_en else None
            ),
        }


class TrazaRecopilacion:
    """Acumula las consultas de una ejecución de análisis."""

    def __init__(self) -> None:
        self._items: list[ConsultaFuente] = []

    def registrar(self, consulta: ConsultaFuente) -> None:
        self._items.append(consulta)

    def error(
        self,
        fuente: str,
        dataset: str,
        consulta: str,
        detalle: str,
    ) -> None:
        self.registrar(
            ConsultaFuente(
                fuente=fuente,
                dataset=dataset,
                consulta=consulta,
                filas=0,
                estado=ESTADO_ERROR,
                detalle=detalle[:500],
            )
        )

    @property
    def items(self) -> tuple[ConsultaFuente, ...]:
        return tuple(self._items)

    def __len__(self) -> int:
        return len(self._items)

    def como_dict(self) -> list[dict]:
        return [item.como_dict() for item in self._items]
