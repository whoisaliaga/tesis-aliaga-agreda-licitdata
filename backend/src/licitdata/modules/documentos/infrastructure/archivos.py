"""Índice de documentos de SECOP Archivos (multi-dataset por año)."""
import hashlib
import logging
from datetime import datetime

from licitdata.modules.ingesta.domain.evidencia import ConsultaFuente
from licitdata.modules.ingesta.infrastructure.soda import SodaClient

from ..domain.models import DocumentoFuente

logger = logging.getLogger("licitdata.documentos")

FUENTE_ARCHIVOS = "SECOP Archivos"

_RANGOS: list[tuple[int | None, int | None, str]] = [
    (2025, None, "dmgg-8hin"),
    (2024, 2024, "nbae-kzan"),
    (2023, 2023, "3skv-9na7"),
    (2022, 2022, "kgcd-kt7i"),
    (None, 2021, "f8va-cf4m"),
]


def _escapar(valor: str) -> str:
    return "'" + str(valor).replace("'", "''") + "'"


def datasets_para_anio(anio: int | None) -> list[str]:
    if not anio:
        return [dataset for _, _, dataset in _RANGOS]

    resultado: list[str] = []
    for desde, hasta, dataset in _RANGOS:
        if hasta is None and (desde is None or anio >= desde):
            resultado.append(dataset)
        elif desde is None and anio <= (hasta or 0):
            resultado.append(dataset)
        elif desde is not None and hasta is not None and desde <= anio <= hasta:
            resultado.append(dataset)
    if "dmgg-8hin" not in resultado:
        resultado.append("dmgg-8hin")
    return resultado


def _url(valor) -> str | None:
    if isinstance(valor, dict):
        valor = valor.get("url")
    return str(valor).strip() if valor else None


def _fecha(valor) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None


class SecopArchivosClient:
    def __init__(self, soda: SodaClient) -> None:
        self._soda = soda

    def listar(self, portafolio: str, anio: int | None) -> list[DocumentoFuente]:
        return self.listar_con_evidencia(portafolio, anio)[0]

    def listar_con_evidencia(
        self, portafolio: str, anio: int | None
    ) -> tuple[list[DocumentoFuente], list[ConsultaFuente]]:
        vistos: set[str] = set()
        documentos: list[DocumentoFuente] = []
        evidencia: list[ConsultaFuente] = []

        for dataset in datasets_para_anio(anio):
            filas_devueltas = 0
            estado = "ok"
            detalle: str | None = None
            offset = 0
            while True:
                try:
                    filas = self._soda.consultar(
                        dataset,
                        f"proceso={_escapar(portafolio)}",
                        limite=1000,
                        offset=offset,
                    )
                except Exception as exc:  # noqa: BLE001 - se reporta como evidencia
                    estado = "error"
                    detalle = f"{type(exc).__name__}: {exc}"
                    break
                if not filas:
                    break

                filas_devueltas += len(filas)
                for fila in filas:
                    documento = self._mapear(fila)
                    if documento is None or documento.id_documento in vistos:
                        continue
                    vistos.add(documento.id_documento)
                    documentos.append(documento)

                if len(filas) < 1000:
                    break
                offset += 1000

            if estado == "ok" and filas_devueltas == 0:
                detalle = "El conjunto no reporta archivos para este portafolio"

            evidencia.append(
                ConsultaFuente(
                    fuente=FUENTE_ARCHIVOS,
                    dataset=dataset,
                    consulta=f"proceso='{portafolio}'",
                    filas=filas_devueltas,
                    estado=estado,
                    detalle=detalle,
                    actualizado_en=self.actualizado_en(dataset),
                )
            )

        return documentos, evidencia

    def actualizado_en(self, dataset: str) -> datetime | None:
        return self._soda.actualizado_en(dataset)

    def portafolios_de(self, codigos: list[str]) -> dict[str, str]:
        return self._soda.portafolios_de(codigos)

    def listar_varios(
        self, portafolios: list[str], anio: int | None, tamano_lote: int = 40
    ) -> tuple[dict[str, list[DocumentoFuente]], list[ConsultaFuente]]:
        pedidos = [p for p in dict.fromkeys(portafolios) if p]
        resultado: dict[str, list[DocumentoFuente]] = {p: [] for p in pedidos}
        vistos: set[tuple[str, str]] = set()
        evidencia: list[ConsultaFuente] = []

        for dataset in datasets_para_anio(anio):
            filas_devueltas = 0
            estado = "ok"
            detalle: str | None = None

            for inicio in range(0, len(pedidos), tamano_lote):
                lote = pedidos[inicio : inicio + tamano_lote]
                where = "proceso IN (" + ",".join(_escapar(p) for p in lote) + ")"
                offset = 0
                while True:
                    try:
                        filas = self._soda.consultar(
                            dataset, where, limite=5000, offset=offset
                        )
                    except Exception as exc:  # noqa: BLE001 - se reporta como evidencia
                        estado = "error"
                        detalle = f"{type(exc).__name__}: {exc}"
                        logger.warning(
                            "Lote de portafolios falló en %s: %s", dataset, exc
                        )
                        break
                    if not filas:
                        break

                    filas_devueltas += len(filas)
                    for fila in filas:
                        proceso = str(fila.get("proceso") or "").strip()
                        documento = self._mapear(fila)
                        if not proceso or documento is None:
                            continue
                        clave = (proceso, documento.id_documento)
                        if clave in vistos:
                            continue
                        vistos.add(clave)
                        resultado.setdefault(proceso, []).append(documento)

                    if len(filas) < 5000:
                        break
                    offset += 5000

            if estado == "ok" and filas_devueltas == 0:
                detalle = "El conjunto no reporta archivos para estos portafolios"

            evidencia.append(
                ConsultaFuente(
                    fuente=FUENTE_ARCHIVOS,
                    dataset=dataset,
                    consulta=f"proceso IN ({len(pedidos)} portafolios)",
                    filas=filas_devueltas,
                    estado=estado,
                    detalle=detalle,
                    actualizado_en=self.actualizado_en(dataset),
                )
            )

        return resultado, evidencia

    def portafolio_de(self, codigo: str) -> str | None:
        filas = self._soda.consultar(
            "p6dx-8zbt",
            f"id_del_proceso={_escapar(codigo)}",
            select="id_del_portafolio",
            limite=1,
        )
        if not filas:
            return None
        return filas[0].get("id_del_portafolio") or None

    def close(self) -> None:
        self._soda.close()

    @staticmethod
    def _mapear(fila: dict) -> DocumentoFuente | None:
        nombre = (fila.get("nombre_archivo") or "").strip()
        url = _url(fila.get("url_descarga_documento"))
        if not nombre or not url:
            return None

        id_documento = str(fila.get("id_documento") or "").strip()
        if not id_documento:
            # Identificador no criptográfico: solo deduplica URLs del archivo.
            id_documento = hashlib.sha1(  # noqa: S324
                url.encode("utf-8")
            ).hexdigest()[:20]

        tamano = fila.get("tamanno_archivo")
        try:
            tamano_int = int(tamano) if tamano is not None else None
        except (TypeError, ValueError):
            tamano_int = None

        return DocumentoFuente(
            id_documento=id_documento,
            nombre=nombre[:500],
            descripcion=(fila.get("descripci_n") or None),
            extension=(fila.get("extensi_n") or "").lower() or None,
            url=url,
            tamano=tamano_int,
            fecha_carga=_fecha(fila.get("fecha_carga")),
        )
