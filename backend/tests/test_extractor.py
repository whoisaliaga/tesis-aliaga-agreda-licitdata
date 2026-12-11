"""Extracción de texto: PDF con y sin OCR, ZIP anidado y guardas."""
import io
import struct
import zipfile
import zlib

import pytest

from licitdata.modules.analisis.application import extractor as modulo
from licitdata.modules.analisis.application.extractor import ExtractorTextos
from licitdata.modules.documentos.domain.models import Documento


class PaginaFalsa:
    def __init__(self, texto: str) -> None:
        self._texto = texto

    def extract_text(self) -> str:
        return self._texto


class LectorFalso:
    def __init__(self, paginas: list[str]) -> None:
        self.pages = [PaginaFalsa(texto) for texto in paginas]


class DocumentosFalsos:
    def __init__(self, documentos: list[Documento]) -> None:
        self.documentos = documentos
        self.guardados: list[tuple[int, dict]] = []

    def pendientes_texto(self, licitacion_id: int) -> list[Documento]:
        return list(self.documentos)

    def guardar_texto(self, documento_id: int, **datos) -> None:
        self.guardados.append((documento_id, datos))


class AlmacenamientoFalso:
    def __init__(self, contenido: bytes) -> None:
        self.contenido = contenido

    def abrir(self, key: str):
        yield self.contenido


def documento(
    id: int = 1,
    extension: str | None = "pdf",
    storage_key: str | None = "docs/1.pdf",
) -> Documento:
    return Documento(
        id=id,
        licitacion_id=1,
        id_documento=f"DOC-{id}",
        nombre=f"documento-{id}.{extension}",
        descripcion=None,
        extension=extension,
        url="https://example.test/doc",
        tamano=100,
        hash=None,
        storage_key=storage_key,
        estado="listo",
        error=None,
        fecha_carga=None,
    )


def pdf_zip(entradas: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archivo:
        for nombre, contenido in entradas.items():
            archivo.writestr(nombre, contenido)
    return buffer.getvalue()


def pdf_minimo(texto: str) -> bytes:
    """PDF de una página con una fuente base: `pypdf` extrae su texto.

    Sirve para tener una entrada legible de verdad dentro de un ZIP, sin
    depender de un binario del repositorio.
    """
    contenido = f"BT /F1 18 Tf 40 700 Td ({texto}) Tj ET".encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
        b"<< /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length "
        + str(len(contenido)).encode()
        + b" >>\nstream\n"
        + contenido
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    salida = bytearray(b"%PDF-1.4\n")
    posiciones = []
    for numero, objeto in enumerate(objetos, start=1):
        posiciones.append(len(salida))
        salida += f"{numero} 0 obj\n".encode() + objeto + b"\nendobj\n"
    inicio_xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n".encode()
    salida += b"0000000000 65535 f \n"
    for posicion in posiciones:
        salida += f"{posicion:010d} 00000 n \n".encode()
    salida += (
        f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\n"
        f"startxref\n{inicio_xref}\n%%EOF\n"
    ).encode()
    return bytes(salida)


def test_extrae_texto_de_pdf_sin_ocr(monkeypatch):
    monkeypatch.setattr(
        modulo, "PdfReader", lambda _: LectorFalso(["Texto nativo del pliego " * 5])
    )
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))

    texto, metodo, paginas = extractor._pdf(b"%PDF-1.4")

    assert metodo == "pdf"
    assert paginas == 1
    assert "Texto nativo" in texto


def test_pdf_escaneado_usa_ocr(monkeypatch):
    monkeypatch.setattr(modulo, "PdfReader", lambda _: LectorFalso(["", ""]))
    monkeypatch.setattr(
        modulo, "convert_from_bytes", lambda _c, dpi=None, first_page=1, last_page=1: [f"imagen-{first_page}"]
    )
    llamadas: list[str] = []

    def ocr(imagen, lang=None, timeout=None):
        llamadas.append(lang)
        return f"texto {imagen}"

    monkeypatch.setattr(modulo, "image_to_string", ocr)
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))

    texto, metodo, paginas = extractor._pdf(b"%PDF-1.4")

    assert metodo == "ocr"
    assert paginas == 2
    assert "texto imagen-1" in texto
    assert llamadas == ["spa+eng", "spa+eng"]


def test_pdf_ilegible_conserva_texto_parcial(monkeypatch):
    monkeypatch.setattr(modulo, "PdfReader", lambda _: LectorFalso(["corto"]))

    def falla(*args, **kwargs):
        raise RuntimeError("sin poppler")

    monkeypatch.setattr(modulo, "convert_from_bytes", falla)
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))

    texto, metodo, _ = extractor._pdf(b"%PDF-1.4")

    assert texto == "corto"
    assert metodo == "pdf"


def test_pdf_ilegible_sin_texto_propaga_error(monkeypatch):
    monkeypatch.setattr(modulo, "PdfReader", lambda _: LectorFalso([""]))
    monkeypatch.setattr(
        modulo,
        "convert_from_bytes",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sin poppler")),
    )
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))

    with pytest.raises(RuntimeError):
        extractor._pdf(b"%PDF-1.4")


def test_zip_extrae_pdfs(monkeypatch):
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    monkeypatch.setattr(
        extractor,
        "_pdf",
        lambda contenido: ("contenido", "pdf", 2),
    )
    contenido = pdf_zip({"a.pdf": b"a", "carpeta/b.pdf": b"b"})

    texto, metodo, paginas = extractor._zip(contenido)

    assert metodo == "zip"
    assert paginas == 4
    assert "[a.pdf]" in texto
    assert "[carpeta/b.pdf]" in texto


def test_zip_anidado(monkeypatch):
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    monkeypatch.setattr(extractor, "_pdf", lambda contenido: ("pdf interno", "pdf", 1))
    interno = pdf_zip({"interno.pdf": b"x"})
    contenido = pdf_zip({"nivel1.zip": interno})

    texto, metodo, paginas = extractor._zip(contenido)

    assert metodo == "mixto"
    assert paginas == 1
    assert "pdf interno" in texto


def test_zip_sin_pdfs_no_soportado(monkeypatch):
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = pdf_zip({"datos.xlsx": b"x"})

    texto, metodo, paginas = extractor._zip(contenido)

    assert (texto, metodo, paginas) == ("", "no_soportado", 0)


def test_zip_rechaza_demasiadas_entradas(monkeypatch):
    monkeypatch.setattr(modulo, "_MAX_ENTRADAS_ZIP", 2)
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = pdf_zip({"a.pdf": b"a", "b.pdf": b"b", "c.pdf": b"c"})

    with pytest.raises(ValueError, match="demasiados archivos"):
        extractor._zip(contenido)


def test_zip_rechaza_descomprimido_grande(monkeypatch):
    monkeypatch.setattr(modulo, "_MAX_DESCOMPRIMIDO_ZIP", 1)
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = pdf_zip({"a.pdf": b"contenido"})

    with pytest.raises(ValueError, match="demasiado grande"):
        extractor._zip(contenido)


def zip_con_tamano_falso(datos: bytes, declarado: int) -> bytes:
    """ZIP cuya cabecera declara un tamaño menor al real (zip-bomb)."""
    crudo = bytearray(pdf_zip({"a.pdf": datos}))
    for firma, offset in ((b"PK\x03\x04", 22), (b"PK\x01\x02", 24)):
        inicio = 0
        while True:
            pos = crudo.find(firma, inicio)
            if pos < 0:
                break
            struct.pack_into("<I", crudo, pos + offset, declarado)
            inicio = pos + 4
    return bytes(crudo)


def test_zip_rechaza_entrada_que_supera_la_cota_por_entrada(monkeypatch):
    monkeypatch.setattr(modulo, "_MAX_BYTES_ENTRADA_ZIP", 4)
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = pdf_zip({"a.pdf": b"contenido"})

    with pytest.raises(ValueError, match="tamaño máximo"):
        extractor._zip(contenido)


def test_zip_rechaza_bomb_con_tamano_declarado_enorme():
    """El ZIP bomb declara un tamaño enorme: se rechaza sin materializarlo."""
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = zip_con_tamano_falso(b"contenido", 2 * 1024 * 1024 * 1024)

    with pytest.raises(ValueError, match="tamaño máximo"):
        extractor._zip(contenido)


def test_zip_no_extrae_una_entrada_que_miente_sobre_su_tamano():
    """Si la cabecera miente, la entrada no aporta texto al documento.

    La lectura sigue acotada: la entrada maliciosa no se materializa y el
    resto del archivo se puede leer.
    """
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = zip_con_tamano_falso(b"X" * (1 << 20), 16)

    texto, metodo, _paginas = extractor._zip(contenido)

    assert "XXXX" not in texto
    assert texto == ""
    assert metodo == "no_soportado"


def test_el_texto_del_zip_se_trunca_en_el_tope(monkeypatch):
    """El texto acumulado del archivo no puede crecer sin límite.

    Sin tope, un archivo con muchas entradas legibles suma el texto de todas
    ellas y la unión final duplica esa memoria en el proceso de la API.
    """
    monkeypatch.setattr(modulo, "_MAX_CARACTERES_ZIP", 20)
    monkeypatch.setattr(
        modulo, "PdfReader", lambda _: LectorFalso(["Texto del pliego"])
    )
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = pdf_zip({"a.pdf": b"contenido"})

    texto, metodo, _paginas = extractor._zip(contenido)

    assert len(texto) <= 20
    assert texto.startswith("[a.pdf]")


def test_una_entrada_ilegible_no_tira_el_resto_del_zip(monkeypatch):
    """Una entrada que no se puede leer no tira el texto de las demás."""
    monkeypatch.setattr(
        modulo, "PdfReader", lambda _: LectorFalso(["Texto del pliego"])
    )
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = pdf_zip({"a.pdf": b"contenido", "b.pdf": b"contenido"})

    original = ExtractorTextos._leer_entrada

    def leer(archivo, info):
        if info.filename == "a.pdf":
            raise zlib.error("datos corruptos")
        return original(archivo, info)

    monkeypatch.setattr(ExtractorTextos, "_leer_entrada", staticmethod(leer))

    texto, _metodo, _paginas = extractor._zip(contenido)

    assert "a.pdf: no legible" in texto
    assert "b.pdf" in texto


def test_un_pdf_ilegible_no_aborta_el_zip():
    """Una entrada PDF corrupta no puede tirar el texto de las demás.

    El PDF se aísla como los formatos de oficina: una entrada ilegible se
    marca y el resto del archivo se sigue leyendo.
    """
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))
    contenido = pdf_zip(
        {
            "bueno.pdf": pdf_minimo(
                "Texto legitimo que deberia sobrevivir dentro del archivo"
            ),
            "roto.pdf": b"%PDF-1.7 corrupto y sin estructura",
        }
    )

    texto, metodo, paginas = extractor._zip(contenido)

    assert "Texto legitimo que deberia sobrevivir" in texto
    assert "bueno.pdf" in texto
    assert "roto.pdf: no legible" in texto
    assert metodo == "zip"
    assert paginas == 1


class ArchivoFalso:
    """Entrega más bytes de los declarados, como haría un ZIP malicioso."""

    def open(self, info):
        return io.BytesIO(b"x" * 100)


def test_leer_entrada_aborta_si_entrega_mas_de_lo_declarado():
    info = zipfile.ZipInfo("a.pdf")
    info.file_size = 10

    with pytest.raises(ValueError, match="tamaño declarado"):
        ExtractorTextos._leer_entrada(ArchivoFalso(), info)


def test_extension_no_soportada():
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))

    assert extractor._extraer("doc", b"contenido") == ("", "no_soportado", 0)
    assert extractor._extraer(None, b"contenido") == ("", "no_soportado", 0)


def test_extraer_pendientes_guarda_texto_y_hash(monkeypatch):
    documentos = DocumentosFalsos([documento(1), documento(2)])
    extractor = ExtractorTextos(documentos, AlmacenamientoFalso(b"datos"))
    monkeypatch.setattr(
        extractor,
        "_extraer",
        lambda extension, contenido: ("texto extraído", "pdf", 3),
    )

    resultado = extractor.extraer_pendientes(1)

    assert resultado == {"extraidos": 2, "errores": 0}
    assert len(documentos.guardados) == 2
    _, datos = documentos.guardados[0]
    assert datos["metodo"] == "pdf"
    assert datos["paginas"] == 3
    assert datos["texto_hash"]


def test_extraer_pendientes_reporta_sin_texto(monkeypatch):
    documentos = DocumentosFalsos([documento(1)])
    extractor = ExtractorTextos(documentos, AlmacenamientoFalso(b"datos"))
    monkeypatch.setattr(extractor, "_extraer", lambda *a: ("", "no_soportado", 0))

    resultado = extractor.extraer_pendientes(1)

    assert resultado == {"extraidos": 0, "errores": 1}
    _, datos = documentos.guardados[0]
    assert datos["metodo"] == "sin_texto"
    assert datos["error"] == "Sin texto extraíble"


def test_extraer_pendientes_registra_error_sin_abortar(monkeypatch):
    documentos = DocumentosFalsos([documento(1), documento(2)])
    extractor = ExtractorTextos(documentos, AlmacenamientoFalso(b"datos"))
    llamadas = {"veces": 0}

    def extraer(extension, contenido):
        llamadas["veces"] += 1
        if llamadas["veces"] == 1:
            raise RuntimeError("pdf corrupto")
        return "ok", "pdf", 1

    monkeypatch.setattr(extractor, "_extraer", extraer)

    resultado = extractor.extraer_pendientes(1)

    assert resultado == {"extraidos": 1, "errores": 1}
    assert documentos.guardados[0][1]["metodo"] == "error"
    assert "pdf corrupto" in documentos.guardados[0][1]["error"]
    assert documentos.guardados[1][1]["metodo"] == "pdf"


def test_extrae_texto_de_xlsx():
    from openpyxl import Workbook

    libro = Workbook()
    hoja = libro.active
    hoja.title = "Riesgos"
    hoja.append(["Riesgo", "Probabilidad"])
    hoja.append(["Plazo", "Alta"])
    buffer = io.BytesIO()
    libro.save(buffer)
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))

    texto, metodo, hojas = extractor._extraer("xlsx", buffer.getvalue())

    assert metodo == "xlsx"
    assert hojas == 1
    assert "Plazo | Alta" in texto


def test_extrae_texto_de_docx():
    from docx import Document

    documento = Document()
    documento.add_paragraph("Requisitos habilitantes del proceso")
    tabla = documento.add_table(rows=1, cols=2)
    tabla.rows[0].cells[0].text = "Plazo"
    tabla.rows[0].cells[1].text = "30 días"
    buffer = io.BytesIO()
    documento.save(buffer)
    extractor = ExtractorTextos(DocumentosFalsos([]), AlmacenamientoFalso(b""))

    texto, metodo, _ = extractor._extraer("docx", buffer.getvalue())

    assert metodo == "docx"
    assert "Requisitos habilitantes" in texto
    assert "Plazo | 30 días" in texto


def test_documentos_duplicados_se_extraen_una_sola_vez(monkeypatch):
    from dataclasses import replace

    originales = [
        replace(documento(id=1), hash="abc", tamano=500),
        replace(documento(id=2), hash="abc", tamano=500),
    ]
    docs = DocumentosFalsos(originales)
    extractor = ExtractorTextos(docs, AlmacenamientoFalso(b"x"))
    llamadas: list[int] = []

    def extraer(self, extension, contenido):
        llamadas.append(1)
        return "texto del pliego", "ocr", 3

    monkeypatch.setattr(ExtractorTextos, "_extraer", extraer)

    resultado = extractor.extraer_pendientes(1)

    assert len(llamadas) == 1
    assert resultado == {"extraidos": 2, "errores": 0}
    assert {id_ for id_, _ in docs.guardados} == {1, 2}


def test_procesa_primero_los_documentos_livianos(monkeypatch):
    from dataclasses import replace

    docs = DocumentosFalsos(
        [replace(documento(id=1), tamano=9_000), replace(documento(id=2), tamano=10)]
    )
    extractor = ExtractorTextos(docs, AlmacenamientoFalso(b"x"))
    monkeypatch.setattr(ExtractorTextos, "_extraer", lambda self, e, c: ("t", "pdf", 1))

    extractor.extraer_pendientes(1)

    assert [id_ for id_, _ in docs.guardados] == [2, 1]


def test_la_extraccion_se_publica_en_las_metricas(monkeypatch):
    """Cada extracción informa su método: el OCR y el PDF no se mezclan."""
    from licitdata.shared.metrics import DOCUMENTOS_EXTRACCION

    DOCUMENTOS_EXTRACCION.clear()
    documentos = DocumentosFalsos([documento(1)])
    extractor = ExtractorTextos(documentos, AlmacenamientoFalso(b"datos"))
    monkeypatch.setattr(
        extractor,
        "_extraer",
        lambda extension, contenido: ("texto extraído", "pdf", 3),
    )

    extractor.extraer_pendientes(1)

    muestras = {
        muestra.labels["metodo"]: muestra.value
        for muestra in DOCUMENTOS_EXTRACCION.collect()[0].samples
        if muestra.name.endswith("_total")
    }
    assert muestras.get("pdf") == 1


def test_leer_entrada_respeta_el_tope_de_materializacion(monkeypatch):
    """El tope lo impone la lectura, no la cabecera del ZIP."""
    monkeypatch.setattr(modulo, "_MAX_BYTES_ENTRADA_ZIP", 4)
    info = zipfile.ZipInfo("a.pdf")
    info.file_size = 1024 * 1024

    with pytest.raises(ValueError, match="tamaño máximo"):
        ExtractorTextos._leer_entrada(ArchivoFalso(), info)
