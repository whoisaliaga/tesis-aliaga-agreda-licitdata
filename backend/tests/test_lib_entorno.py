"""Pruebas de la lectura del .env por los scripts de operación.

El .env del despliegue lo leen scripts/backup.sh y
scripts/instalar_cron_backup.sh a través de scripts/lib_entorno.sh. El
cron corre sin entorno, así que el archivo es la única fuente de
configuración; pero el entorno ya exportado tiene que ganar, porque es lo
que permite apagar una opción (por ejemplo BACKUP_REMOTE= para no copiar
nada fuera del host) sin tocar el archivo.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import textwrap

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
LIB = RAIZ / "scripts" / "lib_entorno.sh"

CLAVES_BACKUP = [
    "BACKUP_DIR",
    "BACKUP_RETENCION_DIAS",
    "BACKUP_REMOTE",
    "STORAGE_BUCKET",
    "BACKUP_ESPERA_SNAPSHOT_SEGUNDOS",
]


def _cargar(
    tmp_path: pathlib.Path,
    contenido_env: str,
    entorno: dict[str, str] | None = None,
    clave: str = "BACKUP_REMOTE",
    preambulo: str = "",
) -> str:
    """Carga el .env en un bash limpio y devuelve "definida|<valor>"."""
    archivo = tmp_path / ".env"
    archivo.write_text(contenido_env, encoding="utf-8")

    # Sin las claves del .env en el entorno del proceso: el caso que se
    # prueba es el del entorno explícitamente exportado.
    base = {k: v for k, v in os.environ.items() if k not in CLAVES_BACKUP}
    base.pop(clave, None)
    if entorno:
        base.update(entorno)

    script = textwrap.dedent(
        f"""
        set -euo pipefail
        . "{LIB}"
        {preambulo}cargar_env_deploy "$1"
        printf '%s' "${{{clave}+definida}}"
        printf '|%s' "${{{clave}-}}"
        """
    )
    ruta_script = tmp_path / "cargar.sh"
    ruta_script.write_text(script, encoding="utf-8")

    resultado = subprocess.run(  # noqa: S603 - script literal del repositorio
        ["/bin/bash", str(ruta_script), str(archivo)],
        capture_output=True,
        text=True,
        env=base,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr
    return resultado.stdout


def test_entorno_exportado_vacio_no_lo_pisa_el_env(tmp_path: pathlib.Path) -> None:
    """BACKUP_REMOTE= en el entorno significa "sin copia externa"."""
    salida = _cargar(
        tmp_path,
        "BACKUP_REMOTE=s3/mi-bucket\n",
        entorno={"BACKUP_REMOTE": ""},
    )
    assert salida == "definida|"


def test_entorno_exportado_con_valor_gana(tmp_path: pathlib.Path) -> None:
    salida = _cargar(
        tmp_path,
        "BACKUP_REMOTE=s3/mi-bucket\n",
        entorno={"BACKUP_REMOTE": "s3/otro"},
    )
    assert salida == "definida|s3/otro"


def test_sin_entorno_exportado_manda_el_env(tmp_path: pathlib.Path) -> None:
    salida = _cargar(tmp_path, "BACKUP_REMOTE=s3/mi-bucket\n")
    assert salida == "definida|s3/mi-bucket"


def test_valor_con_comandos_no_se_evalua(tmp_path: pathlib.Path) -> None:
    """El .env no se evalúa como shell: un valor con & no puede ejecutar."""
    marca = tmp_path / "ejecutado"
    salida = _cargar(
        tmp_path,
        f'BACKUP_DIR=/tmp/x && touch "{marca}"\n',
        clave="BACKUP_DIR",
    )
    assert salida == f'definida|/tmp/x && touch "{marca}"'
    assert not marca.exists()


def test_clave_fuera_de_la_lista_se_ignora(tmp_path: pathlib.Path) -> None:
    """El archivo solo maneja claves de backup: los secretos no se leen."""
    salida = _cargar(
        tmp_path,
        "POSTGRES_PASSWORD=secreto\n",
        clave="POSTGRES_PASSWORD",
    )
    assert salida == "|"


def test_variable_local_no_exportada_no_tapa_el_env(tmp_path: pathlib.Path) -> None:
    """Una variable del shell que no se exportó no llega a los procesos hijos.

    Solo el entorno heredado puede tapar el .env: una variable local que no
    se exportó no viaja a ningún hijo, así que tampoco puede desactivarla.
    """
    salida = _cargar(
        tmp_path,
        "BACKUP_REMOTE=s3/mi-bucket\n",
        preambulo='BACKUP_REMOTE="local-sin-exportar"\n',
    )
    assert salida == "definida|s3/mi-bucket"


@pytest.mark.parametrize("clave", CLAVES_BACKUP)
def test_todas_las_claves_de_backup_se_leen(tmp_path: pathlib.Path, clave: str) -> None:
    salida = _cargar(tmp_path, f"{clave}=valor-de-{clave}\n", clave=clave)
    assert salida == f"definida|valor-de-{clave}"
