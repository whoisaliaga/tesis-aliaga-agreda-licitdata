"""Caso de uso de oferentes."""
import hashlib
from dataclasses import replace

from licitdata.modules.ingesta.domain.catalogos_secop import normalizar
from licitdata.modules.ingesta.domain.evidencia import ConsultaFuente, TrazaRecopilacion
from licitdata.shared.errors import NotFoundError

from ..domain.models import ContextoLicitacion, Oferente
from .ports import FuenteOfertas, OfertasRepository

_BATCH = 100
FUENTE_OFERENTES = "SECOP II - Proponentes"
DATASET_OFERENTES = "hgi6-6wh3"


def normalizar_nit(nit: str | None, nombre: str | None) -> str:
    valor = (nit or "").strip()
    if valor and valor not in {"0", "0000000000"} and normalizar(valor) != "no definido":
        return valor[:20]
    semilla = (nombre or "").strip().lower()
    if not semilla:
        return "SIN-NIT"
    return f"UT-{hashlib.sha256(semilla.encode('utf-8')).hexdigest()[:12]}"


class OfertasService:
    def __init__(self, fuente: FuenteOfertas, repository: OfertasRepository) -> None:
        self._fuente = fuente
        self._repo = repository

    def sincronizar_codigos(
        self, codigos: list[str], traza: TrazaRecopilacion | None = None
    ) -> int:
        codigos = sorted({codigo for codigo in codigos if codigo})
        if not codigos:
            return 0

        ids = self._repo.ids_por_codigo(codigos)
        if not ids:
            return 0

        total = 0
        afectadas: list[int] = []
        for inicio in range(0, len(codigos), _BATCH):
            lote = codigos[inicio : inicio + _BATCH]
            consulta = f"id_procedimiento IN ({len(lote)})"
            try:
                por_codigo = self._fuente.por_codigos(lote)
            except Exception as exc:
                if traza is not None:
                    traza.error(FUENTE_OFERENTES, DATASET_OFERENTES, consulta, str(exc))
                raise
            if traza is not None:
                traza.registrar(
                    ConsultaFuente(
                        fuente=FUENTE_OFERENTES,
                        dataset=DATASET_OFERENTES,
                        consulta=consulta,
                        filas=sum(len(filas) for filas in por_codigo.values()),
                        actualizado_en=self._fuente.actualizado_en(DATASET_OFERENTES),
                    )
                )
            for codigo, oferentes in por_codigo.items():
                licitacion_id = ids.get(codigo)
                if licitacion_id is None:
                    continue
                normalizados = [
                    replace(
                        oferente,
                        nit=normalizar_nit(oferente.nit, oferente.nombre),
                    )
                    for oferente in oferentes
                ]
                total += self._repo.upsert(licitacion_id, normalizados)
                afectadas.append(licitacion_id)

        if afectadas:
            self._repo.actualizar_contadores(sorted(set(afectadas)))
        return total

    def sincronizar_licitacion(
        self, codigo: str, traza: TrazaRecopilacion | None = None
    ) -> int:
        contexto = self._contexto(codigo)
        return self.sincronizar_codigos([contexto.codigo], traza)

    def sincronizar_alcance(self) -> int:
        return self.sincronizar_codigos(self._repo.codigos_alcance())

    def listar(self, codigo: str) -> tuple[ContextoLicitacion, list[Oferente]]:
        contexto = self._contexto(codigo)
        return contexto, self._repo.listar(contexto.licitacion_id)

    def cerrar(self) -> None:
        cerrar = getattr(self._fuente, "close", None)
        if callable(cerrar):
            cerrar()

    def _contexto(self, codigo: str) -> ContextoLicitacion:
        contexto = self._repo.contexto(codigo)
        if contexto is None:
            raise NotFoundError("Licitación no encontrada")
        return contexto
