"""API keys de IA cargadas desde la interfaz, una por proveedor.

Revision ID: 0032_ia_claves
Revises: 0031_vigilancia_criterios
Create Date: 2026-11-16

Modelo híbrido: si la variable del `.env` del proveedor está cargada, manda
esa; si no, se usa la key guardada aquí, cifrada con `SECRETS_KEY`. Solo un
superadmin la escribe, y solo después de validarla contra el proveedor.

Aditiva: no toca ninguna tabla existente.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0032_ia_claves"
down_revision: str | None = "0031_vigilancia_criterios"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ia_claves",
        sa.Column("proveedor", sa.String(40), primary_key=True),
        sa.Column("api_key_cifrada", sa.Text(), nullable=False),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("actualizado_por", postgresql.UUID(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("ia_claves")
