"""Extracción de texto de documentos: PDF, OCR y ZIP."""
import hashlib
import io
import logging
import time
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from docx import Document as DocumentoWord
from openpyxl import load_workbook
from pdf2image import convert_from_bytes
from pypdf import PdfReader
from pytesseract import image_to_string

from licitdata.modules.documentos.application.ports import DocumentosRepository
from licitdata.shared.metrics import DOCUMENTOS_DURACION, DOCUMENTOS_EXTRACCION
from licitdata.shared.storage import Almacenamiento

logger = logging.getLogger("licitdata.analisis.extractor")

_MAX_ENTRADAS_ZIP = 1000
# El proceso de la API tiene un límite de memoria de 768 MiB: materializar más
# que esto puede tumbar el contenedor (zip-bomb). Hay cota por entrada y total.
_MAX_BYTES_ENTRADA_ZIP = 64 * 1024 * 1024
_MAX_DESCOMPRIMIDO_ZIP = 192 * 1024 * 1024
# Tope del texto acumulado del archivo: sin él, un archivo con muchas
# entradas legibles suma el texto de todas ellas y la unión final duplica
# esa memoria. Cuatro millones de caracteres sobran para el análisis y
# mantienen el pico de memoria del proceso acotado.
_MAX_CARACTERES_ZIP = 4_000_000
_MAX_PROFUNDIDAD_ZIP = 2
_MIN_TEXTO_PDF = 50
_MAX_PAGINAS_OCR = 60
_DPI_OCR = 150
_HILOS_OCR = 3
_TIMEOUT_OCR_PAGINA = 60
_MAX_FILAS_XLSX = 5000
_MAX_CARACTERES_XLSX = 200_000


class ExtractorTextos:
    def __init__(
        self, documentos: DocumentosRepository, almacenamiento: Almacenamiento
    ) -> None:
        self._documentos = documentos
        self._almacenamiento = almacenamiento
        self._latido: Callable[[], None] = lambda: None

    def extraer_pendientes(
        self, licitacion_id: int, latido: Callable[[], None] | None = None
    ) -> dict:
        self._latido = latido or (lambda: None)
        extraidos = errores = 0
        vistos: dict[str, tuple[str, str, int, str | None]] = {}
        pendientes = sorted(
            self._documentos.pendientes_texto(licitacion_id), key=lambda d: d.tamano or 0
        )
        for documento in pendientes:
            self._latido()
            try:
                previo = vistos.get(documento.hash) if documento.hash else None
                if previo is not None:
                    texto, metodo, paginas, texto_hash = previo
                    self._documentos.guardar_texto(
                        documento.id,
                        texto=texto,
                        metodo=metodo,
                        paginas=paginas,
                        texto_hash=texto_hash,
                    )
                    extraidos += 1
                    continue
                contenido = b"".join(
                    self._almacenamiento.abrir(documento.storage_key or "")
                )
                inicio = time.perf_counter()
                texto, metodo, paginas = self._extraer(documento.extension, contenido)
                DOCUMENTOS_DURACION.labels(metodo).observe(time.perf_counter() - inicio)
                DOCUMENTOS_EXTRACCION.labels(metodo).inc()
                if not texto.strip():
                    self._documentos.guardar_texto(
                        documento.id,
                        texto="",
                        metodo="sin_texto",
                        paginas=paginas,
                        texto_hash=None,
                        error="Sin texto extraíble",
                    )
                    errores += 1
                    continue
                texto_hash = hashlib.sha256(texto.encode("utf-8")).hexdigest()[:32]
                self._documentos.guardar_texto(
                    documento.id,
                    texto=texto,
                    metodo=metodo,
                    paginas=paginas,
                    texto_hash=texto_hash,
                )
                if documento.hash:
                    vistos[documento.hash] = (texto, metodo, paginas, texto_hash)
                extraidos += 1
            except Exception as exc:
                DOCUMENTOS_EXTRACCION.labels("error").inc()
                logger.exception("No se pudo extraer texto del documento %s", documento.id)
                self._documentos.guardar_texto(
                    documento.id,
                    texto="",
                    metodo="error",
                    paginas=0,
                    texto_hash=None,
                    error=str(exc)[:500],
                )
                errores += 1
        return {"extraidos": extraidos, "errores": errores}

    def _extraer(self, extension: str | None, contenido: bytes) -> tuple[str, str, int]:
        ext = (extension or "").lower()
        if ext == "pdf":
            return self._pdf(contenido)
        if ext == "xlsx":
            return self._xlsx(contenido)
        if ext == "docx":
            return self._docx(contenido)
        if ext == "zip":
            return self._zip(contenido)
        return "", "no_soportado", 0

    def _pdf(self, contenido: bytes | bytearray) -> tuple[str, str, int]:
        reader = PdfReader(io.BytesIO(contenido))
        paginas = len(reader.pages)
        partes: list[str] = []
        for pagina in reader.pages:
            try:
                partes.append(pagina.extract_text() or "")
            except Exception:
                partes.append("")
        texto = "\n".join(partes).strip()

        if len(texto) >= _MIN_TEXTO_PDF:
            return texto, "pdf", paginas

        try:
            limite = min(paginas, _MAX_PAGINAS_OCR) if paginas else _MAX_PAGINAS_OCR

            def ocr_pagina(numero: int) -> str | None:
                # pdf2image escribe el PDF en un archivo temporal: se le pasa
                # una copia porque espera bytes exactos.
                imagenes = convert_from_bytes(
                    bytes(contenido),
                    dpi=_DPI_OCR,
                    first_page=numero,
                    last_page=numero,
                )
                if not imagenes:
                    return None
                return image_to_string(
                    imagenes[0], lang="spa+eng", timeout=_TIMEOUT_OCR_PAGINA
                )

            with ThreadPoolExecutor(max_workers=_HILOS_OCR) as pool:
                resultados = []
                for resultado in pool.map(ocr_pagina, range(1, limite + 1)):
                    resultados.append(resultado)
                    self._latido()
            partes_ocr = [r for r in resultados if r is not None]
            texto_ocr = "\n".join(partes_ocr).strip()
            return texto_ocr, "ocr", len(partes_ocr)
        except Exception:
            if texto:
                return texto, "pdf", paginas
            raise

    def _docx(self, contenido: bytes | bytearray) -> tuple[str, str, int]:
        documento = DocumentoWord(io.BytesIO(contenido))
        partes = [p.text.strip() for p in documento.paragraphs if p.text.strip()]
        for tabla in documento.tables:
            for fila in tabla.rows:
                celdas = [c.text.strip() for c in fila.cells if c.text.strip()]
                if celdas:
                    partes.append(" | ".join(celdas))
        return "\n".join(partes)[:_MAX_CARACTERES_XLSX], "docx", 1

    def _xlsx(self, contenido: bytes | bytearray) -> tuple[str, str, int]:
        libro = load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
        try:
            partes: list[str] = []
            total = 0
            for hoja in libro.worksheets:
                filas: list[str] = []
                for fila in hoja.iter_rows(max_row=_MAX_FILAS_XLSX, values_only=True):
                    celdas = [str(c).strip() for c in fila if c is not None and str(c).strip()]
                    if celdas:
                        filas.append(" | ".join(celdas))
                if filas:
                    partes.append(f"[Hoja {hoja.title}]\n" + "\n".join(filas))
                    total += len("".join(partes))
                if total > _MAX_CARACTERES_XLSX:
                    break
            texto = "\n\n".join(partes)[:_MAX_CARACTERES_XLSX]
            return texto, "xlsx", len(libro.worksheets)
        finally:
            libro.close()

    @staticmethod
    def _leer_entrada(
        archivo: zipfile.ZipFile, info: zipfile.ZipInfo
    ) -> bytearray:
        """Lee una entrada con tope real de bytes: la cabecera del ZIP puede mentir.

        `ZipFile.read` materializa la entrada completa sin validar el tamaño
        real frente al declarado; un ZIP con cabecera falsificada (zip-bomb)
        puede pedir unos pocos KiB y entregar cientos de MiB.
        """
        limite = _MAX_BYTES_ENTRADA_ZIP
        declarado = info.file_size
        buffer = bytearray()
        total = 0
        with archivo.open(info) as flujo:
            while True:
                trozo = flujo.read(64 * 1024)
                if not trozo:
                    break
                total += len(trozo)
                if total > limite:
                    raise ValueError(
                        "Una entrada del ZIP supera el tamaño máximo permitido"
                    )
                if total > declarado:
                    raise ValueError(
                        "Una entrada del ZIP excede el tamaño declarado"
                    )
                buffer.extend(trozo)
        # Se devuelve el buffer sin copiar: `bytes(buffer)` duplicaría los
        # bytes de la entrada en memoria.
        return buffer

    @staticmethod
    def _validar_tamanos(infos: list[zipfile.ZipInfo]) -> None:
        """Cota por entrada y total: un ZIP bomb declara un tamaño enorme."""
        total = 0
        for info in infos:
            if info.is_dir():
                continue
            if info.file_size > _MAX_BYTES_ENTRADA_ZIP:
                raise ValueError(
                    "Una entrada del ZIP supera el tamaño máximo permitido"
                )
            total += info.file_size
            if total > _MAX_DESCOMPRIMIDO_ZIP:
                raise ValueError("El ZIP descomprimido es demasiado grande")

    def _leer_entrada_del_zip(
        self,
        archivo: zipfile.ZipFile,
        info: zipfile.ZipInfo,
        agregar: Callable[[str], None],
    ) -> bytearray | None:
        """Lee una entrada del archivo aislando las ilegibles.

        Un tamaño fuera de cota o una cabecera que miente es un intento de
        agotar la memoria: se propaga. Una entrada corrupta, en cambio, no
        puede tirar el texto ya extraído de las demás.
        """
        try:
            return self._leer_entrada(archivo, info)
        except ValueError:
            raise
        except Exception:
            logger.warning("Archivo ilegible dentro del ZIP: %s", info.filename)
            agregar(f"[{info.filename}: no legible]")
            return None

    def _contenido_de_entrada(
        self, extension: str, datos: bytearray, profundidad: int
    ) -> tuple[str, str, int, str | None]:
        """Extrae el texto de una entrada del archivo.

        Devuelve el texto, el método, las páginas y el problema encontrado
        (`None` cuando la entrada se pudo leer).
        """
        if extension == "pdf":
            # El PDF se aísla como los formatos de oficina: un PDF corrupto
            # (o un PDF válido sin texto que el OCR no puede leer) no puede
            # abortar el archivo entero y perder el texto ya extraído.
            try:
                texto, metodo, paginas = self._pdf(datos)
            except Exception:
                logger.warning("Archivo ilegible dentro del ZIP: %s", extension)
                return "", "", 0, "no legible"
            return texto, metodo, paginas, None
        if extension in {"xlsx", "docx"}:
            try:
                texto, metodo, paginas = (
                    self._xlsx(datos) if extension == "xlsx" else self._docx(datos)
                )
            except Exception:
                logger.warning("Archivo ilegible dentro del ZIP: %s", extension)
                return "", "", 0, "no legible"
            return texto, metodo, paginas, None
        if extension == "zip" and profundidad < _MAX_PROFUNDIDAD_ZIP:
            texto, metodo, paginas = self._zip(datos, profundidad + 1)
            return texto, metodo, paginas, None
        return "", "", 0, "tipo no soportado"

    def _zip(
        self, contenido: bytes | bytearray, profundidad: int = 0
    ) -> tuple[str, str, int]:
        if profundidad > _MAX_PROFUNDIDAD_ZIP:
            return "", "no_soportado", 0

        partes: list[str] = []
        paginas = 0
        metodos: set[str] = set()
        pdfs = 0
        restantes = _MAX_CARACTERES_ZIP

        def agregar(texto: str) -> None:
            """Añade texto al resultado sin pasarse del tope de caracteres."""
            nonlocal restantes
            if not texto or restantes <= 0:
                return
            if len(texto) > restantes:
                texto = texto[:restantes]
            partes.append(texto)
            restantes -= len(texto)

        with zipfile.ZipFile(io.BytesIO(contenido)) as archivo:
            infos = archivo.infolist()
            if len(infos) > _MAX_ENTRADAS_ZIP:
                raise ValueError("El ZIP tiene demasiados archivos")
            self._validar_tamanos(infos)

            for info in infos:
                if restantes <= 0:
                    logger.warning(
                        "Se alcanzó el tope de texto del ZIP; el resto se omite"
                    )
                    break
                if info.is_dir():
                    continue
                if info.flag_bits & 0x1:
                    raise ValueError(f"El ZIP está cifrado: {info.filename}")

                nombre = info.filename
                extension = Path(nombre).suffix.lower().lstrip(".")
                datos = self._leer_entrada_del_zip(archivo, info, agregar)
                if datos is None:
                    continue

                texto, metodo, paginas_hijo, problema = self._contenido_de_entrada(
                    extension, datos, profundidad
                )
                if problema:
                    agregar(f"[{nombre}: {problema}]")
                    continue
                if texto:
                    agregar(f"[{nombre}]\n{texto}")
                    paginas += paginas_hijo
                    metodos.add(metodo)
                    pdfs += 1

        if pdfs == 0:
            return "", "no_soportado", 0

        metodo_final = "zip" if metodos <= {"pdf"} else "mixto"
        return "\n\n".join(partes).strip(), metodo_final, paginas
