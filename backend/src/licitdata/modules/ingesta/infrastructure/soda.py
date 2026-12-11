"""Cliente SODA (Socrata) para datos.gov.co."""
import logging
import threading
import time
from collections.abc import Iterator
from datetime import UTC, date, datetime

import httpx

from licitdata.shared.metrics import DATOS_GOV_RESPUESTAS

logger = logging.getLogger("licitdata.ingesta.soda")

_DATASET = "p6dx-8zbt"
_COLUMNA_FECHA = "fecha_de_publicacion_del"
_COLUMNA_ACTUALIZACION = "fecha_de_ultima_publicaci"
_DATASET_PROPONENTES = "hgi6-6wh3"


def _escapar(valor: str) -> str:
    return "'" + valor.replace("'", "''") + "'"


_ESPERA_MAXIMA = 60.0

# Conexiones HTTP compartidas: una por (base, token, timeout). Antes cada
# `SodaClient` abría la suya y el análisis creaba dos por petición sin
# cerrarlas nunca.
_CLIENTES: dict[tuple[str, str, float], httpx.Client] = {}

# El registro es global y lo usan varios hilos (los workers consultan SODA en
# paralelo): sin candado, dos hilos pueden crear dos clientes para la misma
# clave y dejar uno sin cerrar, y `cerrar_clientes()` puede competir con una
# petición en curso.
_CANDADO_CLIENTES = threading.Lock()


def cliente_compartido(
    base_url: str, app_token: str = "", timeout: float = 90.0
) -> httpx.Client:
    """Cliente HTTP del proceso, reutilizado por todos los `SodaClient`."""
    clave = (base_url, app_token, timeout)
    with _CANDADO_CLIENTES:
        cliente = _CLIENTES.get(clave)
        if cliente is None or cliente.is_closed:
            headers = {"X-App-Token": app_token} if app_token else {}
            cliente = httpx.Client(base_url=base_url, headers=headers, timeout=timeout)
            _CLIENTES[clave] = cliente
        return cliente


def cerrar_clientes() -> None:
    """Cierra las conexiones HTTP compartidas (fin de proceso).

    Los `SodaClient` vivos conservan su referencia, pero detectan que el
    cliente quedó cerrado y reopen una conexión válida en la siguiente
    petición.
    """
    with _CANDADO_CLIENTES:
        for cliente in list(_CLIENTES.values()):
            cliente.close()
        _CLIENTES.clear()


class SodaClient:
    def __init__(
        self,
        base_url: str,
        *,
        app_token: str = "",
        page_size: int = 1000,
        timeout: float = 90.0,
        dataset: str = _DATASET,
    ) -> None:
        self._base_url = base_url
        self._app_token = app_token
        self._timeout = timeout
        self._client: httpx.Client | None = None
        self._page_size = page_size
        self._dataset = dataset

    def _conexion(self) -> httpx.Client:
        # La referencia puede apuntar a un cliente ya cerrado (`cerrar_clientes()`
        # cierra todo el registro): un cliente cerrado no se puede reutilizar.
        if self._client is None or self._client.is_closed:
            self._client = cliente_compartido(
                self._base_url, self._app_token, self._timeout
            )
        return self._client

    def _get(self, dataset: str, params: dict, max_retries: int = 4) -> list[dict]:
        demora = 2.0
        for intento in range(max_retries + 1):
            respuesta = self._conexion().get(f"/{dataset}.json", params=params)
            DATOS_GOV_RESPUESTAS.labels(str(respuesta.status_code)).inc()
            if (respuesta.status_code == 429 or respuesta.status_code >= 500) and (
                intento < max_retries
            ):
                retry_after = respuesta.headers.get("Retry-After", "")
                espera = float(retry_after) if retry_after.isdigit() else demora
                # Un Retry-After enorme no debe dejar el worker dormido horas.
                espera = min(espera, _ESPERA_MAXIMA)
                time.sleep(espera)
                demora = min(demora * 2, 60)
                continue
            respuesta.raise_for_status()
            return respuesta.json()
        return []

    def _iterar_where(
        self, where: str, limite: int | None = None
    ) -> Iterator[list[dict]]:
        ultimo_id: str | None = None
        entregadas = 0

        while True:
            filtro = (
                where
                if ultimo_id is None
                else f"({where}) AND :id > {_escapar(ultimo_id)}"
            )
            filas = self._get(
                self._dataset,
                {
                    "$where": filtro,
                    "$limit": self._page_size,
                    "$order": ":id",
                    "$select": "*,:id",
                },
            )
            if not filas:
                return

            if limite is not None:
                restantes = limite - entregadas
                if restantes <= 0:
                    return
                filas = filas[:restantes]

            entregadas += len(filas)
            yield filas

            if limite is not None and entregadas >= limite:
                return
            if len(filas) < self._page_size:
                return
            ultimo_id = filas[-1].get(":id")
            if not ultimo_id:
                return

    def iterar(
        self, desde: date, hasta: date, limite: int | None = None
    ) -> Iterator[list[dict]]:
        """Filas publicadas en el rango (para backfill por fecha de publicación)."""
        where = (
            f"{_COLUMNA_FECHA} between '{desde.isoformat()}T00:00:00' "
            f"and '{hasta.isoformat()}T23:59:59'"
        )
        yield from self._iterar_where(where, limite)

    def iterar_actualizados(
        self, desde: date, hasta: date, limite: int | None = None
    ) -> Iterator[list[dict]]:
        """Filas actualizadas en el rango, sin importar cuándo se publicaron."""
        where = (
            f"{_COLUMNA_ACTUALIZACION} between '{desde.isoformat()}T00:00:00' "
            f"and '{hasta.isoformat()}T23:59:59'"
        )
        yield from self._iterar_where(where, limite)

    def iterar_abiertos(self, limite: int | None = None) -> Iterator[list[dict]]:
        """Barrido de procesos con cierre futuro (refresca estado y fecha de cierre)."""
        hoy = date.today().isoformat()
        where = (
            f"fecha_de_recepcion_de >= '{hoy}T00:00:00' "
            "AND estado_del_procedimiento != 'Cancelado'"
        )
        yield from self._iterar_where(where, limite)

    def codigos_de_empresa(self, nits: list[str]) -> set[str]:
        """Códigos de proceso donde alguno de los NIT aparece como proponente."""
        if not nits:
            return set()
        lista = ",".join(_escapar(nit) for nit in nits)
        filas = self._get(
            _DATASET_PROPONENTES,
            {
                "$where": f"nit_proveedor IN ({lista})",
                "$select": "id_procedimiento",
                "$limit": 50000,
            },
        )
        return {
            fila["id_procedimiento"]
            for fila in filas
            if fila.get("id_procedimiento")
        }

    def portafolios_de(self, codigos: list[str], tamano_lote: int = 40) -> dict[str, str]:
        """Portafolio publicado para cada código de proceso, en lotes."""
        resultado: dict[str, str] = {}
        for inicio in range(0, len(codigos), tamano_lote):
            lote = codigos[inicio : inicio + tamano_lote]
            lista = ",".join(_escapar(codigo) for codigo in lote)
            filas = self._get(
                self._dataset,
                {
                    "$where": f"id_del_proceso IN ({lista})",
                    "$select": "id_del_proceso,id_del_portafolio",
                    "$limit": len(lote) * 2,
                },
            )
            for fila in filas:
                codigo = fila.get("id_del_proceso")
                portafolio = fila.get("id_del_portafolio")
                if codigo and portafolio:
                    resultado[codigo] = portafolio
        return resultado

    def consultar(
        self,
        dataset: str,
        where: str,
        *,
        select: str = "*",
        limite: int = 5000,
        orden: str = ":id",
        offset: int = 0,
        q: str | None = None,
    ) -> list[dict]:
        params = {
            "$where": where,
            "$select": select,
            "$limit": limite,
            "$order": orden,
            "$offset": offset,
        }
        if q:
            params["$q"] = q
        return self._get(dataset, params)

    def actualizado_en(self, dataset: str) -> datetime | None:
        """Última actualización del conjunto, según los metadatos de Socrata.

        Es información de apoyo: si el servicio de metadatos no responde, se
        devuelve ``None`` y la consulta queda sin fecha de actualización.
        """
        raiz = self._base_url.rstrip("/")
        if raiz.endswith("/resource"):
            raiz = raiz[: -len("/resource")]

        try:
            respuesta = self._conexion().get(
                f"{raiz}/api/views/{dataset}.json", timeout=min(self._timeout, 15.0)
            )
            respuesta.raise_for_status()
            datos = respuesta.json()
        except Exception as exc:  # noqa: BLE001 - metadato opcional
            logger.debug("Sin metadatos para %s: %s", dataset, exc)
            return None

        valor = datos.get("rowsUpdatedAt") if isinstance(datos, dict) else None
        if not isinstance(valor, int):
            return None
        return datetime.fromtimestamp(valor, tz=UTC)

    def close(self) -> None:
        """Suelta la conexión compartida; el cliente se cierra al fin del proceso.

        La conexión es compartida con otros `SodaClient` del proceso, así que
        no se puede cerrar aquí sin romper a los demás: la cierra
        `cerrar_clientes()`.
        """
        self._client = None
