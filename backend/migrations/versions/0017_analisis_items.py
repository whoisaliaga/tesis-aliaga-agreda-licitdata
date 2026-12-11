"""Analisis individual por contrato y proceso.

Revision ID: 0017_analisis_items
Revises: 0016_ia_analisis
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0017_analisis_items"
down_revision: str | None = "0016_ia_analisis"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analisis_historico_item",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "empresa_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("referencia", sa.String(160), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
        sa.Column("input_hash", sa.String(64), nullable=True),
        sa.Column("contexto", postgresql.JSONB(), nullable=True),
        sa.Column("resultado", postgresql.JSONB(), nullable=True),
        sa.Column("resumen", sa.Text(), nullable=True),
        sa.Column("confianza", sa.SmallInteger(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("modelo", sa.String(80), nullable=True),
        sa.Column("prompt_version", sa.String(40), nullable=True),
        sa.Column("tokens_entrada", sa.Integer(), nullable=True),
        sa.Column("tokens_salida", sa.Integer(), nullable=True),
        sa.Column("latencia_ms", sa.Integer(), nullable=True),
        sa.Column("advertencias", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("tipo IN ('contrato','proceso')", name="ck_item_tipo"),
        sa.CheckConstraint(
            "estado IN ('pendiente','analizando','listo','error')",
            name="ck_item_estado",
        ),
        sa.UniqueConstraint(
            "empresa_id", "tipo", "referencia", name="ux_item_empresa_tipo_ref"
        ),
    )
    op.create_index(
        "ix_item_empresa_estado", "analisis_historico_item", ["empresa_id", "estado"]
    )


def downgrade() -> None:
    op.drop_table("analisis_historico_item")
