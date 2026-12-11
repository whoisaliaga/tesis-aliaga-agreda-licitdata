"""Criterios editables del score determinístico de la vigilancia.

Revision ID: 0031_vigilancia_criterios
Revises: 0030_ia_minimax
Create Date: 2026-11-16

Tabla nueva de una sola fila (`id = 1`) con los criterios en JSONB. Se siembra
con la propuesta inicial basada en el portafolio de servicios de la empresa (nube, centro
de datos, ciberseguridad/CyberSOC, servicios gestionados y gestión de TI). El
administrador la ajusta desde Administración → Criterios de vigilancia.

Aditiva: no toca ninguna tabla existente.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0031_vigilancia_criterios"
down_revision: str | None = "0030_ia_minimax"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CRITERIOS_INICIALES = {
    "keywords": {
        "ciberseguridad": 30,
        "seguridad informatica": 25,
        "seguridad de la informacion": 20,
        "centro de operaciones de seguridad": 25,
        "soc": 15,
        "nube publica": 30,
        "nube privada": 30,
        "computacion en la nube": 25,
        "nube": 20,
        "cloud": 20,
        "centro de datos": 25,
        "datacenter": 25,
        "hosting": 15,
        "servicios gestionados": 20,
        "mesa de servicio": 20,
        "mesa de ayuda": 15,
        "gestion de servicios de ti": 20,
        "itsm": 20,
        "tercerizacion": 15,
        "outsourcing": 15,
        "sap": 20,
        "recuperacion de desastres": 20,
        "copias de respaldo": 15,
        "backup": 15,
        "infraestructura tecnologica": 15,
        "transformacion digital": 15,
        "inteligencia artificial": 15,
        "analitica de datos": 15,
        "soporte tecnico": 10,
        "licenciamiento": 10,
        "software": 10,
    },
    "exclusiones": [
        "obra civil",
        "construccion de",
        "alimentacion escolar",
        "suministro de alimentos",
        "combustible",
        "vigilancia y seguridad privada",
        "aseo y cafeteria",
        "dotacion",
        "mantenimiento de vehiculos",
        "transporte escolar",
        "medicamentos",
        "papeleria",
    ],
    "areas": [],
    "entidades": [
        "ministerio",
        "superintendencia",
        "agencia nacional",
        "departamento nacional de planeacion",
        "registraduria",
        "dian",
        "alcaldia mayor de bogota",
        "gobernacion",
    ],
    "monto_minimo": 200000000,
    "monto_maximo": None,
    "banda_baja": 30,
    "banda_alta": 80,
}


def upgrade() -> None:
    op.create_table(
        "vigilancia_criterios",
        sa.Column("id", sa.SmallInteger(), primary_key=True),
        sa.Column("criterios", postgresql.JSONB(), nullable=False),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("actualizado_por", postgresql.UUID(), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_vigilancia_criterios_unica_fila"),
    )
    tabla = sa.table(
        "vigilancia_criterios",
        sa.column("id", sa.SmallInteger()),
        sa.column("criterios", postgresql.JSONB()),
    )
    op.bulk_insert(tabla, [{"id": 1, "criterios": CRITERIOS_INICIALES}])


def downgrade() -> None:
    op.drop_table("vigilancia_criterios")
