"""Analisis IA: telemetria, historico y curacion.

Revision ID: 0016_ia_analisis
Revises: 0015_historico
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016_ia_analisis"
down_revision: str | None = "0015_historico"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for columna, tipo in (
        ("modelo", sa.String(80)),
        ("prompt_version", sa.String(40)),
        ("tokens_entrada", sa.Integer()),
        ("tokens_salida", sa.Integer()),
        ("latencia_ms", sa.Integer()),
    ):
        op.add_column("analisis_presente", sa.Column(columna, tipo, nullable=True))
    op.add_column(
        "analisis_presente",
        sa.Column("advertencias", postgresql.JSONB(), nullable=True),
    )

    op.create_table(
        "analisis_historico",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column(
            "empresa_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("proceso_codigo", sa.String(80), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
        sa.Column("input_hash", sa.String(64), nullable=True),
        sa.Column("contexto", postgresql.JSONB(), nullable=True),
        sa.Column("resultado", postgresql.JSONB(), nullable=True),
        sa.Column("resumen", sa.Text(), nullable=True),
        sa.Column("recomendacion", sa.String(30), nullable=True),
        sa.Column("confianza", sa.SmallInteger(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("modelo", sa.String(80), nullable=True),
        sa.Column("prompt_version", sa.String(40), nullable=True),
        sa.Column("tokens_entrada", sa.Integer(), nullable=True),
        sa.Column("tokens_salida", sa.Integer(), nullable=True),
        sa.Column("latencia_ms", sa.Integer(), nullable=True),
        sa.Column("advertencias", postgresql.JSONB(), nullable=True),
        sa.Column(
            "solicitado_por",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "revisado_por",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("revisado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notas_revision", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("tipo IN ('empresa','proceso')", name="ck_analisis_hist_tipo"),
        sa.CheckConstraint(
            "estado IN ('pendiente','analizando','listo','error','sin_ia')",
            name="ck_analisis_hist_estado",
        ),
    )
    op.create_index(
        "ux_analisis_hist_empresa",
        "analisis_historico",
        ["empresa_id"],
        unique=True,
        postgresql_where=sa.text("tipo = 'empresa'"),
    )
    op.create_index(
        "ux_analisis_hist_proceso",
        "analisis_historico",
        ["proceso_codigo"],
        unique=True,
        postgresql_where=sa.text("tipo = 'proceso'"),
    )

    op.create_table(
        "historico_curacion_eventos",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "actor_id",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("accion", sa.String(40), nullable=False),
        sa.Column("entidad_tipo", sa.String(30), nullable=False),
        sa.Column("entidad_id", sa.BigInteger(), nullable=True),
        sa.Column("antes", postgresql.JSONB(), nullable=True),
        sa.Column("despues", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.add_column(
        "empresas",
        sa.Column(
            "fusionada_en_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column("empresas", sa.Column("notas", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("empresas", "notas")
    op.drop_column("empresas", "fusionada_en_id")
    op.drop_table("historico_curacion_eventos")
    op.drop_table("analisis_historico")
    op.drop_column("analisis_presente", "advertencias")
    for columna in (
        "latencia_ms",
        "tokens_salida",
        "tokens_entrada",
        "prompt_version",
        "modelo",
    ):
        op.drop_column("analisis_presente", columna)
