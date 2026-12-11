"""Contrato de los scripts de operación que se ejecutan desde el repositorio.

Los scripts no se prueban con un framework propio: se ejecutan como procesos y
se mira su código de salida y su mensaje. Lo que se fija aquí es el
comportamiento que un operador puede depender de: qué hace el script cuando le
falta la credencial, cuando los números no tienen sentido y cuando la URL no es
de HTTP.
"""
import os
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
CARGA = RAIZ / "scripts" / "load_baseline.py"

CREDENCIAL = {"LICITDATA_LOAD_EMAIL": "qa@licitdata.test", "LICITDATA_LOAD_PASSWORD": "clave-de-prueba"}


def _correr(*argumentos: str, entorno: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """Ejecuta el script de línea base sin las variables de credencial del host."""
    base = {clave: valor for clave, valor in os.environ.items() if not clave.startswith("LICITDATA_LOAD_")}
    base.update(entorno or {})
    return subprocess.run(  # noqa: S603
        [sys.executable, str(CARGA), *argumentos],
        capture_output=True,
        text=True,
        env=base,
        timeout=60,
        check=False,
    )


def test_sin_credencial_no_arranca():
    resultado = _correr()

    assert resultado.returncode == 2
    assert "Falta la credencial" in resultado.stderr


def test_la_contrasena_no_se_acepta_por_argumento():
    """Por argumento la contraseña quedaría en la lista de argumentos del proceso."""
    resultado = _correr("--password", "secreto")

    assert resultado.returncode == 2
    assert "unrecognized arguments" in resultado.stderr


def test_las_cantidades_no_validas_se_rechazan():
    resultado = _correr("--requests", "0", entorno=CREDENCIAL)

    assert resultado.returncode == 2
    assert "mayores que cero" in resultado.stderr


def test_una_url_que_no_es_http_se_rechaza():
    resultado = _correr("--url", "file:///etc/passwd", entorno=CREDENCIAL)

    assert resultado.returncode == 2
    assert "http o https" in resultado.stderr
    # Un mensaje y un código, no una traza de Python.
    assert "Traceback" not in resultado.stderr
