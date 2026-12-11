#!/usr/bin/env python3
"""Línea base de carga de la búsqueda de licitaciones (O-10).

Mide la latencia de `GET /api/v1/licitaciones` contra el stack QA con la
credencial de QA, y publica los percentiles y el throughput. NO es una prueba de
carga con objetivo: el proyecto todavía no acordó un volumen de usuarios
concurrentes ni un tiempo de respuesta (ver `docs/quality/security-performance-results.md`).
Lo que sí es, y lo que sirve, es una línea base reproducible: los mismos
números antes y después de un cambio de rendimiento.

Uso:
    LICITDATA_LOAD_EMAIL=... LICITDATA_LOAD_PASSWORD=... python3 scripts/load_baseline.py
    LICITDATA_LOAD_EMAIL=... LICITDATA_LOAD_PASSWORD=... python3 scripts/load_baseline.py \\
        --requests 300 --concurrency 10 --search con

No modifica datos: solo lee. La credencial NO tiene valor por omisión: el correo
se toma del entorno (`LICITDATA_LOAD_EMAIL`) o del argumento `--email`, y la
contraseña SOLO del entorno (`LICITDATA_LOAD_PASSWORD`): por argumento quedaría en
la lista de argumentos del proceso, que cualquier usuario del host puede leer.
El script se niega a arrancar sin la credencial. La cuenta de QA sembrada por
`backend/scripts/qa_seed.py` sirve para una ejecución local contra el stack QA.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def pedir(url: str, token: str | None = None, cuerpo: dict | None = None) -> tuple[int, object]:
    datos = None
    cabeceras = {"Accept": "application/json"}
    if cuerpo is not None:
        datos = json.dumps(cuerpo).encode("utf-8")
        cabeceras["Content-Type"] = "application/json"
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    # Solo http/https: el script entrega una credencial y no debe hablar con
    # otros esquemas (`file:`, `ftp:`, ...).
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise ValueError("la URL tiene que ser http o https")
    peticion = urllib.request.Request(url, data=datos, headers=cabeceras)  # noqa: S310
    try:
        with urllib.request.urlopen(peticion, timeout=30) as respuesta:  # noqa: S310
            crudo = respuesta.read()
            cuerpo_respuesta = json.loads(crudo) if crudo else None
            return respuesta.status, cuerpo_respuesta
    except urllib.error.HTTPError as error:
        return error.code, None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        # Conexión rechazada, tiempo agotado o cuerpo que no es JSON: la
        # petición cuenta como fallida, no aborta la medición completa.
        return 0, None


def percentile(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = min(len(ordenados) - 1, max(0, round((p / 100) * (len(ordenados) - 1))))
    return ordenados[indice]


def main() -> int:
    analizador = argparse.ArgumentParser(description="Línea base de carga de la búsqueda")
    analizador.add_argument("--url", default=os.getenv("LICITDATA_LOAD_URL", "http://127.0.0.1:5099"))
    analizador.add_argument("--email", default=os.getenv("LICITDATA_LOAD_EMAIL", ""))
    analizador.add_argument("--search", default=os.getenv("LICITDATA_LOAD_SEARCH", "con"))
    analizador.add_argument("--requests", type=int, default=200)
    analizador.add_argument("--concurrency", type=int, default=10)
    analizador.add_argument("--page-size", type=int, default=20)
    args = analizador.parse_args()

    # La contraseña se lee SOLO del entorno: en la línea de comandos quedaría en
    # la lista de argumentos, que cualquier usuario del host puede leer.
    contrasena = os.getenv("LICITDATA_LOAD_PASSWORD", "")
    if not args.email or not contrasena:
        print(
            "Falta la credencial: se necesita LICITDATA_LOAD_EMAIL y LICITDATA_LOAD_PASSWORD "
            "en el entorno (--email acepta el correo, la contraseña no se acepta "
            "por argumento). La cuenta de QA sembrada por "
            "backend/scripts/qa_seed.py sirve para una ejecución local.",
            file=sys.stderr,
        )
        return 2
    if args.requests < 1 or args.concurrency < 1 or args.page_size < 1:
        print(
            "--requests, --concurrency y --page-size tienen que ser mayores que cero",
            file=sys.stderr,
        )
        return 2
    if urllib.parse.urlparse(args.url).scheme not in ("http", "https"):
        print(
            f"--url tiene que ser http o https (recibido: {args.url})",
            file=sys.stderr,
        )
        return 2

    estado, cuerpo = pedir(
        f"{args.url}/api/v1/auth/login", cuerpo={"email": args.email, "password": contrasena}
    )
    if estado != 200 or not isinstance(cuerpo, dict):
        print(f"No se pudo iniciar sesión: HTTP {estado}", file=sys.stderr)
        return 2
    token = cuerpo.get("accessToken") or cuerpo.get("access_token") or ""
    if not token:
        print("La respuesta de login no trae un token", file=sys.stderr)
        return 2

    consulta = urllib.parse.urlencode(
        {"search": args.search, "pageSize": str(args.page_size)}
    )
    url = f"{args.url}/api/v1/licitaciones?{consulta}"

    latencias: list[float] = []
    codigos: dict[int, int] = {}
    candado = threading.Lock()

    def una_peticion() -> None:
        inicio = time.perf_counter()
        codigo, _ = pedir(url, token=token)
        latencia = (time.perf_counter() - inicio) * 1000
        # Los contadores los escriben varios hilos: sin candado, un fallo
        # concurrente se pierde y la medición puede reportar cero errores.
        with candado:
            latencias.append(latencia)
            codigos[codigo] = codigos.get(codigo, 0) + 1

    inicio_total = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        list(pool.map(lambda _: una_peticion(), range(args.requests)))
    duracion = time.perf_counter() - inicio_total

    # Los errores se derivan del histograma: una sola fuente de verdad.
    errores = sum(conteo for codigo, conteo in codigos.items() if codigo != 200)

    print("== Línea base de carga: búsqueda de licitaciones")
    print(f"   URL            : {url}")
    print(f"   Peticiones     : {args.requests} (concurrencia {args.concurrency})")
    print(f"   Duración       : {duracion:.2f} s")
    print(f"   Throughput     : {args.requests / duracion:.1f} req/s")
    print(f"   Errores        : {errores} ({codigos})")
    print(f"   Latencia p50   : {statistics.median(latencias):.1f} ms")
    print(f"   Latencia p95   : {percentile(latencias, 95):.1f} ms")
    print(f"   Latencia p99   : {percentile(latencias, 99):.1f} ms")
    print(f"   Latencia máx   : {max(latencias):.1f} ms")
    print("== (sin objetivo acordado: es una línea base, no un veredicto)")
    return 0 if errores == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
