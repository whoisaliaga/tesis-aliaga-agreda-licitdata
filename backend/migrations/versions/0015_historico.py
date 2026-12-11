"""Historico de contratos, empresas y participaciones.

Revision ID: 0015_historico
Revises: 0014_ia_llmapi
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015_historico"
down_revision: str | None = "0014_ia_llmapi"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PARTICIONES = 16


def upgrade() -> None:
    op.create_table(
        "grupos_empresariales",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("nombre", sa.String(200), nullable=False, unique=True),
        sa.Column("notas", sa.Text(), nullable=True),
    )

    op.create_table(
        "empresas",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("nit9", sa.String(20), nullable=False),
        sa.Column(
            "tipo_documento",
            sa.String(20),
            nullable=False,
            server_default="NIT",
        ),
        sa.Column("razon_social", sa.String(400), nullable=False),
        sa.Column(
            "tipo_empresa", sa.String(20), nullable=False, server_default="juridica"
        ),
        sa.Column(
            "grupo_id",
            sa.BigInteger(),
            sa.ForeignKey("grupos_empresariales.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint("tipo_documento", "nit9", name="ux_empresa_documento"),
        sa.CheckConstraint(
            "tipo_empresa IN ('juridica','natural','ut')", name="ck_empresa_tipo"
        ),
    )
    op.create_index("ix_empresas_nombre", "empresas", ["razon_social"])

    op.create_table(
        "empresa_aliases",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "empresa_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("nit_raw", sa.String(50), nullable=True),
        sa.Column("nombre_raw", sa.String(400), nullable=True),
        sa.Column("fuente", sa.String(30), nullable=False),
        sa.Column(
            "confianza", sa.Numeric(3, 2), nullable=False, server_default="0.50"
        ),
        sa.Column("revisado", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "revisado_por",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("revisado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "fuente", "nit_raw", "nombre_raw", name="ux_empresa_alias"
        ),
    )
    op.create_index("ix_alias_empresa", "empresa_aliases", ["empresa_id"])

    op.create_table(
        "empresa_integrantes",
        sa.Column(
            "ut_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "empresa_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )

    op.create_table(
        "contratos_historicos",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("fuente", sa.String(30), nullable=False),
        sa.Column("id_contrato", sa.String(160), nullable=False),
        sa.Column("proceso_codigo", sa.String(80), nullable=True),
        sa.Column(
            "empresa_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("nit9", sa.String(20), nullable=True),
        sa.Column("documento_raw", sa.String(50), nullable=True),
        sa.Column("proveedor_raw", sa.String(400), nullable=True),
        sa.Column("entidad_nombre", sa.String(400), nullable=True),
        sa.Column("entidad_nit", sa.String(30), nullable=True),
        sa.Column("objeto", sa.Text(), nullable=True),
        sa.Column("modalidad", sa.String(140), nullable=True),
        sa.Column("tipo_contrato", sa.String(140), nullable=True),
        sa.Column("estado", sa.String(100), nullable=True),
        sa.Column("valor", sa.Numeric(20, 2), nullable=True),
        sa.Column("fecha_firma", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fecha_inicio", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fecha_fin", sa.DateTime(timezone=True), nullable=True),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("plataforma", sa.String(20), nullable=True),
        sa.Column("origen", sa.String(40), nullable=True),
        sa.Column("datos_origen", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("id", "id_contrato"),
        sa.UniqueConstraint(
            "fuente", "id_contrato", name="ux_contrato_historico_fuente"
        ),
        postgresql_partition_by="HASH (id_contrato)",
    )
    for indice in range(PARTICIONES):
        op.execute(
            f"CREATE TABLE contratos_historicos_p{indice:02d} "
            f"PARTITION OF contratos_historicos "
            f"FOR VALUES WITH (MODULUS {PARTICIONES}, REMAINDER {indice})"
        )
    op.create_index(
        "ix_contratos_empresa_fecha",
        "contratos_historicos",
        ["empresa_id", "fecha_firma"],
    )
    op.create_index(
        "ix_contratos_entidad", "contratos_historicos", ["entidad_nit"]
    )
    op.create_index(
        "ix_contratos_proceso", "contratos_historicos", ["proceso_codigo"]
    )
    op.create_index(
        "ix_contratos_fecha", "contratos_historicos", ["fecha_firma"]
    )

    op.create_table(
        "participaciones_historicas",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("proceso_codigo", sa.String(80), nullable=False),
        sa.Column(
            "empresa_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("nit9", sa.String(20), nullable=True),
        sa.Column("documento_raw", sa.String(50), nullable=True),
        sa.Column("proveedor_raw", sa.String(400), nullable=True),
        sa.Column("rol", sa.String(20), nullable=False, server_default="oferente"),
        sa.Column("resultado", sa.String(20), nullable=True),
        sa.Column("entidad", sa.String(400), nullable=True),
        sa.Column("fecha_publicacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fuente", sa.String(30), nullable=False),
        sa.Column("datos_origen", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.UniqueConstraint(
            "fuente",
            "proceso_codigo",
            "documento_raw",
            "rol",
            name="ux_participacion",
        ),
    )
    op.create_index(
        "ix_participaciones_empresa",
        "participaciones_historicas",
        ["empresa_id", "fecha_publicacion"],
    )
    op.create_index(
        "ix_participaciones_proceso",
        "participaciones_historicas",
        ["proceso_codigo"],
    )

    op.create_table(
        "procesos_historicos",
        sa.Column("codigo", sa.String(80), primary_key=True),
        sa.Column("entidad", sa.String(400), nullable=True),
        sa.Column("entidad_nit", sa.String(30), nullable=True),
        sa.Column("nombre", sa.String(600), nullable=True),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column("estado", sa.String(120), nullable=True),
        sa.Column("modalidad", sa.String(140), nullable=True),
        sa.Column("fecha_publicacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fecha_cierre", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fecha_adjudicacion", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valor", sa.Numeric(20, 2), nullable=True),
        sa.Column(
            "adjudicatario_empresa_id",
            sa.BigInteger(),
            sa.ForeignKey("empresas.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("adjudicatario_raw", sa.String(400), nullable=True),
        sa.Column("nit_adjudicatario_raw", sa.String(50), nullable=True),
        sa.Column("datos_origen", postgresql.JSONB(), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )

    op.create_table(
        "historico_sincronizaciones",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("fuente", sa.String(30), nullable=False),
        sa.Column("desde", sa.Date(), nullable=True),
        sa.Column("hasta", sa.Date(), nullable=True),
        sa.Column("cursor", sa.String(40), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
        sa.Column("filas_leidas", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("filas_insertadas", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("filas_actualizadas", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("filas_omitidas", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )


def downgrade() -> None:
    op.drop_table("historico_sincronizaciones")
    op.drop_table("procesos_historicos")
    op.drop_table("participaciones_historicas")
    op.drop_table("contratos_historicos")
    op.drop_table("empresa_integrantes")
    op.drop_table("empresa_aliases")
    op.drop_table("empresas")
    op.drop_table("grupos_empresariales")
