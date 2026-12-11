"""Elimina el rol `usuario`; `analista` pasa a ser el rol base.

Revision ID: 0023_rol_unico_analista
Revises: 0022_ingesta_cola
Create Date: 2026-11-04

Los usuarios existentes con rol `usuario` se migran a `analista`. La vuelta
atrás restaura la restricción de cuatro roles, pero no puede distinguir qué
filas eran `usuario`: la decisión de producto es unidireccional.
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0023_rol_unico_analista"
down_revision: str | None = "0022_ingesta_cola"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE usuarios SET rol = 'analista' WHERE rol = 'usuario'")
    op.drop_constraint("ck_usuarios_rol", "usuarios", type_="check")
    op.create_check_constraint(
        "ck_usuarios_rol",
        "usuarios",
        "rol IN ('superadmin', 'admin', 'analista')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_usuarios_rol", "usuarios", type_="check")
    op.create_check_constraint(
        "ck_usuarios_rol",
        "usuarios",
        "rol IN ('superadmin', 'admin', 'analista', 'usuario')",
    )
