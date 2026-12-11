"""Vigilancia de oportunidades: screenings de IA y envíos por canal.

Revision ID: 0028_vigilancia_oportunidades
Revises: 0027_auditoria_usuarios
Create Date: 2026-11-11

Dos tablas nuevas, ambas aditivas:

* `vigilancia_screenings`: una evaluación liviana por licitación y huella de
  entrada. La huella evita volver a pagar una llamada al modelo cuando la
  licitación no cambió; si cambió, la licitación vuelve a ser candidata.
* `vigilancia_envios`: la cola de salida por canal (hoy Telegram). La clave
  única impide notificar dos veces el mismo proceso por el mismo canal y tipo,
  y los reintentos quedan acotados con `intentos` y `ultimo_error`.

No se toca ninguna tabla existente.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0028_vigilancia_oportunidades"
down_revision: str | None = "0027_auditoria_usuarios"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "vigilancia_screenings",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False, server_default="listo"),
        sa.Column("interes", sa.SmallInteger(), nullable=True),
        sa.Column("decision", sa.String(20), nullable=True),
        sa.Column("motivos", postgresql.JSONB(), nullable=True),
        sa.Column("senales", postgresql.JSONB(), nullable=True),
        sa.Column("modelo", sa.String(100), nullable=True),
        sa.Column("tokens_entrada", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_salida", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latencia_ms", sa.Integer(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "licitacion_id", "input_hash", name="uq_vigilancia_screening_huella"
        ),
        sa.CheckConstraint(
            "interes IS NULL OR (interes >= 0 AND interes <= 100)",
            name="ck_vigilancia_interes",
        ),
        sa.CheckConstraint(
            "decision IS NULL OR decision IN ('notificar', 'descartar')",
            name="ck_vigilancia_decision",
        ),
    )
    op.create_index(
        "ix_vigilancia_screenings_fecha",
        "vigilancia_screenings",
        [sa.text("created_at DESC")],
    )

    op.create_table(
        "vigilancia_envios",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("canal", sa.String(20), nullable=False, server_default="telegram"),
        sa.Column("tipo", sa.String(30), nullable=False, server_default="screening"),
        sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
        sa.Column("intentos", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ultimo_error", sa.Text(), nullable=True),
        sa.Column("enviado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "licitacion_id", "canal", "tipo", name="uq_vigilancia_envio"
        ),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'enviado', 'error')",
            name="ck_vigilancia_envio_estado",
        ),
    )
    op.create_index(
        "ix_vigilancia_envios_cola",
        "vigilancia_envios",
        ["estado", sa.text("created_at")],
    )


def downgrade() -> None:
    op.drop_index("ix_vigilancia_envios_cola", table_name="vigilancia_envios")
    op.drop_table("vigilancia_envios")
    op.drop_index(
        "ix_vigilancia_screenings_fecha", table_name="vigilancia_screenings"
    )
    op.drop_table("vigilancia_screenings")
