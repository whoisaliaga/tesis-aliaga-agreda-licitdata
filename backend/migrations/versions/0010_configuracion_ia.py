"""Configuración del proveedor de IA.

Revision ID: 0010_configuracion_ia
Revises: 0009_observabilidad
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_configuracion_ia"
down_revision: str | None = "0009_observabilidad"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "system_ai_provider",
        sa.Column("id", sa.SmallInteger(), primary_key=True, server_default="1"),
        sa.Column("proveedor", sa.String(50), nullable=False),
        sa.Column("base_url", sa.String(300), nullable=False),
        sa.Column("modelo", sa.String(100), nullable=False),
        sa.Column("api_key_cifrada", sa.Text(), nullable=True),
        sa.Column(
            "actualizado_por",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("id = 1", name="ck_ai_provider_unico"),
    )


def downgrade() -> None:
    op.drop_table("system_ai_provider")
