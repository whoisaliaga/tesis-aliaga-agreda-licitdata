"""Respuestas a las preguntas para la entidad, por licitación.

Revision ID: 0020_respuestas_preguntas
Revises: 0019_busqueda_inteligente
Create Date: 2026-10-26
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0020_respuestas_preguntas"
down_revision: str | None = "0019_busqueda_inteligente"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analisis_respuestas",
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("pregunta_hash", sa.String(length=32), primary_key=True),
        sa.Column("pregunta", sa.Text(), nullable=False),
        sa.Column("respuesta", sa.Text(), nullable=False),
        sa.Column(
            "respondido_por",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "respondido_en",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("analisis_respuestas")
