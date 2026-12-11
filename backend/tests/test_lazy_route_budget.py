"""Pruebas del presupuesto de carga de las rutas lazy.

El presupuesto (`scripts/check_lazy_route_budget.py`) mide TODOS los chunks
JavaScript que el build del frontend deja en `frontend/dist/assets` y falla
cuando el total o el chunk más grande pasan del techo.

Lo que se comprueba aquí es que el presupuesto sea un PORTÓN real:

- si no hay build, el script falla diciendo qué hay que hacer (no se mide
  nada y no puede estar en verde: un presupuesto que no mide no es un
  presupuesto);
- si hay build pero no hay chunks, también falla (sería el mismo silencio);
- con un build dentro del presupuesto, el script pasa.

El script se carga como módulo (igual que los demás scripts del repositorio)
y se le apunta el `dist` a un directorio temporal: las pruebas no dependen de
que el frontend esté compilado en la máquina.
"""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
RUTA_PRESUPUESTO = RAIZ / "scripts" / "check_lazy_route_budget.py"


def _cargar_presupuesto():
    spec = importlib.util.spec_from_file_location("check_lazy_route_budget", RUTA_PRESUPUESTO)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


presupuesto = _cargar_presupuesto()


@pytest.fixture
def dist_temporal(tmp_path, monkeypatch):
    """Apunta el script a un `dist` temporal y devuelve el directorio de assets."""
    dist = tmp_path / "dist"
    assets = dist / "assets"
    monkeypatch.setattr(presupuesto, "DIST", dist)
    monkeypatch.setattr(presupuesto, "ASSETS", assets)
    monkeypatch.setattr(presupuesto, "ROOT", tmp_path)
    return assets


def test_el_budget_falla_sin_build(dist_temporal):
    """Sin build no hay nada que medir: el portón tiene que estar cerrado.

    Si el script devolviera 0, `make budget` quedaría en verde sin haber
    medido un solo chunk: la cobertura del presupuesto podría desaparecer
    sin que nadie se entere.
    """
    codigo = presupuesto.main()

    assert codigo != 0, "sin build el presupuesto tiene que fallar, no pasar en verde"


def test_el_budget_falla_sin_chunks(dist_temporal):
    """Con build pero sin chunks tampoco hay medición: también es un fallo."""
    dist_temporal.mkdir(parents=True)

    codigo = presupuesto.main()

    assert codigo != 0, "sin chunks el presupuesto tiene que fallar, no pasar en verde"


def test_el_budget_pasa_dentro_de_presupuesto(dist_temporal, capsys):
    """Un build real y dentro del presupuesto sigue pasando."""
    dist_temporal.mkdir(parents=True)
    (dist_temporal / "principal.js").write_bytes(b"console.log('hola')\n" * 100)

    codigo = presupuesto.main()

    salida = capsys.readouterr().out
    assert codigo == 0, salida
    assert "Total:" in salida, salida


def test_el_budget_falla_si_se_supera_el_presupuesto(dist_temporal):
    """Un chunk enorme tiene que tumbar el portón (el portón sirve de algo)."""
    dist_temporal.mkdir(parents=True)
    (dist_temporal / "enorme.js").write_bytes(os.urandom(300_000))

    codigo = presupuesto.main()

    assert codigo == 1, "un chunk por encima del techo tiene que fallar"


def test_el_mensaje_dice_como_construir(dist_temporal, capsys):
    """El fallo dice qué hacer: sin instrucciones, el portón queda cerrado y nadie sabe."""
    presupuesto.main()

    capturado = capsys.readouterr()
    mensaje = capturado.out + capturado.err
    assert "npm run build" in mensaje, mensaje
