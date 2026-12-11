"""Elimina el módulo histórico completo: tablas y datos.

Revision ID: 0024_elimina_historico
Revises: 0023_rol_unico_analista
Create Date: 2026-11-04

Decisión de producto: el perfil Histórico (empresas, contratos, procesos,
participaciones, curación y análisis IA histórico) se retira del producto. La
migración borra las tablas con sus datos. Es irreversible: el `downgrade` falla
a propósito en lugar de recrear tablas vacías y simular una recuperación.
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0024_elimina_historico"
down_revision: str | None = "0023_rol_unico_analista"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLAS = (
    "analisis_historico_item",
    "analisis_historico",
    "historico_curacion_eventos",
    "historico_sincronizaciones",
    "participaciones_historicas",
    "procesos_historicos",
    "contratos_historicos",
    "empresa_integrantes",
    "empresa_aliases",
    "empresas",
    "grupos_empresariales",
)


def upgrade() -> None:
    for tabla in _TABLAS:
        op.drop_table(tabla)


def downgrade() -> None:
    raise RuntimeError(
        "La eliminación del módulo histórico es irreversible: las tablas y sus "
        "datos no se pueden reconstruir con una migración."
    )
