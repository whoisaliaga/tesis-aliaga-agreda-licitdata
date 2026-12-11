"""Clasificación heurística de áreas de negocio por tokens."""
from ..domain.catalogos_secop import tokens


class ClasificadorAreas:
    def __init__(self, areas: list[tuple[int, list[str]]]) -> None:
        self._areas = [
            (codigo, [tokens(palabra) for palabra in palabras if tokens(palabra)])
            for codigo, palabras in areas
        ]

    def clasificar(self, texto: str) -> list[int]:
        palabras_texto = tokens(texto)
        if not palabras_texto:
            return []

        resultado: list[int] = []
        for codigo, palabras_clave in self._areas:
            if any(clave and clave <= palabras_texto for clave in palabras_clave):
                resultado.append(codigo)
        return resultado
