"""Historial de las respuestas a las preguntas.

Revision ID: 0026_historial_respuestas
Revises: 0025_indices_rendimiento
Create Date: 2026-11-06

`analisis_respuestas` guarda una sola versión por pregunta: cuando otro
analista responde, la respuesta anterior se sobrescribe y se pierde quién la
escribió. Esta migración añade el historial, de modo que cada versión
anterior queda con su autor y su fecha.

La migración es aditiva: crea una tabla y dos índices. El `downgrade` la
elimina; los datos de `analisis_respuestas` no se tocan.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0026_historial_respuestas"
down_revision: str | None = "0025_indices_rendimiento"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analisis_respuestas_historial",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("pregunta_hash", sa.String(length=32), nullable=False),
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
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "registrado_en",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    # Historial de una pregunta concreta, por versión.
    op.create_index(
        "ix_analisis_respuestas_historial_pregunta",
        "analisis_respuestas_historial",
        ["licitacion_id", "pregunta_hash", "version"],
    )
    # Historial completo de una licitación.
    op.create_index(
        "ix_analisis_respuestas_historial_licitacion",
        "analisis_respuestas_historial",
        ["licitacion_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_analisis_respuestas_historial_licitacion",
        table_name="analisis_respuestas_historial",
    )
    op.drop_index(
        "ix_analisis_respuestas_historial_pregunta",
        table_name="analisis_respuestas_historial",
    )
    op.drop_table("analisis_respuestas_historial")
