"""Sincronizaciones encoladas para que las ejecute un worker.

Revision ID: 0022_ingesta_cola
Revises: 0021_historial_revisiones
Create Date: 2026-10-29
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022_ingesta_cola"
down_revision: str | None = "0021_historial_revisiones"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("ck_sincronizaciones_estado", "sincronizaciones", type_="check")
    op.create_check_constraint(
        "ck_sincronizaciones_estado",
        "sincronizaciones",
        "estado IN ('pendiente', 'en_curso', 'ok', 'error')",
    )
    # Solo puede haber una sincronización esperando: la siguiente cancela la anterior.
    op.create_index(
        "ux_sincronizacion_pendiente",
        "sincronizaciones",
        ["estado"],
        unique=True,
        postgresql_where=sa.text("estado = 'pendiente'"),
    )


def downgrade() -> None:
    op.drop_index("ux_sincronizacion_pendiente", table_name="sincronizaciones")
    op.drop_constraint("ck_sincronizaciones_estado", "sincronizaciones", type_="check")
    op.create_check_constraint(
        "ck_sincronizaciones_estado",
        "sincronizaciones",
        "estado IN ('en_curso', 'ok', 'error')",
    )
