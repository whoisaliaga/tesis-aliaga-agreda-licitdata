"""Catálogos y normalización de la fuente SECOP."""
import re
import unicodedata

ESTADO_RESUMEN_A_CODIGO = {
    "presentacion de oferta": 101,
    "fase de ofertas": 102,
    "presentacion de observaciones": 103,
    "manifestacion de interes (menor cuantia)": 104,
    "adjudicado": 105,
    "no definido": 106,
    "fase de seleccion (presentacion de ofertas)": 107,
    "proceso de ofertas": 108,
    "seleccion de ofertas (borrador)": 109,
    "clarification submission": 110,
    "estimate phase": 111,
    "fase de concurso": 112,
    "pre-calificacion de competidores": 113,
    "presentacion de oferta (precalificacion)": 114,
    "presentacion de observaciones (precalificacion)": 115,
}

MODALIDAD_A_TIPO = {
    "licitacion publica": "LIC-PUB",
    "licitacion publica acuerdo marco de precios": "LIC-AMP",
    "licitacion publica obra publica": "LIC-OBRA",
    "minima cuantia": "MIN-C",
    "seleccion abreviada de menor cuantia": "SAMC",
    "seleccion abreviada menor cuantia sin manifestacion interes": "SAMC-SI",
    "seleccion abreviada subasta inversa": "SA-SI",
    "concurso de meritos abierto": "CM",
    "concurso de meritos con precalificacion": "CM-PRE",
    "contratacion directa": "C-DIR",
    "contratacion directa (con ofertas)": "C-DIR-OF",
    "contratacion regimen especial": "R-ESP",
    "contratacion regimen especial (con ofertas)": "R-ESP-OF",
    "enajenacion de bienes con sobre cerrado": "EN-SC",
    "enajenacion de bienes con subasta": "EN-SUB",
    "solicitud de informacion a los proveedores": "SOL-INF",
    "subasta de prueba": "SUB-P",
    "no definido": "ND",
}

PLACEHOLDERS = {"", "no definido", "no adjudicado", "no aplica"}
MONEDAS = {"COP", "USD"}

_TOKEN = re.compile(r"[a-z0-9]+")


def normalizar(texto: str | None) -> str:
    if not texto:
        return ""
    descompuesto = unicodedata.normalize("NFD", str(texto).strip().lower())
    return "".join(
        caracter for caracter in descompuesto if unicodedata.category(caracter) != "Mn"
    )


def tokens(texto: str | None) -> set[str]:
    return set(_TOKEN.findall(normalizar(texto)))


def mapear_estado(estado_resumen: str | None) -> int:
    return ESTADO_RESUMEN_A_CODIGO.get(normalizar(estado_resumen), 106)


def mapear_modalidad(modalidad: str | None) -> str:
    return MODALIDAD_A_TIPO.get(normalizar(modalidad), "ND")
