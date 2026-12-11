"""Dobles de prueba de oferentes."""
from datetime import UTC, datetime

from licitdata.modules.ofertas.domain.models import (
    ContextoLicitacion,
    Oferente,
    OferenteFuente,
)


def oferente(nit: str = "900123", nombre: str = "PROVEEDOR UNO") -> OferenteFuente:
    return OferenteFuente(
        codigo_proceso="TEST-001",
        nit=nit,
        nombre=nombre,
        codigo_proveedor="7001",
        fecha_publicacion=datetime(2026, 1, 1, tzinfo=UTC),
    )


class FakeFuenteOfertas:
    def __init__(self, datos=None) -> None:
        self.datos = datos or {"TEST-001": [oferente()]}
        self.llamadas: list[list[str]] = []
        self.cerrada = False

    def por_codigos(self, codigos):
        self.llamadas.append(list(codigos))
        return {codigo: self.datos.get(codigo, []) for codigo in codigos}

    def actualizado_en(self, dataset: str):
        return datetime(2026, 10, 25, 8, 44, tzinfo=UTC)

    def close(self) -> None:
        self.cerrada = True


class FakeOfertasRepository:
    def __init__(self) -> None:
        self.ids = {"TEST-001": 1}
        self.ofertas: dict[int, dict[str, Oferente]] = {}
        self.contadores: dict[int, int] = {}
        self.alcance = ["TEST-001"]

    def ids_por_codigo(self, codigos):
        return {codigo: self.ids[codigo] for codigo in codigos if codigo in self.ids}

    def contexto(self, codigo):
        if codigo not in self.ids:
            return None
        return ContextoLicitacion(licitacion_id=self.ids[codigo], codigo=codigo)

    def upsert(self, licitacion_id, oferentes):
        actuales = self.ofertas.setdefault(licitacion_id, {})
        for indice, fuente in enumerate(oferentes, start=1):
            actuales[fuente.nit] = Oferente(
                id=indice,
                licitacion_id=licitacion_id,
                nit=fuente.nit,
                nombre=fuente.nombre,
                codigo_proveedor=fuente.codigo_proveedor,
                fecha_publicacion=fuente.fecha_publicacion,
            )
        return len(oferentes)

    def listar(self, licitacion_id):
        return list(self.ofertas.get(licitacion_id, {}).values())

    def actualizar_contadores(self, licitacion_ids):
        for licitacion_id in licitacion_ids:
            self.contadores[licitacion_id] = len(self.ofertas.get(licitacion_id, {}))

    def codigos_alcance(self):
        return list(self.alcance)
