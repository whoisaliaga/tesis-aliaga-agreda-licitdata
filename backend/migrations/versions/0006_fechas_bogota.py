"""Corrige la zona horaria de las fechas de SECOP (America/Bogota).

Las fechas de la fuente son fechas locales sin hora. Hasta ahora se guardaban como
medianoche UTC, lo que las mostraba un día antes en Colombia. Esta migración las
desplaza +5 horas, una sola vez, antes de que la ingesta use la nueva convención.

Revision ID: 0006_fechas_bogota
Revises: 0005_oportunidades
Create Date: 2026-10-24
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0006_fechas_bogota"
down_revision: str | None = "0005_oportunidades"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNAS = (
    "fecha_publicacion",
    "fecha_cierre",
    "fecha_adjudicacion",
    "fecha_ultima_publicacion",
)


def _desplazar(intervalo: str) -> None:
    asignaciones = ", ".join(
        f"{columna} = {columna} + interval '{intervalo}'" for columna in _COLUMNAS
    )
    condicion = " OR ".join(f"{columna} IS NOT NULL" for columna in _COLUMNAS)
    op.execute(f"UPDATE licitaciones SET {asignaciones} WHERE {condicion}")


def upgrade() -> None:
    _desplazar("5 hours")


def downgrade() -> None:
    _desplazar("-5 hours")
