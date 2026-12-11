"""Fuente de oferentes (hgi6-6wh3)."""
from datetime import datetime

from licitdata.modules.ingesta.application.mapper import parsear_fecha
from licitdata.modules.ingesta.infrastructure.soda import SodaClient

from ..domain.models import OferenteFuente

_DATASET = "hgi6-6wh3"
_BATCH = 100


def _escapar(valor: str) -> str:
    return "'" + str(valor).replace("'", "''") + "'"


class SodaOfertas:
    def __init__(self, soda: SodaClient) -> None:
        self._soda = soda

    def por_codigos(self, codigos: list[str]) -> dict[str, list[OferenteFuente]]:
        resultado: dict[str, list[OferenteFuente]] = {}

        for inicio in range(0, len(codigos), _BATCH):
            lote = codigos[inicio : inicio + _BATCH]
            lista = ",".join(_escapar(codigo) for codigo in lote)
            filas = self._soda.consultar(
                _DATASET,
                f"id_procedimiento IN ({lista})",
                select=(
                    "id_procedimiento,nit_proveedor,proveedor,"
                    "codigo_proveedor,fecha_publicaci_n"
                ),
                limite=10000,
            )
            for fila in filas:
                codigo = fila.get("id_procedimiento")
                if not codigo:
                    continue
                resultado.setdefault(codigo, []).append(
                    OferenteFuente(
                        codigo_proceso=codigo,
                        nit=(fila.get("nit_proveedor") or "").strip(),
                        nombre=(fila.get("proveedor") or None),
                        codigo_proveedor=(fila.get("codigo_proveedor") or None),
                        fecha_publicacion=parsear_fecha(fila.get("fecha_publicaci_n")),
                    )
                )

        return resultado

    def actualizado_en(self, dataset: str) -> datetime | None:
        return self._soda.actualizado_en(dataset)

    def close(self) -> None:
        self._soda.close()
