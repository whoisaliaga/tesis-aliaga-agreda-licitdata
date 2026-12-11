"""Oferentes por proceso (hgi6-6wh3).

Revision ID: 0007_ofertas
Revises: 0006_fechas_bogota
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_ofertas"
down_revision: str | None = "0006_fechas_bogota"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "licitaciones_ofertas",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("nit_proveedor", sa.String(20), nullable=False),
        sa.Column("nombre_proveedor", sa.String(300), nullable=True),
        sa.Column("codigo_proveedor", sa.String(30), nullable=True),
        sa.Column("fecha_publicacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "licitacion_id", "nit_proveedor", name="ux_oferta_licitacion_nit"
        ),
    )
    op.create_index(
        "ix_ofertas_licitacion", "licitaciones_ofertas", ["licitacion_id"]
    )
    op.create_index("ix_ofertas_nit", "licitaciones_ofertas", ["nit_proveedor"])


def downgrade() -> None:
    op.drop_table("licitaciones_ofertas")
