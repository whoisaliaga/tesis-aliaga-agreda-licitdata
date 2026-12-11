"""Elimina la funcionalidad de ítems por decisión del cliente.

La tabla estaba vacía y el contador siempre fue 0. Se retira el esquema y el código
asociado; si en el futuro se necesita, se reintroduce con una nueva migración.

Revision ID: 0011_sin_items
Revises: 0010_configuracion_ia
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_sin_items"
down_revision: str | None = "0010_configuracion_ia"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_table("licitaciones_items")
    op.drop_column("licitaciones", "items_count")


def downgrade() -> None:
    op.add_column(
        "licitaciones",
        sa.Column("items_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "licitaciones_items",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("numero", sa.Integer(), nullable=True),
        sa.Column("descripcion", sa.String(500), nullable=True),
        sa.Column("cantidad", sa.Numeric(18, 4), nullable=True),
        sa.Column("unidad_medida", sa.String(50), nullable=True),
        sa.Column("valor_unitario", sa.Numeric(18, 2), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_items_licitacion", "licitaciones_items", ["licitacion_id"])
