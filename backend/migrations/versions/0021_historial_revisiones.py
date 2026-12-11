"""Historial de revisiones humanas del análisis, por licitación.

Revision ID: 0021_historial_revisiones
Revises: 0020_respuestas_preguntas
Create Date: 2026-10-26
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0021_historial_revisiones"
down_revision: str | None = "0020_respuestas_preguntas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analisis_revisiones",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "revisado_por",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "revisado_en",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("acuerdo", sa.String(length=20), nullable=True),
        sa.Column("decision_ia", sa.String(length=40), nullable=True),
        sa.Column("notas", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_revisiones_licitacion", "analisis_revisiones", ["licitacion_id", "revisado_en"]
    )
    # Conserva las revisiones ya hechas como primera entrada del historial.
    op.execute(
        """
        INSERT INTO analisis_revisiones
            (licitacion_id, revisado_por, revisado_en, decision_ia, notas)
        SELECT licitacion_id, revisado_por, revisado_en, recomendacion, notas_revision
        FROM analisis_presente
        WHERE revisado_en IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_index("ix_revisiones_licitacion", table_name="analisis_revisiones")
    op.drop_table("analisis_revisiones")
