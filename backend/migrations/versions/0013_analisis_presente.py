"""Análisis Presente, catálogo de servicios y texto de documentos.

Revision ID: 0013_analisis_presente
Revises: 0012_perfil
Create Date: 2026-10-25
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013_analisis_presente"
down_revision: str | None = "0012_perfil"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


SERVICIOS = [
    ("Digital", "Microsoft Dynamics 365", "CRM y ERP de Microsoft", ["dynamics", "crm", "erp"]),
    ("Digital", "AI Automation", "Automatización con inteligencia artificial", ["automatización", "ia", "rpa", "procesos"]),
    ("Digital", "Agile Transformation", "Transformación ágil", ["agile", "scrum", "transformación"]),
    ("Digital", "Datos & IA", "Ciencia de datos e inteligencia artificial", ["datos", "inteligencia artificial", "machine learning", "analítica", "business intelligence", "big data"]),
    ("Digital", "Data Solutions", "Ingeniería y plataformas de datos", ["data engineering", "data lake", "data warehouse", "etl"]),
    ("Digital", "Athena", "Plataforma de datos e IA", ["athena", "plataforma datos"]),
    ("Digital", "RPA & Automation", "Automatización robótica de procesos", ["rpa", "automatización robótica"]),
    ("Digital", "Skill as a Service", "Equipos tecnológicos bajo demanda", ["outsourcing", "equipo", "talento"]),
    ("Digital", "SAP Solutions", "Implementación y soporte SAP", ["sap", "erp"]),
    ("Digital", "IoT & Smart Systems", "Internet de las cosas", ["iot", "sensores", "smart"]),
    ("Digital", "Digital Workplace", "Puesto de trabajo digital", ["digital workplace", "microsoft 365", "colaboración"]),
    ("Digital", "Workflow", "Gestión de flujos de trabajo", ["workflow", "bpm", "flujos"]),
    ("Digital", "ITSM (Sensr)", "Gestión de servicios TI", ["itsm", "mesa de ayuda", "service desk"]),
    ("Digital", "Antifraude y Crédito (Decisions)", "Decisiones y antifraude", ["antifraude", "crédito", "riesgo"]),
    ("Digital", "APIs & Conectores", "Integración mediante APIs", ["api", "integración", "conectores"]),
    ("Cloud", "Microsoft 365", "Productividad en la nube", ["microsoft 365", "office 365", "correo"]),
    ("Cloud", "Private Cloud", "Nube privada", ["cloud privado", "nube privada", "private cloud"]),
    ("Cloud", "Public Cloud", "Nube pública", ["cloud público", "nube pública", "aws", "azure", "gcp"]),
    ("Cloud", "Hybrid Cloud", "Nube híbrida", ["cloud híbrido", "nube híbrida", "hybrid cloud"]),
    ("Cloud", "Cloud Services", "Servicios gestionados de nube", ["cloud", "nube", "migración", "infraestructura"]),
    ("Cloud", "OneCloud", "Plataforma multicloud", ["multicloud", "onecloud", "gestión cloud"]),
    ("Cloud", "GPU for AI", "Cómputo GPU para IA", ["gpu", "inteligencia artificial", "entrenamiento"]),
    ("Ciberseguridad", "Defense", "Defensa gestionada", ["ciberdefensa", "defense"]),
    ("Ciberseguridad", "SOC", "Centro de operaciones de seguridad", ["soc", "monitoreo", "siem", "seguridad"]),
    ("Ciberseguridad", "DevSecOps", "Seguridad en el ciclo de desarrollo", ["devsecops", "seguridad", "desarrollo"]),
    ("Ciberseguridad", "GRC", "Gobierno, riesgo y cumplimiento", ["grc", "cumplimiento", "riesgo", "iso 27001"]),
    ("Ciberseguridad", "TVM", "Gestión de amenazas y vulnerabilidades", ["vulnerabilidades", "amenazas", "pentesting"]),
    ("Ciberseguridad", "IAM", "Gestión de identidades y accesos", ["iam", "identidad", "acceso", "mfa"]),
    ("Ciberseguridad", "MDR", "Detección y respuesta gestionada", ["mdr", "detección", "respuesta"]),
    ("Ciberseguridad", "Red Team", "Pruebas de adversario", ["red team", "ethical hacking", "pentesting"]),
    ("Ciberseguridad", "MSS", "Servicios gestionados de seguridad", ["mss", "seguridad gestionada"]),
    ("Ciberseguridad", "Gestión de Crisis", "Respuesta a incidentes", ["crisis", "incidentes", "forense"]),
    ("Servicios Gestionados", "Mainframe", "Operación mainframe", ["mainframe", "cobol", "host"]),
    ("Servicios Gestionados", "Techfin", "Servicios financieros y tecnológicos", ["fintech", "techfin", "pagos"]),
    ("Servicios Gestionados", "People", "Gestión de personas y nómina", ["people", "nómina", "rrhh"]),
    ("Servicios Gestionados", "ECM", "Gestión de contenido empresarial", ["ecm", "documentos", "gestión documental"]),
    ("Servicios Gestionados", "EDI", "Intercambio electrónico de datos", ["edi", "intercambio", "facturación electrónica"]),
]


def upgrade() -> None:
    op.create_table(
        "catalogo_servicios",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("linea", sa.String(60), nullable=False),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("descripcion", sa.Text(), nullable=True),
        sa.Column(
            "palabras_clave",
            sa.ARRAY(sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::text[]"),
        ),
        sa.Column("fuente_url", sa.String(300), nullable=True),
        sa.UniqueConstraint("linea", "nombre", name="ux_catalogo_servicio"),
    )
    tabla = sa.table(
        "catalogo_servicios",
        sa.column("linea", sa.String),
        sa.column("nombre", sa.String),
        sa.column("descripcion", sa.Text),
        sa.column("palabras_clave", sa.ARRAY(sa.Text)),
        sa.column("fuente_url", sa.String),
    )
    op.bulk_insert(
        tabla,
        [
            {
                "linea": linea,
                "nombre": nombre,
                "descripcion": descripcion,
                "palabras_clave": palabras,
                "fuente_url": None,
            }
            for linea, nombre, descripcion, palabras in SERVICIOS
        ],
    )

    op.create_table(
        "analisis_presente",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "licitacion_id",
            sa.BigInteger(),
            sa.ForeignKey("licitaciones.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("perfil", sa.String(20), nullable=False, server_default="presente"),
        sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
        sa.Column("input_hash", sa.String(64), nullable=True),
        sa.Column(
            "solicitado_por",
            sa.Uuid(),
            sa.ForeignKey("usuarios.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("contexto", postgresql.JSONB(), nullable=True),
        sa.Column("resultado", postgresql.JSONB(), nullable=True),
        sa.Column("resumen", sa.Text(), nullable=True),
        sa.Column("recomendacion", sa.String(20), nullable=True),
        sa.Column("confianza", sa.SmallInteger(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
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
        sa.UniqueConstraint("licitacion_id", "perfil", name="ux_analisis_licitacion_perfil"),
        sa.CheckConstraint(
            "estado IN ('pendiente','recopilando','analizando','listo','error','sin_ia')",
            name="ck_analisis_estado",
        ),
        sa.CheckConstraint("perfil IN ('presente','historico')", name="ck_analisis_perfil"),
    )
    op.create_index(
        "ix_analisis_estado", "analisis_presente", ["estado", "updated_at"]
    )

    op.add_column("licitaciones_documentos", sa.Column("texto", sa.Text(), nullable=True))
    op.add_column(
        "licitaciones_documentos", sa.Column("texto_metodo", sa.String(20), nullable=True)
    )
    op.add_column(
        "licitaciones_documentos", sa.Column("texto_paginas", sa.Integer(), nullable=True)
    )
    op.add_column(
        "licitaciones_documentos",
        sa.Column("texto_hash", sa.String(32), nullable=True),
    )
    op.add_column(
        "licitaciones_documentos",
        sa.Column("texto_extraido_en", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "licitaciones_documentos", sa.Column("texto_error", sa.Text(), nullable=True)
    )


def downgrade() -> None:
    for columna in (
        "texto_error",
        "texto_extraido_en",
        "texto_hash",
        "texto_paginas",
        "texto_metodo",
        "texto",
    ):
        op.drop_column("licitaciones_documentos", columna)
    op.drop_table("analisis_presente")
    op.drop_table("catalogo_servicios")
