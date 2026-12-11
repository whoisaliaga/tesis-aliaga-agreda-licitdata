# Flow: Documents and Text Extraction

Tender documents (terms of reference, annexes, forms) are the richest evidence for
deciding whether to bid. This flow describes how LicitData indexes them, downloads
them safely, accepts manual uploads and extracts their text for the AI analysis. The
decision to collect documents on demand is recorded in
[ADR-0006](../04-design-decisions/adr-0006-open-opportunities-and-on-demand-documents.md).

Code: `backend/src/licitdata/modules/documentos/` (`application/service.py`,
`infrastructure/archivos.py`, `infrastructure/repository.py`, `api/router.py`) and
`backend/src/licitdata/modules/analisis/application/extractor.py`.

## Three acquisition layers

Documents reach the platform through three complementary layers. None of them bypasses
SECOP access controls.

| Layer | Mechanism | Scope | Stores |
|---|---|---|---|
| 1. Bulk indexing | `DocumentosService.sincronizar_abiertas` queries the archive datasets in batches of 40 portfolios (CLI `documentos-indexar`) | Every open process | Metadata only (`estado = 'pendiente'`) |
| 2. Daily watch | The daily cycle of the `worker` re-runs the same indexing | Open processes | Metadata only |
| 3. Per-process collection | An analysis, or `POST /api/v1/licitaciones/{codigo}/documentos/sincronizar`, indexes the process and downloads pending files | One process | Metadata and files |
| Manual fallback | An analyst uploads a file downloaded by hand (`POST /api/v1/licitaciones/{codigo}/documentos`, multipart field `archivo`) | Any process | File, recorded with `origen = 'manual'` |

## Index

SECOP publishes the document index as yearly archive datasets. `archivos.py` maps the
year of a process to the datasets that may contain it:

| Years | Dataset |
|---|---|
| 2025 and later | `dmgg-8hin` |
| 2024 | `nbae-kzan` |
| 2023 | `3skv-9na7` |
| 2022 | `kgcd-kt7i` |
| 2021 and earlier | `f8va-cf4m` |

The current dataset (`dmgg-8hin`) is always queried as well. The archive is keyed by the
process **portfolio** (`id_del_portafolio`), not by the process code; when a process has
no portfolio stored locally, the service resolves it from dataset `p6dx-8zbt` and saves
it. Each archive row provides the file name, download URL, identifier, extension, size
and upload date; documents are upserted by `(licitacion_id, id_documento)`.

Every query produces a `ConsultaFuente` evidence entry (source, dataset, filter, rows,
status, detail, query time, dataset update time from Socrata metadata). A query that
returns zero rows is recorded as a measured result with the detail "El conjunto no
reporta archivos para este portafolio", so the user can distinguish "the official
archive has nothing yet" from "the system failed".

During bulk indexing, documents are persisted in chunks of at most 2000 documents, each
in its own transaction: a failing chunk is logged and counted without discarding the
chunks already indexed, and a failing year does not stop the other years.

## Secure download

```mermaid
sequenceDiagram
    participant S as DocumentosService
    participant V as validar_url_descarga
    participant H as Official host
    participant M as MinIO
    participant D as PostgreSQL

    S->>D: pending documents (newest first, at most DOCUMENTOS_MAX_DESCARGA)
    loop each document
        S->>V: scheme https? host in allowlist?
        V-->>S: ok
        S->>H: GET (no automatic redirects, Referer community.secop.gov.co)
        alt redirect
            H-->>S: 3xx Location
            S->>V: validate new URL (max 3 redirects)
        end
        H-->>S: stream body (cut at DOCUMENTO_MAX_MB)
        S->>M: put documentos/{codigo}/{id_documento}-{sha256[:12]}.{ext}
        S->>D: estado = listo, hash, storage_key, size
    end
```

Controls applied by `leer_documento`:

| Control | Detail |
|---|---|
| Scheme | Only `https` |
| Host allowlist | `DESCARGA_HOSTS_PERMITIDOS` (default `secop.gov.co`, `datos.gov.co`, `colombia.gov.co`, `contratacion.gov.co`, `colombiacompra.gov.co`), exact domain or subdomain |
| Redirects | Followed manually, each hop re-validated, at most three |
| Size | `DOCUMENTO_MAX_MB` (50 by default, `0` disables the limit): checked against `Content-Length` and again while streaming, so oversized bodies are never fully read |
| Batch size | `DOCUMENTOS_MAX_DESCARGA` (40) files per analysis, ordered by upload date descending; the rest stay indexed and visible |
| Integrity | SHA-256 of the content stored in `hash`; the object key embeds a prefix of it |

Document states (`licitaciones_documentos.estado`):

| State | Meaning |
|---|---|
| `pendiente` | Metadata indexed, file not downloaded |
| `descargando` | Allowed by the check constraint for an in-progress download; the current code moves documents directly from `pendiente` to `listo` or `error` |
| `listo` | File stored in MinIO |
| `error` | Download failed; the error message is stored and visible; the next collection retries it |

## Manual upload

An analyst can upload a file when the archive has not published it yet. The service
accepts the extensions `pdf`, `doc`, `docx`, `xls`, `xlsx` and `zip`, applies the same
size limit, strips any path from the file name, computes the SHA-256 and stores it as
`documentos/{codigo}/manual-{sha256[:20]}.{ext}` with `origen = 'manual'`, `subido_por`
and `subido_en`. Text extraction starts immediately as an API background task.

## Text extraction

`ExtractorTextos.extraer_pendientes` processes every downloaded document of a process
that has no extracted text yet, smallest first. Identical files (same content hash)
are extracted once and the text is reused.

```mermaid
flowchart TD
    doc[Document in MinIO] --> ext{extension}
    ext -- pdf --> pdf[pypdf text layer]
    pdf --> enough{>= 50 characters?}
    enough -- yes --> okpdf[method: pdf]
    enough -- no --> ocr[OCR: pdf2image 150 dpi + Tesseract spa+eng<br/>max 60 pages, 3 threads, 60 s per page]
    ocr --> okocr[method: ocr]
    ext -- docx --> docx[python-docx] --> okdocx[method: docx]
    ext -- xlsx --> xlsx[openpyxl, max 5000 rows per sheet] --> okxlsx[method: xlsx]
    ext -- zip --> zip[Inspect entries, nested ZIP up to depth 2] --> okzip[method: zip or mixto]
    ext -- other --> ns[method: no_soportado]
```

ZIP files are treated as potentially hostile input:

| Guard | Limit |
|---|---|
| Entries per archive | 1000 |
| Uncompressed size per entry | 64 MiB |
| Total uncompressed size | 192 MiB |
| Accumulated text | 4,000,000 characters |
| Nesting depth | 2 |
| Encrypted entries | Rejected |

An unreadable entry inside a ZIP is recorded inline (`[name: no legible]`) without
losing the text of the other entries. A document without extractable text is stored
with method `sin_texto`; an exception is stored with method `error` and its message.
Results are written to `licitaciones_documentos` (`texto`, `texto_metodo`,
`texto_paginas`, `texto_hash`, `texto_extraido_en`, `texto_error`).

While extraction runs inside an analysis, the extractor calls a heartbeat callback after
each document and each OCR page, which refreshes the analysis `updated_at` and prevents
another worker from considering it stalled. `GET /api/v1/analisis/presente/{codigo}/progreso`
reports how many documents already have text.

## Data availability limits

- The archive datasets are periodic dumps. A recently published process can have
  documents on its public page that are not yet in the archive; the analysis then shows
  zero documents together with the zero-row evidence entry.
- The public SECOP II process pages are protected by reCAPTCHA. The download endpoint
  itself is public but requires the document identifier that only the archive publishes.
  The platform therefore never reads the process page; the manual upload is the
  supported fallback.
- OCR quality depends on scan quality; only the first 60 pages of a scanned PDF are
  processed.
