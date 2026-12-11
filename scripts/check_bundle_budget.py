"""Fail if the initial frontend payload exceeds the gzip budget.

The budget covers what the browser downloads for the first paint: the entry
script, the modules the entry preloads, and the stylesheet. Lazy routes are not
counted: they are not part of the first load.
"""
from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "frontend" / "dist"
INDEX = DIST / "index.html"

# Presupuesto de la carga inicial: 250 KB gzip. La medición actual es de 242 KB
# (el shell y la paleta de comandos se cargan solo con sesión o al primer uso).
BUDGET_BYTES = 256_000

_ASSET = re.compile(r'(?:href|src)="/(assets/[^"]+)"')


def _gzip_size(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), compresslevel=9))


def main() -> int:
    if not INDEX.exists():
        print(f"No build found at {INDEX.relative_to(ROOT)}; run 'npm run build' first")
        return 0

    html = INDEX.read_text(encoding="utf-8")
    assets: list[str] = []
    for match in _ASSET.finditer(html):
        asset = match.group(1)
        if asset not in assets:
            assets.append(asset)

    if not assets:
        print("No assets referenced by index.html; nothing to measure")
        return 0

    total = 0
    lines = []
    for asset in assets:
        path = DIST / asset
        if not path.exists():
            print(f"Asset referenced but missing: {asset}")
            return 1
        size = _gzip_size(path)
        total += size
        lines.append(f"  {size / 1024:8.1f} KB  {asset}")

    print(f"Initial payload (gzip): {total / 1024:.1f} KB")
    print("\n".join(lines))
    print(f"Budget: {BUDGET_BYTES / 1024:.0f} KB")
    if total > BUDGET_BYTES:
        print(
            f"FAIL: the initial payload exceeds the budget by "
            f"{(total - BUDGET_BYTES) / 1024:.1f} KB"
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
