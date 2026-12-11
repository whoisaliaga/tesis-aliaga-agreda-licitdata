"""Fail if the lazy-route chunk budget of the frontend build is exceeded.

The initial-payload budget (`scripts/check_bundle_budget.py`) only measures the
assets referenced by `index.html`. Everything else is loaded lazily, per route,
and it can grow without limit without any check noticing it. This script
measures EVERY JavaScript chunk emitted in `frontend/dist/assets` and fails
when the total or the largest chunk crosses the ceiling.

Ceilings, from the measurements of the current build (538,839 bytes gzip in total
and 132,230 bytes in the largest chunk):

- Total: 600 KB gzip (614,400 bytes), about 14 % of headroom over the measured
  538,839 bytes.
- Largest chunk: 150 KB gzip (153,600 bytes), about 16 % of headroom over the
  measured 132,230 bytes (React + antd core).

The headroom is deliberate: the budget must catch a regression, not the next
small feature. When a chunk must grow, raise the ceiling in this file and
document why in `docs/quality/test-plan.md`.
"""
from __future__ import annotations

import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "frontend" / "dist"
ASSETS = DIST / "assets"

# Techos del presupuesto de rutas lazy: 600 KB gzip en total y 150 KB gzip por
# chunk. La medición actual es de 526.2 KB en total y 129.1 KB en el chunk más
# grande, así que hay ~14 % de margen.
TOTAL_BUDGET_BYTES = 614_400
CHUNK_BUDGET_BYTES = 153_600

# Se listan los chunks más pesados; el resto se resume en un conteo.
TOP_CHUNKS = 10


def _gzip_size(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), compresslevel=9))


def _ruta_legible(path: Path) -> str:
    """La ruta tal y como se ve desde la raíz del repositorio (o tal cual)."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _chunks() -> list[Path]:
    if not ASSETS.is_dir():
        return []
    return sorted(p for p in ASSETS.iterdir() if p.suffix in {".js", ".mjs"} and p.is_file())


def main() -> int:
    # Sin build no hay nada que medir. Devolver 0 aquí dejaría `make budget`
    # en verde sin haber medido un solo chunk: un presupuesto que no mide no
    # es un presupuesto, y la cobertura podría desaparecer sin que nadie se
    # entere. La puerta está cerrada y el mensaje dice cómo abrirla.
    if not DIST.exists():
        print(
            f"FAIL: no hay build en {_ruta_legible(DIST)}; "
            f"ejecuta 'npm run build' (en frontend/) antes de medir el presupuesto",
            file=sys.stderr,
        )
        return 1

    chunks = _chunks()
    if not chunks:
        print(
            f"FAIL: no hay chunks JavaScript en {_ruta_legible(ASSETS)}; "
            f"no se ha medido nada (ejecuta 'npm run build' en frontend/)",
            file=sys.stderr,
        )
        return 1

    measured = [(_gzip_size(path), path.name) for path in chunks]
    total = sum(size for size, _ in measured)
    largest, largest_name = max(measured, key=lambda item: item[0])

    print(f"Lazy chunks (gzip): {len(measured)} files")
    print(f"Total: {total / 1024:.1f} KB (budget {TOTAL_BUDGET_BYTES / 1024:.0f} KB)")
    print(f"Largest: {largest / 1024:.1f} KB  {largest_name}")
    print(f"Budget per chunk: {CHUNK_BUDGET_BYTES / 1024:.0f} KB")
    print("Heaviest chunks:")
    for size, name in sorted(measured, reverse=True)[:TOP_CHUNKS]:
        print(f"  {size / 1024:8.1f} KB  {name}")
    if len(measured) > TOP_CHUNKS:
        print(f"  ... and {len(measured) - TOP_CHUNKS} more chunks")

    failures: list[str] = []
    if total > TOTAL_BUDGET_BYTES:
        failures.append(
            f"the lazy chunks exceed the total budget by "
            f"{(total - TOTAL_BUDGET_BYTES) / 1024:.1f} KB "
            f"({total} > {TOTAL_BUDGET_BYTES} bytes)"
        )
    if largest > CHUNK_BUDGET_BYTES:
        failures.append(
            f"the largest chunk exceeds the per-chunk budget by "
            f"{(largest - CHUNK_BUDGET_BYTES) / 1024:.1f} KB "
            f"({largest} > {CHUNK_BUDGET_BYTES} bytes): {largest_name}"
        )
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
