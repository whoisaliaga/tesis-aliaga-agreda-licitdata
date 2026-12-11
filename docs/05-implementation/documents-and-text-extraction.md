# Documents and text extraction

Tender documents (terms of reference, annexes, technical sheets) contain most of
the information an analyst needs, and they are the main input of the AI analysis.
This page describes how the `documentos` module discovers, downloads and stores
those files, and how the text extractor in the `analisis` module turns them into
plain text.

## Document lifecycle

A document row in `licitaciones_documentos` moves through these states:

```mermaid
stateDiagram-v2
    [*] --> pendiente: indexed from official file index
    pendiente --> listo: downloaded and stored
    pendiente --> error: download failed or rejected
    error --> listo: retried successfully
    [*] --> listo: uploaded manually by an analyst
    listo --> listo: text extracted (texto, texto_metodo)
```

Each row carries an `origen`: `oficial` for files discovered in the open data and
`manual` for files uploaded by a user.

## Discovering files

SECOP II files are listed in yearly open datasets ("SECOP Archivos"). The
mapping is encoded in `modules/documentos/infrastructure/archivos.py`:

| Publication year | Dataset |
| --- | --- |
| 2025 and later | `dmgg-8hin` |
| 2024 | `nbae-kzan` |
| 2023 | `3skv-9na7` |
| 2022 | `kgcd-kt7i` |
| 2021 and earlier | `f8va-cf4m` |

`datasets_para_anio(year)` returns the dataset for the year of the process and
always includes the most recent dataset, because files can be added after
publication. When the year is unknown, all datasets are queried.

Files are linked to processes through the **portfolio** identifier
(`id_portafolio`), not the process code. The portfolio is taken from the stored
tender when available; otherwise it is looked up in the processes dataset and
saved for next time.

`SecopArchivosClient` maps each row (`nombre_archivo`, `url_descarga_documento`,
`id_documento`, `extensi_n`, `tamanno_archivo`, `fecha_carga`) into a
`DocumentoFuente`. Rows without a name or URL are ignored. When a row has no
document identifier, a deterministic one is derived from the SHA-1 of the URL;
the hash is used only for deduplication, not for security.

### On-demand indexing for one tender

`DocumentosService.sincronizar(codigo, traza)` resolves the portfolio, queries
every applicable dataset with offset pagination (1,000 rows per page), and
upserts the results on `(licitacion_id, id_documento)`. For each dataset it
records a `ConsultaFuente` in the evidence trace with the number of rows, an
explanatory detail when the dataset returns nothing ("the dataset reports no
files for this portfolio") and the dataset's last-update time. A process without
a portfolio raises a business-rule error that is also recorded as evidence.

### Bulk indexing of open tenders

The ingestion worker calls `sincronizar_abiertas()` every day. It selects tenders
whose closing date is in the future, plus tenders without a closing date
published in the last 30 days that still have no documents. Then it:

1. resolves missing portfolios in batches of 40 codes;
2. groups tenders by publication year;
3. queries each year's datasets with `proceso IN (...)` for batches of 40
   portfolios, 5,000 rows per page;
4. accumulates the results and persists them in chunks of at most 2,000
   documents, without splitting one tender across chunks.

Each chunk is written in its own transaction. A failing chunk is logged and
counted, and the remaining chunks continue. An all-or-nothing batch would repeat
the same failure every day and never make progress; chunking turns a persistent
error into a bounded, visible loss. Bulk indexing stores metadata only; it never
downloads files.

## Downloading files

Files are downloaded on demand, when an analyst requests documents for a tender
(`POST /api/v1/licitaciones/{codigo}/documentos/sincronizar`, which answers
`202` and continues in a background task) or when an analysis collects its
inputs. `descargar_pendientes()` downloads up to `DOCUMENTOS_MAX_DESCARGA`
(default 40) documents in state `pendiente` or `error`.

`leer_documento()` treats every URL from the open data as untrusted input:

| Control | Implementation |
| --- | --- |
| Scheme | Only `https` is accepted |
| Host allowlist | The host must equal or be a subdomain of an entry in `DESCARGA_HOSTS_PERMITIDOS` (default `secop.gov.co`, `datos.gov.co`, `colombia.gov.co`, `contratacion.gov.co`, `colombiacompra.gov.co`) |
| Redirects | Followed manually, at most three, and each hop is validated against the same rules |
| Size | `DOCUMENTO_MAX_MB` (default 50 MB): rejected early if `Content-Length` exceeds it, and enforced while streaming so an oversized body is never fully buffered |
| Timeout | 60 seconds per request |

These controls prevent server-side request forgery towards internal services and
memory exhaustion from oversized responses. A successful download is hashed with
SHA-256 and stored in object storage under
`documentos/<process code>/<document id>-<hash prefix>.<extension>`; the row
becomes `listo` with its hash, size and storage key. Failures set `error` with a
truncated message. Outcomes are counted in `documentos_descargas_total`.

## Manual uploads

Analysts and administrators can upload a file for a tender
(`POST /api/v1/licitaciones/{codigo}/documentos`, multipart). This covers files
that the open data does not publish. The router reads at most the configured
limit plus one byte, so an oversized upload is rejected without being loaded in
full. `DocumentosService.subir()` then:

- strips any path from the file name and limits it to 500 characters;
- rejects empty files;
- accepts only `pdf`, `doc`, `docx`, `xls`, `xlsx` and `zip`;
- derives the document identifier from the SHA-256 of the content
  (`manual-<first 20 hex characters>`), so uploading the same file twice updates
  the same row;
- stores it in object storage and creates the row directly in state `listo` with
  `origen = 'manual'`.

Text extraction for the new file is scheduled as a background task, so the
upload response is immediate. The frontend nginx configuration sets
`client_max_body_size 50m` to match the backend limit.

Stored files are served through
`GET /api/v1/licitaciones/{codigo}/documentos/{id}/archivo` as a stream with a
RFC 5987 `Content-Disposition` file name. The service verifies that the document
belongs to the requested tender before opening it.

## Text extraction (`modules/analisis/application/extractor.py`)

`ExtractorTextos.extraer_pendientes(licitacion_id)` processes every stored
document of a tender whose text has not been extracted yet, ordered from the
smallest file to the largest. Before each document
it calls an optional heartbeat callback, which the analysis service uses to show
that the job is still alive.

Documents with the same content hash are extracted once per run: the second
occurrence reuses the stored text. The result for each document is saved with
`texto`, `texto_metodo`, `texto_paginas`, a truncated SHA-256 of the text and an
optional error.

### Extraction strategies

| Extension | Strategy | Method recorded |
| --- | --- | --- |
| `pdf` | `pypdf` text layer; if it yields fewer than 50 characters, OCR | `pdf` or `ocr` |
| `docx` | Paragraphs and table rows (cells joined with `|`) via `python-docx`, capped at 200,000 characters | `docx` |
| `xlsx` | Each sheet as `[Hoja <name>]` followed by rows (cells joined with `|`), up to 5,000 rows per sheet and 200,000 characters, read-only mode | `xlsx` |
| `zip` | Each entry extracted with the strategy for its extension, recursively up to depth two | `zip` (all PDF) or `mixto` |
| other | Not extracted | `no_soportado` |

A document that produces only whitespace is recorded with method `sin_texto`, and
an exception is recorded with method `error`; both appear in the analysis context
as *missing inputs* so that the AI and the user know what could not be read.

### OCR

Scanned PDFs have no text layer. The extractor renders pages with `pdf2image`
(Poppler) at 150 DPI and recognises them with Tesseract (`pytesseract`) using the
Spanish and English language models (`lang="spa+eng"`). The backend container
installs `tesseract-ocr`, `tesseract-ocr-spa` and `poppler-utils`
(`backend/Dockerfile`). OCR is bounded on every axis:

- at most 60 pages per document;
- one page rendered at a time, so memory holds one image per thread;
- three pages in parallel (`ThreadPoolExecutor`);
- 60-second Tesseract timeout per page;
- a heartbeat after each page.

If OCR fails but the text layer produced something, the short text is kept.

### Archive safety

ZIP archives are the classic vector for decompression bombs, and the API process
runs with a bounded memory limit. The extractor enforces:

| Limit | Value |
| --- | --- |
| Entries per archive | 1,000 |
| Declared size per entry | 64 MiB |
| Declared total uncompressed size | 192 MiB |
| Nesting depth | 2 |
| Accumulated text | 4,000,000 characters |
| Encrypted entries | rejected |

Declared sizes in the ZIP header can lie, so `_leer_entrada()` reads each entry
in 64 KiB chunks and aborts as soon as the real size exceeds either the limit or
the declared size. Size violations propagate as errors because they indicate an
attack; a merely corrupt entry is isolated, noted as `[<name>: no legible]` and
the rest of the archive is still processed. Each extracted entry is prefixed with
its file name, which lets the AI cite the inner document.

Extraction outcomes and durations are exported as
`documentos_extraccion_total` and a duration histogram, both labelled by method.

## Limitations

- The binary Office formats `doc` and `xls` can be uploaded and stored but are not
  extracted.
- OCR quality depends on scan quality; only the first 60 pages of a scanned PDF
  are read.
- Page numbers are only meaningful for PDFs; DOCX counts as one page and XLSX
  reports the number of sheets.
- Document availability depends on the yearly file datasets; a process whose
  files are not indexed there requires a manual upload.
