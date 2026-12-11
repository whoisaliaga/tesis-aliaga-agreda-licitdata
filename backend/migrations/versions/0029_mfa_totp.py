"""Segundo factor TOTP para roles privilegiados.

Revision ID: 0029_mfa_totp
Revises: 0028_vigilancia_oportunidades
Create Date: 2026-11-11

Aditiva: dos columnas en `usuarios`. `mfa_secret_cifrado` guarda el secreto
cifrado (Fernet/HKDF, igual que la API key de IA) y `mfa_habilitado` marca si
el segundo factor está activo. El secreto se guarda aunque el MFA esté
pendiente de confirmación, para poder verificarlo antes de habilitarlo.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0029_mfa_totp"
down_revision: str | None = "0028_vigilancia_oportunidades"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "usuarios", sa.Column("mfa_secret_cifrado", sa.Text(), nullable=True)
    )
    op.add_column(
        "usuarios",
        sa.Column(
            "mfa_habilitado", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("usuarios", "mfa_habilitado")
    op.drop_column("usuarios", "mfa_secret_cifrado")
