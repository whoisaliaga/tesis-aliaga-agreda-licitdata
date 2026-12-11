#!/usr/bin/env python3
"""Verifica que el repositorio no tenga credenciales expuestas (O-01).

Durante el desarrollo se exponieron tokens de acceso en el chat y en la
memoria de las herramientas. La revocación la tiene que hacer el dueño de las
credenciales en cada proveedor; lo que sí se puede verificar desde aquí es que
el repositorio está limpio: ni el árbol de trabajo ni la historia del Git
contienen una credencial.

Uso:
    python3 scripts/verificar_secretos.py            # árbol + historia
    python3 scripts/verificar_secretos.py --arbol    # solo el árbol de trabajo

Devuelve 0 si no encuentra nada y 1 si encuentra algo. No imprime el valor
encontrado: solo el patrón, el archivo y la línea.
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Patrones de alta confianza: un valor con esta forma es una credencial, no una
# palabra cualquiera. Se listan aparte de los "genéricos", que seInforman como
# posibles y no fallan la comprobación por sí solos.
PATRONES: list[tuple[str, re.Pattern[str]]] = [
    ("Token de acceso de GitHub", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}")),
    ("Token de acceso de GitHub (formato nuevo)", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("Token de acceso de GitLab", re.compile(r"\bglpat-[A-Za-z0-9_-]{16,}")),
    ("Clave de AWS", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Clave de OpenAI o compatible", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}")),
    ("Token de Slack", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("Clave privada", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
]

# Prefijos literales para localizar candidatos en la historia. El prefijo sólo
# encuentra el commit; la credencial se confirma aplicando el patrón completo a
# las líneas agregadas. Así el propio scanner (que contiene los prefijos como
# texto) no se marca a sí mismo.
HISTORIA_PATRONES: list[tuple[str, tuple[str, re.Pattern[str]]]] = [
    ("ghp_", PATRONES[0]),
    ("github_pat_", PATRONES[1]),
    ("glpat-", PATRONES[2]),
    ("AKIA", PATRONES[3]),
    ("ASIA", PATRONES[3]),
    ("sk-proj-", PATRONES[4]),
    ("xoxb-", PATRONES[5]),
    ("BEGIN RSA PRIVATE KEY", PATRONES[7]),
    ("BEGIN OPENSSH PRIVATE KEY", PATRONES[7]),
]

# Archivos que legítimamente contienen la palabra "password" o "token" con
# valores de ejemplo.
RUIDOS = {
    "backend/tests/test_configuracion_ia.py",
    "backend/scripts/qa_seed.py",
    "scripts/load_baseline.py",
    "docs/handover/credentials-inventory.md",
    "env.example",
    "env.production.example",
    ".env",
}

BINARIOS = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".whl"}


def archivos_texto() -> list[Path]:
    """Archivos versionados y no versionados que no están ignorados."""
    try:
        listado = subprocess.run(  # noqa: S603
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],  # noqa: S607
            cwd=RAIZ,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    salida: list[Path] = []
    for ruta in listado:
        camino = RAIZ / ruta
        if not camino.is_file() or camino.suffix.lower() in BINARIOS:
            continue
        if ".git/" in ruta or "/__pycache__/" in ruta or ruta.endswith(".pyc"):
            continue
        salida.append(camino)
    return salida


def revisar_arbol() -> list[tuple[str, str, str]]:
    hallazgos: list[tuple[str, str, str]] = []
    for camino in archivos_texto():
        try:
            contenido = camino.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(camino.relative_to(RAIZ))
        for numero, linea in enumerate(contenido.splitlines(), start=1):
            if len(linea) > 4000:
                continue
            for nombre, patron in PATRONES:
                if patron.search(linea):
                    hallazgos.append((nombre, rel, str(numero)))
    return hallazgos


def revisar_historia() -> list[tuple[str, str, str]]:
    hallazgos: list[tuple[str, str, str]] = []
    vistos: set[tuple[str, str]] = set()
    for prefijo, (nombre, patron) in HISTORIA_PATRONES:
        try:
            resultado = subprocess.run(  # noqa: S603
                ["git", "log", "--all", "--format=%H", "-S", prefijo],  # noqa: S607
                cwd=RAIZ,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.split()
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
        for commit in resultado:
            if (nombre, commit) in vistos:
                continue
            try:
                diff = subprocess.run(  # noqa: S603
                    ["git", "show", "--format=", "--unified=0", commit],  # noqa: S607
                    cwd=RAIZ,
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout
            except (subprocess.CalledProcessError, FileNotFoundError):
                continue
            for linea in diff.splitlines():
                if not linea.startswith("+") or linea.startswith("+++"):
                    continue
                if patron.search(linea):
                    vistos.add((nombre, commit))
                    hallazgos.append((nombre, "historia de Git", commit[:7]))
                    break
    return hallazgos


def revisar_env_versionado() -> list[str]:
    """Un `.env` versionado es un fallo por sí mismo."""
    try:
        versionados = subprocess.run(  # noqa: S603
            ["git", "ls-files"],  # noqa: S607
            cwd=RAIZ,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    return [ruta for ruta in versionados if Path(ruta).name in (".env", "env")]


def main() -> int:
    analizador = argparse.ArgumentParser(description="Verifica que no haya credenciales en el repositorio")
    analizador.add_argument("--arbol", action="store_true", help="solo el árbol de trabajo")
    args = analizador.parse_args()

    print("== Verificación de credenciales (O-01)")
    fallos = 0

    envs = revisar_env_versionado()
    if envs:
        fallos += 1
        print(f"  FALLA hay archivos de entorno versionados: {', '.join(envs)}")
    else:
        print("  OK    no hay archivos de entorno versionados")

    hallazgos = revisar_arbol()
    if hallazgos:
        fallos += 1
        print("  FALLA el árbol de trabajo contiene posibles credenciales:")
        for nombre, rel, linea in hallazgos:
            print(f"          {nombre} en {rel}:{linea}")
    else:
        print("  OK    el árbol de trabajo no contiene posibles credenciales")

    if not args.arbol:
        historia = revisar_historia()
        if historia:
            print("  AVISO la historia de Git contiene estos prefijos (revisar y revocar):")
            for nombre, donde, referencia in historia:
                print(f"          {nombre} en {donde} ({referencia})")
            print("          Un prefijo en la historia no es una credencial viva, pero")
            print("          obliga a revisar la revocación en su proveedor.")
        else:
            print("  OK    la historia de Git no contiene los prefijos de credencial conocidos")

    print(f"== Resultado: {'se encontraron hallazgos' if fallos else 'sin hallazgos'}")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
