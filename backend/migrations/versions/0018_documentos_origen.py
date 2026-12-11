"""Documentos con origen oficial o carga manual.

Revision ID: 0018_documentos_origen
Revises: 0017_analisis_items
Create Date: 2026-10-26
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018_documentos_origen"
down_revision: str | None = "0017_analisis_items"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "licitaciones_documentos",
        sa.Column(
            "origen",
            sa.String(length=20),
            nullable=False,
            server_default="oficial",
        ),
    )
    op.add_column(
        "licitaciones_documentos",
        sa.Column("subido_por", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "licitaciones_documentos",
        sa.Column("subido_en", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_documentos_origen",
        "licitaciones_documentos",
        "origen IN ('oficial', 'manual')",
    )
    op.create_foreign_key(
        "fk_documentos_subido_por",
        "licitaciones_documentos",
        "usuarios",
        ["subido_por"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_documentos_subido_por", "licitaciones_documentos", type_="foreignkey"
    )
    op.drop_constraint(
        "ck_documentos_origen", "licitaciones_documentos", type_="check"
    )
    op.drop_column("licitaciones_documentos", "subido_en")
    op.drop_column("licitaciones_documentos", "subido_por")
    op.drop_column("licitaciones_documentos", "origen")
