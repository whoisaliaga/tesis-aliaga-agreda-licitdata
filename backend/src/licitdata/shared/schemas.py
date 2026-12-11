"""Modelos del contrato público que comparten varios módulos.

El envelope de error es único en toda la aplicación (ver
`licitdata.shared.errors.error_body`): `{"error": {"code", "message", "details"}}`.
Declararlo como modelo permite que el contrato publicado describa el cuerpo que
el servidor devuelve de verdad, y no un `204` sin cuerpo.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ErrorDetail(BaseModel):
    """Detalle de un error."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    code: str
    message: str
    details: object | None = None
    correlation_id: str | None = None


class ErrorOut(BaseModel):
    """Envoltorio uniforme de error."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    error: ErrorDetail
