"""Mapeo de filas SODA y clasificación de áreas."""
import pytest

from licitdata.modules.ingesta.application.clasificador import ClasificadorAreas
from licitdata.modules.ingesta.application.mapper import (
    limpiar_decimal,
    limpiar_entero,
    mapear_proceso,
    parsear_fecha,
)


def fila(**overrides) -> dict:
    base = {
        "id_del_proceso": "CO1.REQ.1",
        "nombre_del_procedimiento": "Servicios de nube",
        "descripci_n_del_procedimiento": "Servicios en la nube para la entidad",
        "estado_resumen": "Presentación de oferta",
        "modalidad_de_contratacion": "Contratación directa",
        "entidad": "ALCALDIA DE PRUEBA",
        "nit_entidad": "900123",
        "precio_base": "1000.50",
        "moneda": None,
        "fecha_de_publicacion_del": "2026-01-01T00:00:00.000",
        "fecha_de_recepcion_de": None,
        "departamento_entidad": "Antioquia",
        "ciudad_entidad": "Medellín",
        "urlproceso": {"url": "https://example.test/proceso"},
        "referencia_del_proceso": "REF-1",
        "proveedores_que_manifestaron": "3",
        "visualizaciones_del": "10",
    }
    base.update(overrides)
    return base


DEPARTAMENTOS = {"antioquia": "05"}


class TestMapper:
    def test_mapea_campos(self):
        proceso = mapear_proceso(fila(), DEPARTAMENTOS)

        assert proceso.codigo_externo == "CO1.REQ.1"
        assert proceso.estado_codigo == 101
        assert proceso.tipo_codigo == "C-DIR"
        assert proceso.moneda_iso == "COP"
        assert str(proceso.monto_estimado) == "1000.50"
        assert proceso.fecha_publicacion.utcoffset().total_seconds() == -5 * 3600
        assert proceso.departamento_codigo == "05"
        assert proceso.url_proceso == "https://example.test/proceso"
        assert proceso.manifestaciones_count == 3
        assert proceso.visualizaciones == 10
        assert proceso.datos_origen["id_del_proceso"] == "CO1.REQ.1"

    def test_mapea_campos_de_oportunidad(self):
        proceso = mapear_proceso(
            fila(
                id_del_portafolio="CO1.BDOS.1",
                adjudicado="Si",
                estado_del_procedimiento="Publicado",
                respuestas_al_procedimiento="4",
                proveedores_unicos_con="3",
                fecha_de_ultima_publicaci="2026-01-10T00:00:00.000",
                numero_de_lotes="2",
                duracion="12",
                unidad_de_duracion="mes",
                justificaci_n_modalidad_de="Regla aplicable",
                nombre_del_adjudicador="Adjudicador X",
            ),
            DEPARTAMENTOS,
        )

        assert proceso.id_portafolio == "CO1.BDOS.1"
        assert proceso.adjudicado is True
        assert proceso.estado_procedimiento == "Publicado"
        assert proceso.respuestas_count == 4
        assert proceso.proveedores_unicos_count == 3
        assert proceso.fecha_ultima_publicacion is not None
        assert proceso.numero_lotes == 2
        assert proceso.duracion == 12
        assert proceso.unidad_duracion == "mes"
        assert proceso.justificacion_modalidad == "Regla aplicable"
        assert proceso.nombre_adjudicador == "Adjudicador X"

    def test_estado_y_modalidad_desconocidos(self):
        proceso = mapear_proceso(
            fila(estado_resumen="Raro", modalidad_de_contratacion="Otra"), DEPARTAMENTOS
        )

        assert proceso.estado_codigo == 106
        assert proceso.tipo_codigo == "ND"

    def test_departamento_desconocido(self):
        proceso = mapear_proceso(fila(departamento_entidad="Narnia"), DEPARTAMENTOS)

        assert proceso.departamento_codigo is None

    def test_fila_invalida(self):
        with pytest.raises(ValueError):
            mapear_proceso(fila(id_del_proceso=None), DEPARTAMENTOS)

    def test_moneda_no_soportada_cae_a_cop(self):
        assert mapear_proceso(fila(moneda="EUR"), DEPARTAMENTOS).moneda_iso == "COP"
        assert mapear_proceso(fila(moneda="USD"), DEPARTAMENTOS).moneda_iso == "USD"

    def test_placeholders(self):
        assert limpiar_decimal("0") is None
        assert limpiar_decimal("No definido") is None
        assert limpiar_entero("5.0") == 5
        assert limpiar_entero("basura") == 0
        assert parsear_fecha("No definido") is None


class TestClasificador:
    def test_coincide_por_tokens(self):
        clasificador = ClasificadorAreas(
            [(1, ["nube", "cloud"]), (2, ["ciberseguridad"])]
        )

        assert clasificador.clasificar("Servicios en la NUBE") == [1]
        assert clasificador.clasificar("Ciberseguridad gestionada") == [2]

    def test_no_confunde_subcadenas(self):
        clasificador = ClasificadorAreas([(2, ["ia"])])

        assert clasificador.clasificar("compañía de servicios") == []
        assert clasificador.clasificar("soluciones de IA") == [2]

    def test_frase_multipalabra_exige_todos_los_tokens(self):
        clasificador = ClasificadorAreas([(3, ["servicios en la nube"])])

        assert clasificador.clasificar("servicios en la nube") == [3]
        assert clasificador.clasificar("servicios de nube") == []

    def test_texto_vacio(self):
        assert ClasificadorAreas([(1, ["nube"])]).clasificar("") == []
