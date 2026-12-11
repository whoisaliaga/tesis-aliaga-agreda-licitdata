"""Métricas de la aplicación para Prometheus.

Cada proceso expone `/metrics` en un puerto propio, sin pasar por la API: el
contrato OpenAPI no cambia y el puerto de métricas no queda publicado.

Dos familias de métricas:

- **Eventos** (contadores e histogramas) los incrementa el código cuando pasa
  algo: un análisis terminado, una llamada a la IA, una extracción.
- **Estado** (gauges) lo lee un colector que consulta PostgreSQL en cada scrape:
  el tamaño de la cola y la antigüedad solo existen en la base.

Regla de cardinalidad: ninguna etiqueta depende de los datos. Nada por usuario,
email, NIT ni código de licitación; las rutas HTTP se agregan por plantilla.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Iterable

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    ProcessCollector,
    start_http_server,
)

logger = logging.getLogger("licitdata.metricas")

REGISTRY = CollectorRegistry(auto_describe=True)

# CPU, memoria y descriptores del propio proceso: la vista por componente que
# antes pedía cAdvisor, sin depender del host.
ProcessCollector(registry=REGISTRY)

# ── HTTP ────────────────────────────────────────────────────────────────────
HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Peticiones HTTP atendidas",
    ["metodo", "ruta", "estado"],
    registry=REGISTRY,
)
HTTP_DURACION = Histogram(
    "http_request_duration_seconds",
    "Duración de la petición HTTP",
    ["metodo", "ruta"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
    registry=REGISTRY,
)
HTTP_EN_CURSO = Gauge(
    "http_requests_in_progress",
    "Peticiones HTTP en curso",
    ["metodo"],
    registry=REGISTRY,
)

# ── Vigilancia ─────────────────────────────────────────────────────────────
VIGILANCIA_DECISIONES = Counter(
    "vigilancia_decisiones_total",
    "Licitaciones evaluadas por la vigilancia según quién decidió",
    ["origen"],  # reglas | ia
    registry=REGISTRY,
)
VIGILANCIA_POSPUESTAS = Counter(
    "vigilancia_pospuestas_total",
    "Licitaciones de zona gris pospuestas por falta de cupo o de IA",
    registry=REGISTRY,
)
VIGILANCIA_ALERTAS = Counter(
    "vigilancia_alertas_total",
    "Alertas de vigilancia por resultado del envío",
    ["resultado"],  # enviada | fallida
    registry=REGISTRY,
)

# ── Análisis ───────────────────────────────────────────────────────────────
ANALISIS_RESULTADOS = Counter(
    "analisis_resultados_total",
    "Análisis terminados por resultado",
    ["resultado"],
    registry=REGISTRY,
)
ANALISIS_DURACION = Histogram(
    "analisis_duracion_segundos",
    "Duración del análisis completo, desde la toma hasta el resultado",
    buckets=(5, 15, 30, 60, 120, 300, 600),
    registry=REGISTRY,
)
ANALISIS_REANUDADOS = Counter(
    "analisis_reanudados_total",
    "Análisis devueltos a la cola al reiniciar el worker",
    registry=REGISTRY,
)
ANALISIS_SIN_IA = Counter(
    "analisis_sin_ia_total",
    "Análisis terminados sin IA por falta de configuración",
    registry=REGISTRY,
)
CUOTA_ANALISIS_RECHAZOS = Counter(
    "analisis_cuota_rechazos_total",
    "Regeneraciones de análisis rechazadas por cuota agotada",
    registry=REGISTRY,
)
CUOTA_ANALISIS_DEGRADADA = Counter(
    "analisis_cuota_degradada_total",
    "Consumos de cuota de análisis con Redis caído (fallo cerrado)",
    registry=REGISTRY,
)

# ── Ingesta ────────────────────────────────────────────────────────────────
SINCRONIZACION_RESULTADOS = Counter(
    "sincronizacion_resultados_total",
    "Sincronizaciones terminadas por resultado",
    ["resultado"],
    registry=REGISTRY,
)
SINCRONIZACION_FILAS = Counter(
    "sincronizacion_filas_total",
    "Filas procesadas por las sincronizaciones",
    ["tipo"],
    registry=REGISTRY,
)
SINCRONIZACION_DURACION = Histogram(
    "sincronizacion_duracion_segundos",
    "Duración de la sincronización",
    buckets=(10, 30, 60, 120, 300, 900, 1800),
    registry=REGISTRY,
)
DATOS_GOV_RESPUESTAS = Counter(
    "datos_gov_respuestas_total",
    "Respuestas del API de datos.gov.co por estado",
    ["estado"],
    registry=REGISTRY,
)

# ── IA ─────────────────────────────────────────────────────────────────────
LLMAPI_TOKENS = Counter(
    "llmapi_tokens_total",
    "Tokens consumidos por el proveedor de IA",
    ["direccion"],
    registry=REGISTRY,
)
LLMAPI_DURACION = Histogram(
    "llmapi_duracion_segundos",
    "Duración de la llamada al proveedor de IA",
    buckets=(2, 5, 15, 30, 60, 120, 180),
    registry=REGISTRY,
)
LLMAPI_RESPUESTAS = Counter(
    "llmapi_respuestas_total",
    "Respuestas del proveedor de IA por estado",
    ["estado"],
    registry=REGISTRY,
)
LLMAPI_REINTENTOS = Counter(
    "llmapi_reintentos_total",
    "Reintentos contra el proveedor de IA",
    ["motivo"],
    registry=REGISTRY,
)

# ── Documentos ─────────────────────────────────────────────────────────────
DOCUMENTOS_EXTRACCION = Counter(
    "documentos_extraccion_total",
    "Extracciones de texto por método",
    ["metodo"],
    registry=REGISTRY,
)
DOCUMENTOS_DURACION = Histogram(
    "documentos_extraccion_duracion_segundos",
    "Duración de la extracción de texto",
    ["metodo"],
    buckets=(1, 5, 15, 30, 60, 180, 600),
    registry=REGISTRY,
)
DOCUMENTOS_DESCARGAS = Counter(
    "documentos_descargas_total",
    "Descargas de documentos al archivo oficial",
    ["resultado"],
    registry=REGISTRY,
)


# Estados posibles de un análisis: se publican siempre, aunque valgan cero, para
# que el panel muestre un número y no "sin datos".
_ESTADOS_ANALISIS = ("pendiente", "recopilando", "analizando", "listo", "sin_ia", "error")


class _ColectorEstado:
    """Lee de PostgreSQL el estado que solo existe en la base.

    Los contadores de eventos no sirven para esto: un contador que sube y baja
    no sirve. La fuente veraz del tamaño de la cola y de la antigüedad es la
    propia tabla, y por eso se consulta en cada scrape.
    """

    def __init__(self, pool_factory) -> None:
        self._pool_factory = pool_factory

    # Las métricas que expone: (nombre, ayuda, tipo, consulta, etiqueta)
    def _consultas(self) -> list[tuple[str, str, str, str, str]]:
        return [
            (
                "analisis_en_cola",
                "Análisis por estado en la cola",
                "gauge",
                "SELECT estado, count(*) FROM analisis_presente GROUP BY estado",
                "estado",
            ),
            (
                "analisis_edad_mas_viejo_segundos",
                "Antigüedad del análisis más viejo que no terminó",
                "gauge",
                "SELECT COALESCE(EXTRACT(EPOCH FROM (now() - min(updated_at))), 0) "
                "FROM analisis_presente WHERE estado IN ('pendiente', 'recopilando', 'analizando')",
                "",
            ),
            (
                "sincronizacion_en_cola",
                "Sincronizaciones esperando ser ejecutadas",
                "gauge",
                "SELECT count(*) FROM sincronizaciones WHERE estado = 'pendiente'",
                "",
            ),
            (
                "sincronizacion_ultima_ok_edad_segundos",
                "Antigüedad de la última sincronización correcta",
                "gauge",
                "SELECT COALESCE(EXTRACT(EPOCH FROM (now() - max(fin))), 0) "
                "FROM sincronizaciones WHERE estado = 'ok'",
                "",
            ),
        ]

    def collect(self) -> Iterable:
        from prometheus_client.core import GaugeMetricFamily

        for nombre, ayuda, _tipo, consulta, etiqueta in self._consultas():
            familia = GaugeMetricFamily(nombre, ayuda, labels=[etiqueta] if etiqueta else None)
            try:
                with self._pool_factory().connection() as conn:
                    filas = conn.execute(consulta).fetchall()
                if nombre == "analisis_en_cola":
                    conteo = {str(fila[0]): float(fila[1]) for fila in filas}
                    for estado in _ESTADOS_ANALISIS:
                        familia.add_metric([estado], conteo.get(estado, 0.0))
                else:
                    for fila in filas:
                        if etiqueta:
                            familia.add_metric([str(fila[0])], float(fila[1]))
                        else:
                            familia.add_metric([], float(fila[0]))
            except Exception:
                # La base puede estar caída o devolver algo inesperado: el
                # scrape sigue sirviendo el resto de las métricas.
                logger.warning("No se pudo leer el estado para %s", nombre, exc_info=True)
                continue
            yield familia


def registrar_colector_estado(pool_factory) -> None:
    """Registra el colector de estado. Idempotente."""
    global _COLECTOR_REGISTRADO
    if _COLECTOR_REGISTRADO:
        return
    REGISTRY.register(_ColectorEstado(pool_factory))
    _COLECTOR_REGISTRADO = True


_COLECTOR_REGISTRADO = False


_SERVIDOR_INICIADO = False


def iniciar_servidor_métricas(puerto: int, pool_factory=None) -> None:
    """Levanta el servidor de métricas del proceso.

    El puerto es interno: no se publica y no forma parte de la API pública.
    Solo se levanta una vez por proceso.

    El colector de estado (colas y antigüedades) se registra solo en el proceso
    que recibe `pool_factory`: si lo registraran los tres, la misma serie
    aparecería con tres etiquetas y los paneles la sumarían tres veces.
    """
    global _SERVIDOR_INICIADO
    if _SERVIDOR_INICIADO:
        logger.warning("El servidor de métricas ya está iniciado; se omite")
        return
    if pool_factory is not None:
        registrar_colector_estado(pool_factory)
    start_http_server(puerto, registry=REGISTRY)
    _SERVIDOR_INICIADO = True
    logger.info("Métricas disponibles en el puerto %s", puerto)


class Temporizador:
    """Mide la duración de una operación y la publica al terminar."""

    def __init__(self, histograma: Histogram, etiquetas: dict[str, str] | None = None) -> None:
        self._histograma = histograma
        self._etiquetas = etiquetas or {}
        self._inicio = 0.0

    def __enter__(self) -> Temporizador:
        self._inicio = time.perf_counter()
        return self

    def __exit__(self, *_excepcion) -> None:
        self._histograma.labels(**self._etiquetas).observe(
            time.perf_counter() - self._inicio
        )


def plantilla_ruta(request) -> str:
    """Devuelve la plantilla de la ruta, no la URL real.

    Starlette deja en `scope["route"]` la ruta ya resuelta: `/api/v1/licitaciones/
    {codigo}`. Usar la URL real haría que cada licitación creciera una serie
    nueva en Prometheus.
    """
    ruta = getattr(request.scope.get("route"), "path", None)
    return str(ruta) if ruta else "sin_plantilla"
