"""Sincronizaciones de ingesta.

Revision ID: 0004_sincronizaciones
Revises: 0003_licitaciones
Create Date: 2026-10-24
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_sincronizaciones"
down_revision: str | None = "0003_licitaciones"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sincronizaciones",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "inicio", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("fin", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False, server_default="en_curso"),
        sa.Column("ventana_desde", sa.Date(), nullable=True),
        sa.Column("ventana_hasta", sa.Date(), nullable=True),
        sa.Column("filas_leidas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("filas_insertadas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("filas_actualizadas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errores", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mensaje", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "estado IN ('en_curso', 'ok', 'error')", name="ck_sincronizaciones_estado"
        ),
    )
    op.create_index(
        "ux_sincronizacion_en_curso",
        "sincronizaciones",
        ["estado"],
        unique=True,
        postgresql_where=sa.text("estado = 'en_curso'"),
    )
    op.create_index(
        "ix_sincronizaciones_inicio",
        "sincronizaciones",
        [sa.text("inicio DESC")],
    )


def downgrade() -> None:
    op.drop_table("sincronizaciones")
