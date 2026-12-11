"""El plazo de la espera del snapshot del backup tiene que estar fijado por pruebas.

Exportar el snapshot no depende del tamano de la base, asi que el plazo no puede
tumbar un backup sano. Pero una sesion viva y congelada si puede dejar el backup
esperando para siempre: por eso el plazo existe y por eso su comportamiento se
prueba aca, con el docker simulado y sin tocar PostgreSQL.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "backup.sh"

STUB_DOCKER = """#!/usr/bin/env bash
# Stub de docker: responde la consulta del manifiesto de tablas y, para la
# sesion del snapshot, queda viva sin exportar nunca el snapshot.
#
# `exec` deja que el proceso del stub sea el propio sleep: asi, cuando el
# backup mata la sesion, no queda ningun huerfano con los descriptores
# abiertos, que es lo que hace que el comando que corre el test se quede
# esperando a que se cierren.
for arg in "$@"; do
  case "$arg" in
    -tAc)
      echo "select 'select 1 as tabla, 1 as filas from tabla'"
      exit 0
      ;;
  esac
done
exec sleep 300
"""


def _correr_backup(tmp_path: Path, entorno: dict[str, str]) -> tuple[int, str, str, float]:
    stub = tmp_path / "docker"
    stub.write_text(STUB_DOCKER)
    stub.chmod(0o755)

    env = dict(os.environ)
    env.update(entorno)
    env["PATH"] = f"{tmp_path}{os.pathsep}{env['PATH']}"

    # La salida va a archivos y no a pipes: un proceso que sobrevive al script
    # no debe poder dejar al test esperando a un cierre de tuberias.
    salida = tmp_path / "salida.txt"
    error = tmp_path / "error.txt"
    with salida.open("wb") as stdout, error.open("wb") as stderr:
        inicio = time.monotonic()
        proceso = subprocess.run(  # noqa: S603 - script literal del repositorio
            ["/bin/bash", str(SCRIPT)],
            cwd=RAIZ,
            env=env,
            stdout=stdout,
            stderr=stderr,
            timeout=60,
            check=False,
        )
        duracion = time.monotonic() - inicio

    return (
        proceso.returncode,
        salida.read_text(encoding="utf-8"),
        error.read_text(encoding="utf-8"),
        duracion,
    )


def test_el_plazo_corta_la_espera_de_un_snapshot_que_no_llega(tmp_path: Path) -> None:
    """Una sesion viva que no exporta el snapshot no puede dejar el backup esperando."""
    codigo, _salida, error, duracion = _correr_backup(
        tmp_path,
        {"BACKUP_ESPERA_SNAPSHOT_SEGUNDOS": "1", "BACKUP_DIR": str(tmp_path / "backups")},
    )

    assert codigo != 0, "el backup deberia fallar si el snapshot no llega"
    assert "no exportó el snapshot del backup en 1 s" in error
    assert duracion < 60, "el backup tiene que cortarse por el plazo, no seguir esperando"


def test_un_plazo_invalido_falla_de_inmediato(tmp_path: Path) -> None:
    """Un plazo que no es un numero se rechaza con un error que dice que corregir."""
    codigo, _salida, error, duracion = _correr_backup(
        tmp_path,
        {"BACKUP_ESPERA_SNAPSHOT_SEGUNDOS": "60s", "BACKUP_DIR": str(tmp_path / "backups")},
    )

    assert codigo == 1
    assert "BACKUP_ESPERA_SNAPSHOT_SEGUNDOS tiene que ser un número de segundos" in error
    assert duracion < 30


def test_el_plazo_por_defecto_son_60_segundos() -> None:
    """El valor por defecto esta declarado en el script y es el que se usa sin configurar nada."""
    fuente = SCRIPT.read_text(encoding="utf-8")

    assert 'ESPERA_SNAPSHOT_SEGUNDOS="${BACKUP_ESPERA_SNAPSHOT_SEGUNDOS:-60}"' in fuente
