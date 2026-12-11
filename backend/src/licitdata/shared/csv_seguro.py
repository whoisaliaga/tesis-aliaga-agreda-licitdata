"""Celdas seguras para exportaciones CSV (CSV injection).

Excel y LibreOffice ejecutan el contenido de una celda que empieza por `=`,
`+`, `-` o `@`. Prefijar con apóstrofo neutraliza la fórmula sin alterar el
valor que ve el usuario.
"""

PREFIJOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def celda_segura(valor: object) -> object:
    """Devuelve el valor neutralizado si puede interpretarse como fórmula."""
    if isinstance(valor, str) and valor.startswith(PREFIJOS_FORMULA):
        return f"'{valor}"
    return valor
