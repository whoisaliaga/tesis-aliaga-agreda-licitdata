"""Transformación de filas SODA al modelo de ingesta."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from ..domain.catalogos_secop import (
    MONEDAS,
    mapear_estado,
    mapear_modalidad,
    normalizar,
)
from ..domain.models import Proceso

_FECHA_VACIA = {"", "no definido", "no aplica"}
_BOGOTA = ZoneInfo("America/Bogota")


def acortar(valor, largo: int = 100) -> str | None:
    """Limpia y recorta al ancho de la columna para no abortar el lote."""
    texto = limpiar(valor)
    return texto[:largo] if texto else texto


def limpiar(valor) -> str | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto or normalizar(texto) in _FECHA_VACIA:
        return None
    return texto


def limpiar_entero(valor) -> int:
    limpio = limpiar(valor)
    if limpio is None:
        return 0
    try:
        return int(float(limpio))
    except (TypeError, ValueError):
        return 0


def limpiar_decimal(valor) -> Decimal | None:
    limpio = limpiar(valor)
    if limpio is None:
        return None
    try:
        numero = Decimal(limpio.replace(",", ""))
    except (InvalidOperation, ValueError):
        return None
    return numero if numero != 0 else None


def parsear_fecha(valor) -> datetime | None:
    limpio = limpiar(valor)
    if limpio is None:
        return None
    texto = limpio.replace("Z", "+00:00")
    if "." in texto:
        cabeza, _, resto = texto.partition(".")
        sufijo = ""
        for marca in ("+", "-"):
            if marca in resto:
                sufijo = resto[resto.index(marca) :]
                break
        texto = f"{cabeza}{sufijo}"
    try:
        fecha = datetime.fromisoformat(texto)
    except ValueError:
        return None
    return fecha if fecha.tzinfo else fecha.replace(tzinfo=_BOGOTA)


def _booleano(valor) -> bool | None:
    texto = normalizar(valor)
    if texto == "si":
        return True
    if texto == "no":
        return False
    return None


def _url(valor) -> str | None:
    if isinstance(valor, dict):
        return limpiar(valor.get("url"))
    return limpiar(valor)


def mapear_proceso(
    fila: dict,
    departamentos: dict[str, str],
    area_codigos: list[int] | None = None,
) -> Proceso:
    codigo = limpiar(fila.get("id_del_proceso"))
    nombre = limpiar(fila.get("nombre_del_procedimiento"))
    if not codigo or not nombre:
        raise ValueError("Fila sin id_del_proceso o nombre_del_procedimiento")

    moneda = limpiar(fila.get("moneda")) or "COP"
    if moneda.upper() not in MONEDAS:
        moneda = "COP"

    departamento = limpiar(fila.get("departamento_entidad"))
    departamento_codigo = departamentos.get(normalizar(departamento)) if departamento else None

    return Proceso(
        codigo_externo=codigo[:50],
        nombre=nombre[:500],
        descripcion=limpiar(fila.get("descripci_n_del_procedimiento")),
        organismo=limpiar(fila.get("entidad")),
        nit_entidad=limpiar(fila.get("nit_entidad")),
        estado_codigo=mapear_estado(fila.get("estado_resumen")),
        tipo_codigo=mapear_modalidad(fila.get("modalidad_de_contratacion")),
        moneda_iso=moneda.upper(),
        monto_estimado=limpiar_decimal(fila.get("precio_base")),
        fecha_publicacion=parsear_fecha(fila.get("fecha_de_publicacion_del")),
        fecha_cierre=parsear_fecha(fila.get("fecha_de_recepcion_de")),
        fecha_adjudicacion=parsear_fecha(fila.get("fecha_adjudicacion")),
        departamento_codigo=departamento_codigo,
        ciudad=limpiar(fila.get("ciudad_entidad")),
        url_proceso=_url(fila.get("urlproceso")),
        id_portafolio=limpiar(fila.get("id_del_portafolio")),
        referencia_proceso=acortar(fila.get("referencia_del_proceso")),
        codigo_unspsc=limpiar(fila.get("codigo_principal_de_categoria")),
        nombre_proveedor_adjudicado=limpiar(fila.get("nombre_del_proveedor")),
        nit_proveedor_adjudicado=limpiar(fila.get("nit_del_proveedor_adjudicado")),
        valor_adjudicado=limpiar_decimal(fila.get("valor_total_adjudicacion")),
        fase=acortar(fila.get("fase")),
        tipo_contrato=acortar(fila.get("tipo_de_contrato")),
        adjudicado=_booleano(fila.get("adjudicado")),
        estado_procedimiento=limpiar(fila.get("estado_del_procedimiento")),
        manifestaciones_count=limpiar_entero(fila.get("proveedores_que_manifestaron")),
        respuestas_count=limpiar_entero(fila.get("respuestas_al_procedimiento")),
        proveedores_unicos_count=limpiar_entero(fila.get("proveedores_unicos_con")),
        visualizaciones=limpiar_entero(fila.get("visualizaciones_del")),
        fecha_ultima_publicacion=parsear_fecha(fila.get("fecha_de_ultima_publicaci")),
        numero_lotes=limpiar_entero(fila.get("numero_de_lotes")) or None,
        duracion=limpiar_entero(fila.get("duracion")) or None,
        unidad_duracion=limpiar(fila.get("unidad_de_duracion")),
        justificacion_modalidad=limpiar(fila.get("justificaci_n_modalidad_de")),
        nombre_adjudicador=limpiar(fila.get("nombre_del_adjudicador")),
        area_codigos=area_codigos or [],
        datos_origen=fila,
    )


def texto_para_areas(proceso: Proceso) -> str:
    return " ".join(
        parte
        for parte in (proceso.nombre, proceso.descripcion, proceso.organismo)
        if parte
    )
