"""Genera los paneles de Grafana de LicitData.

El JSON resultante se versiona en `observability/grafana/dashboards/`. El
script es la fuente: si se cambia, hay que regenerar y commitear el JSON.

    python scripts/generar_paneles.py

La salida es determinista: no lleva marcas de tiempo, para que se pueda
comparar con `git diff` y verificar que el JSON versionado está al día.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESTINO = ROOT / "observability" / "grafana" / "dashboards"

FUENTE = {"type": "prometheus", "uid": "prometheus"}
VERSION_ESQUEMA = 39


def panel(
    titulo: str,
    tipo: str,
    expr: str,
    *,
    leyenda: str = "",
    unidad: str = "short",
    descripcion: str = "",
    x: int = 0,
    y: int = 0,
    w: int = 12,
    h: int = 8,
    decimals: int | None = None,
    objetivos: list[tuple[str, str]] | None = None,
) -> dict:
    """Construye un panel de Grafana con la fuente de datos del stack.

    `objetivos` permite varias consultas en el mismo panel, cada una con su
    refId y su leyenda.
    """
    if objetivos:
        consultas = [
            {"expr": e, "legendFormat": l, "refId": chr(ord("A") + i), "datasource": FUENTE}
            for i, (e, l) in enumerate(objetivos)
        ]
    else:
        consultas = [
            {"expr": expr, "legendFormat": leyenda, "refId": "A", "datasource": FUENTE}
        ]
    if tipo in {"stat", "gauge"}:
        return {
            "type": tipo,
            "title": titulo,
            "description": descripcion,
            "datasource": FUENTE,
            "gridPos": {"h": h, "w": w, "x": x, "y": y},
            "targets": consultas,
            "fieldConfig": {
                "defaults": {
                    "unit": unidad,
                    "decimals": decimals,
                    "color": {"mode": "thresholds"},
                    "thresholds": {
                        "mode": "absolute",
                        "steps": [{"color": "text", "value": None}],
                    },
                },
                "overrides": [],
            },
            "options": {
                "colorMode": "value",
                "graphMode": "area",
                "textMode": "auto",
                "reduceOptions": {
                    "calcs": ["lastNotNull"],
                    "fields": "",
                    "values": False,
                },
            },
        }
    return {
        "type": tipo,
        "title": titulo,
        "description": descripcion,
        "datasource": FUENTE,
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "targets": consultas,
        "fieldConfig": {
            "defaults": {"unit": unidad, "decimals": decimals},
            "overrides": [],
        },
        "options": {
            "legend": {"displayMode": "list", "placement": "bottom", "calcs": ["mean", "max"]},
            "tooltip": {"mode": "multi", "sort": "desc"},
        },
    }


def tabla(
    titulo: str,
    expr: str,
    *,
    leyenda: str = "{{{{etiqueta}}}}",
    descripcion: str = "",
    x: int = 0,
    y: int = 0,
    w: int = 12,
    h: int = 8,
) -> dict:
    return {
        "type": "table",
        "title": titulo,
        "description": descripcion,
        "datasource": FUENTE,
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "targets": [
            {"expr": expr, "legendFormat": leyenda, "refId": "A", "datasource": FUENTE,
             "format": "table", "instant": True}
        ],
        "fieldConfig": {"defaults": {}, "overrides": []},
        "options": {"showHeader": True},
    }


def tablero(uid: str, titulo: str, descripcion: str, paneles: list[dict]) -> dict:
    return {
        "uid": uid,
        "title": titulo,
        "description": descripcion,
        "tags": ["licitdata"],
        "timezone": "browser",
        "editable": True,
        "schemaVersion": VERSION_ESQUEMA,
        "version": 1,
        "refresh": "30s",
        "time": {"from": "now-6h", "to": "now"},
        "templating": {"list": []},
        "annotations": {"list": []},
        "panels": paneles,
    }


def api() -> dict:
    return tablero(
        "licitdata-api",
        "LicitData · API",
        "Tráfico, errores y latencia de la API. Las rutas van por plantilla: "
        "una serie por ruta, no una por petición.",
        [
            panel(
                "Peticiones por segundo",
                "stat",
                "http:peticiones_por_segundo",
                unidad="reqps",
                descripcion="Tráfico medio de los últimos 5 minutos.",
                x=0, y=0, w=6, h=5, decimals=2,
            ),
            panel(
                "Tasa de error (5 m)",
                "stat",
                "http:tasa_errores_5m",
                unidad="percentunit",
                descripcion="Respuestas 5xx sobre el total.",
                x=6, y=0, w=6, h=5, decimals=2,
            ),
            panel(
                "Latencia p95 (5 m)",
                "stat",
                "http:latencia_p95_5m",
                unidad="s",
                x=12, y=0, w=6, h=5, decimals=3,
            ),
            panel(
                "Peticiones en curso",
                "stat",
                "http:peticiones_en_curso",
                x=18, y=0, w=6, h=5,
            ),
            panel(
                "Peticiones por minuto y ruta",
                "timeseries",
                "sum by (ruta) (rate(http_requests_total[5m])) * 60",
                leyenda="{{ruta}}",
                descripcion="Cada ruta es una serie: la cardinalidad no depende de los datos.",
                x=0, y=5, w=12, h=8,
            ),
            panel(
                "Errores por minuto y estado",
                "timeseries",
                "(sum by (estado) (rate(http_requests_total{estado=~\"5..\"}[5m])) * 60) or vector(0)",
                leyenda="{{estado}}",
                x=12, y=5, w=12, h=8,
            ),
            panel(
                "Latencia por percentil",
                "timeseries",
                "",
                unidad="s",
                # El operador `or` compara ignorando el nombre de la métrica:
                # con una sola consulta solo sobreviviría p50. Cada percentil
                # va en su propio objetivo.
                objetivos=[
                    ("http:latencia_p50_5m", "p50"),
                    ("http:latencia_p95_5m", "p95"),
                    ("http:latencia_p99_5m", "p99"),
                ],
                x=0, y=13, w=12, h=8,
            ),
            panel(
                "Conexiones abiertas a PostgreSQL",
                "timeseries",
                "pg_stat_database_numbackends{datname=\"licitdata\"}",
                leyenda="conexiones",
                x=12, y=13, w=12, h=8,
            ),
        ],
    )


def colas() -> dict:
    return tablero(
        "licitdata-colas",
        "LicitData · Colas y trabajo",
        "Estado de la cola de análisis y de la ingesta. La cola encolada y la "
        "antigüedad de la última sincronización son las dos señales que avisan "
        "de un trabajo detenido.",
        [
            panel(
                "Análisis en cola",
                "stat",
                "analisis:en_cola",
                descripcion="Análisis pendientes, recopilando o analizando.",
                x=0, y=0, w=6, h=5,
            ),
            panel(
                "Antigüedad del análisis más viejo (s)",
                "stat",
                "analisis_edad_mas_viejo_segundos",
                unidad="s",
                descripcion="Si supera los 900 s, el worker está atascado.",
                x=6, y=0, w=6, h=5,
            ),
            panel(
                "Antigüedad de la última sincronización (h)",
                "stat",
                "sincronizacion:antiguedad_horas",
                unidad="h",
                descripcion="La interfaz avisa a partir de 36 h.",
                x=12, y=0, w=6, h=5, decimals=2,
            ),
            panel(
                "Sincronizaciones pendientes",
                "stat",
                "sincronizacion_en_cola",
                x=18, y=0, w=6, h=5,
            ),
            panel(
                "Análisis por estado",
                "timeseries",
                "analisis_en_cola",
                leyenda="{{estado}}",
                x=0, y=5, w=12, h=8,
            ),
            panel(
                "Análisis terminados por minuto y resultado",
                "timeseries",
                "(sum by (resultado) (rate(analisis_resultados_total[5m])) * 60) or vector(0)",
                leyenda="{{resultado}}",
                x=12, y=5, w=12, h=8,
            ),
            panel(
                "Duración del análisis (p50 / p95)",
                "timeseries",
                "",
                unidad="s",
                objetivos=[
                    (
                        "(histogram_quantile(0.50, sum by (le) "
                        "(rate(analisis_duracion_segundos_bucket[5m]))) >= 0) or vector(0)",
                        "p50",
                    ),
                    (
                        "(histogram_quantile(0.95, sum by (le) "
                        "(rate(analisis_duracion_segundos_bucket[5m]))) >= 0) or vector(0)",
                        "p95",
                    ),
                ],
                x=0, y=13, w=12, h=8,
            ),
            panel(
                "Filas procesadas por minuto y tipo",
                "timeseries",
                "(sum by (tipo) (rate(sincronizacion_filas_total[5m])) * 60) or vector(0)",
                leyenda="{{tipo}}",
                x=12, y=13, w=12, h=8,
            ),
            panel(
                "Duración de la sincronización (p95)",
                "timeseries",
                "(histogram_quantile(0.95, sum by (le) (rate(sincronizacion_duracion_segundos_bucket[5m]))) >= 0) or vector(0)",
                leyenda="p95",
                unidad="s",
                x=0, y=21, w=12, h=8,
            ),
            panel(
                "Respuestas de datos.gov.co por estado",
                "timeseries",
                "(sum by (estado) (rate(datos_gov_respuestas_total[5m])) * 60) or vector(0)",
                leyenda="{{estado}}",
                descripcion="Los 429 aparecen aquí antes de frenar la ingesta.",
                x=12, y=21, w=12, h=8,
            ),
        ],
    )


def ia() -> dict:
    return tablero(
        "licitdata-ia",
        "LicitData · IA y documentos",
        "Consumo del proveedor de IA y costo de la extracción de texto. Los "
        "tokens son el costo real; la duración de la extracción separa un PDF "
        "de un OCR.",
        [
            panel(
                "Tokens por minuto",
                "stat",
                "llmapi:tokens_por_minuto",
                x=0, y=0, w=6, h=5, decimals=1,
            ),
            panel(
                "Errores de IA por minuto",
                "stat",
                "llmapi:errores_por_minuto",
                x=6, y=0, w=6, h=5, decimals=2,
            ),
            panel(
                "Reintentos por minuto",
                "stat",
                "llmapi:reintentos_por_minuto",
                x=12, y=0, w=6, h=5, decimals=2,
            ),
            panel(
                "Latencia de la IA (p95)",
                "stat",
                "llmapi:latencia_p95_5m",
                unidad="s",
                x=18, y=0, w=6, h=5, decimals=1,
            ),
            panel(
                "Tokens por minuto y dirección",
                "timeseries",
                "(sum by (direccion) (rate(llmapi_tokens_total[5m])) * 60) or vector(0)",
                leyenda="{{direccion}}",
                x=0, y=5, w=12, h=8,
            ),
            panel(
                "Respuestas del proveedor por estado",
                "timeseries",
                "(sum by (estado) (rate(llmapi_respuestas_total[5m])) * 60) or vector(0)",
                leyenda="{{estado}}",
                x=12, y=5, w=12, h=8,
            ),
            panel(
                "Latencia de la IA (p95)",
                "timeseries",
                "llmapi:latencia_p95_5m",
                unidad="s",
                x=0, y=13, w=12, h=8,
            ),
            panel(
                "Extracciones por minuto y método",
                "timeseries",
                "(sum by (metodo) (rate(documentos_extraccion_total[5m])) * 60) or vector(0)",
                leyenda="{{metodo}}",
                x=12, y=13, w=12, h=8,
            ),
            panel(
                "Duración de la extracción (p95) por método",
                "timeseries",
                "(histogram_quantile(0.95, sum by (le, metodo) (rate(documentos_extraccion_duracion_segundos_bucket[5m]))) >= 0) or vector(0)",
                leyenda="{{metodo}}",
                unidad="s",
                x=0, y=21, w=12, h=8,
            ),
            panel(
                "Descargas de documentos por minuto",
                "timeseries",
                "(sum by (resultado) (rate(documentos_descargas_total[5m])) * 60) or vector(0)",
                leyenda="{{resultado}}",
                x=12, y=21, w=12, h=8,
            ),
        ],
    )


def infraestructura() -> dict:
    return tablero(
        "licitdata-infra",
        "LicitData · Infraestructura",
        "Recursos del host y de cada proceso de la aplicación, y estado de "
        "PostgreSQL. Los procesos son los tres de la aplicación: la API, la "
        "ingesta y el análisis.",
        [
            panel(
                "Memoria por proceso",
                "timeseries",
                "process_resident_memory_bytes{job=~\"api|worker_ingesta|worker_analisis\"}",
                leyenda="{{job}}",
                unidad="bytes",
                descripcion="Solo los procesos de la aplicación: la API, la ingesta y el análisis. Los exportadores no se mezclan.",
                x=0, y=0, w=12, h=8,
            ),
            panel(
                "CPU por proceso (núcleos)",
                "timeseries",
                "sum by (job) (rate(process_cpu_seconds_total{job=~\"api|worker_ingesta|worker_analisis\"}[5m]))",
                leyenda="{{job}}",
                x=12, y=0, w=12, h=8,
            ),
            panel(
                "Memoria del host",
                "timeseries",
                "node_memory_MemAvailable_bytes",
                leyenda="disponible",
                unidad="bytes",
                x=0, y=8, w=12, h=8,
            ),
            panel(
                "Carga del host",
                "timeseries",
                "node_load1",
                leyenda="carga 1 m",
                x=12, y=8, w=12, h=8,
            ),
            panel(
                "Espacio en disco",
                "timeseries",
                "1 - node_filesystem_avail_bytes{fstype!=\"tmpfs\"} / node_filesystem_size_bytes{fstype!=\"tmpfs\"}",
                leyenda="{{mountpoint}}",
                unidad="percentunit",
                x=0, y=16, w=12, h=8,
            ),
            panel(
                "Aciertos de caché de PostgreSQL",
                "timeseries",
                "rate(pg_stat_database_blks_hit{datname=\"licitdata\"}[5m]) / (rate(pg_stat_database_blks_hit{datname=\"licitdata\"}[5m]) + rate(pg_stat_database_blks_read{datname=\"licitdata\"}[5m]))",
                leyenda="aciertos",
                unidad="percentunit",
                x=12, y=16, w=12, h=8,
            ),
        ],
    )


def main() -> int:
    DESTINO.mkdir(parents=True, exist_ok=True)
    paneles = {
        "01-api.json": api(),
        "02-colas.json": colas(),
        "03-ia-documentos.json": ia(),
        "04-infraestructura.json": infraestructura(),
    }
    for nombre, contenido in paneles.items():
        ruta = DESTINO / nombre
        ruta.write_text(
            json.dumps(contenido, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
            encoding="utf-8",
        )
        print(f"escrito {ruta.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
