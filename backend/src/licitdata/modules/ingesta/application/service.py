"""Caso de uso de sincronización de licitaciones."""
import hashlib
import logging
from dataclasses import replace
from datetime import date

from licitdata.modules.identidad.domain.errors import ReglaNegocio
from licitdata.shared.errors import NotFoundError

from ..domain.models import Proceso, ResultadoSincronizacion
from .clasificador import ClasificadorAreas
from .mapper import mapear_proceso, texto_para_areas
from .ports import FuenteProcesos, FuenteProponentes, IngestaRepository

logger = logging.getLogger("licitdata.ingesta")


def _huella(proceso: Proceso) -> str:
    """Huella del contenido de un proceso.

    Sirve para saber si el origen mandó el mismo proceso con otro contenido:
    si la huella no cambió, el proceso ya está guardado y no hace falta
    escribirlo otra vez; si cambió, se vuelve a guardar y gana la última
    versión (la de la fase de abiertos, que trae el estado vigente).
    """
    return hashlib.blake2b(repr(proceso).encode("utf-8"), digest_size=16).hexdigest()


class IngestaService:
    def __init__(
        self,
        fuente: FuenteProcesos,
        repository: IngestaRepository,
        fuente_proponentes: FuenteProponentes | None = None,
        nits_empresa: list[str] | None = None,
        retencion_meses: int = 24,
    ) -> None:
        self._fuente = fuente
        self._repo = repository
        self._proponentes = fuente_proponentes
        self._nits = nits_empresa or []
        self._retencion_meses = retencion_meses

    def iniciar(self, desde: date, hasta: date) -> ResultadoSincronizacion:
        if desde > hasta:
            raise ReglaNegocio("La fecha desde no puede ser posterior a la fecha hasta")
        return self._repo.iniciar(desde, hasta)

    def encolar(self, desde: date, hasta: date) -> ResultadoSincronizacion:
        """Encola la sincronización para que la ejecute un worker.

        La API no ejecuta la ingesta: si la API se reinicia, la sincronización
        sigue en la cola y la toma el worker.
        """
        if desde > hasta:
            raise ReglaNegocio("La fecha desde no puede ser posterior a la fecha hasta")
        return self._repo.encolar(desde, hasta)

    def sincronizar(
        self, desde: date, hasta: date, limite: int | None = None
    ) -> ResultadoSincronizacion:
        iniciada = self.iniciar(desde, hasta)
        return self.ejecutar(iniciada.id, desde, hasta, limite=limite)

    def ejecutar(
        self,
        sync_id: int,
        desde: date,
        hasta: date,
        limite: int | None = None,
    ) -> ResultadoSincronizacion:
        fases = [self._fuente.iterar_actualizados(desde, hasta, limite=limite)]
        if limite is None:
            fases.append(self._fuente.iterar_abiertos())
        return self._correr(sync_id, fases, retener=True)

    def rellenar(
        self, desde: date, hasta: date, limite: int | None = None
    ) -> ResultadoSincronizacion:
        """Backfill por fecha de publicación; no aplica retención."""
        iniciada = self.iniciar(desde, hasta)
        fases = [self._fuente.iterar(desde, hasta, limite=limite)]
        return self._correr(iniciada.id, fases, retener=False)

    def _correr(
        self,
        sync_id: int,
        fases,
        *,
        retener: bool,
    ) -> ResultadoSincronizacion:
        leidas = insertadas = actualizadas = errores = 0
        # Un proceso puede venir en varias fases (los actualizados en la
        # ventana también están entre los abiertos): se procesa una sola vez
        # si su contenido no cambió. La huella guarda el contenido con el que
        # se guardó por última vez, así que si el origen manda otra versión
        # del mismo proceso (la fase de abiertos trae el estado vigente) se
        # vuelve a guardar y gana la última, como antes de la deduplicación.
        vistos: dict[str, str] = {}
        try:
            departamentos = self._repo.cargar_departamentos()
            clasificador = ClasificadorAreas(self._repo.cargar_areas())

            for fase in fases:
                for pagina in fase:
                    procesos, errores_pagina = self._procesar_pagina(
                        pagina, departamentos, clasificador
                    )
                    errores += errores_pagina
                    nuevos = []
                    for proceso in procesos:
                        huella = _huella(proceso)
                        if vistos.get(proceso.codigo_externo) == huella:
                            continue
                        vistos[proceso.codigo_externo] = huella
                        nuevos.append(proceso)
                    leidas += len(pagina) - (len(procesos) - len(nuevos))
                    if not nuevos:
                        continue
                    creadas, actuales = self._repo.upsert(nuevos)
                    insertadas += creadas
                    actualizadas += actuales

            participacion = self._marcar_participacion_seguro()
            retenidas = self._retener_seguro() if retener else 0

            logger.info(
                "Sincronización %s: participacion=%s nuevas; retenidas=%s",
                sync_id,
                participacion,
                retenidas,
            )

            self._repo.finalizar(
                sync_id,
                estado="ok",
                leidas=leidas,
                insertadas=insertadas,
                actualizadas=actualizadas,
                errores=errores,
            )
        except Exception as exc:
            logger.exception("Sincronización %s falló", sync_id)
            self._repo.finalizar(
                sync_id,
                estado="error",
                leidas=leidas,
                insertadas=insertadas,
                actualizadas=actualizadas,
                errores=errores,
                mensaje=str(exc)[:2000],
            )
            raise

        resultado = self._repo.obtener(sync_id)
        if resultado is None:
            raise NotFoundError("Sincronización no encontrada")
        return resultado

    def marcar_participacion(self) -> int:
        if self._proponentes is None or not self._nits:
            return 0
        codigos = self._proponentes.codigos_de_empresa(self._nits)
        return self._repo.marcar_participacion(sorted(codigos))

    def retener(self, meses: int | None = None, hard: bool = False) -> int:
        return self._repo.retener_cerradas(meses or self._retencion_meses, hard=hard)

    def historial(self, page: int, page_size: int) -> tuple[list[ResultadoSincronizacion], int]:
        if page < 1 or not 1 <= page_size <= 100:
            raise ReglaNegocio("Paginación inválida")
        return self._repo.listar(offset=(page - 1) * page_size, limit=page_size)

    def cerrar(self) -> None:
        for fuente in (self._fuente, self._proponentes):
            cerrar = getattr(fuente, "close", None) if fuente is not None else None
            if callable(cerrar):
                cerrar()

    # ── Internos ─────────────────────────────────────────────────────────────

    def _procesar_pagina(
        self,
        pagina: list[dict],
        departamentos: dict[str, str],
        clasificador: ClasificadorAreas,
    ) -> tuple[list[Proceso], int]:
        procesos: list[Proceso] = []
        errores = 0
        for fila in pagina:
            try:
                proceso = mapear_proceso(fila, departamentos)
                proceso = replace(
                    proceso,
                    area_codigos=clasificador.clasificar(texto_para_areas(proceso)),
                )
                procesos.append(proceso)
            except Exception:
                errores += 1
                logger.warning("Fila descartada de la sincronización", exc_info=True)
        return procesos, errores

    def _marcar_participacion_seguro(self) -> int:
        try:
            return self.marcar_participacion()
        except Exception:
            logger.exception("No se pudo marcar la participación")
            return 0

    def _retener_seguro(self) -> int:
        if self._retencion_meses <= 0:
            return 0
        try:
            return self.retener()
        except Exception:
            logger.exception("No se pudo aplicar la retención")
            return 0
