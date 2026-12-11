# Data sources

LicitData reads only public procurement data. The data comes from the SECOP II open-data datasets
published by the Colombian government, and from the documents those processes publish.

## The source

| Property | Value |
| --- | --- |
| Datasets | Processes, bidders, contracts and the reference catalogues, published as Socrata datasets |
| Access protocol | SODA (Socrata Open Data API) over HTTPS with an application token |
| Authentication | `SECOP_APP_TOKEN`, sent as a request header; it identifies the caller, it is not a secret of the platform |
| Update rhythm | The source is updated continuously; the platform syncs on an interval |
| Format | JSON rows, paged with a limit and an offset, filterable by date |
| Documents | PDF, DOCX, XLSX and ZIP files hosted on the entity's or the portal's servers |

## What is ingested

| Dataset | Purpose | Mapping |
| --- | --- | --- |
| Processes | The opportunity itself: entity, object, amounts, dates, state, type | `licitaciones` |
| Bidders | Who presented an offer to each process | `licitaciones_ofertas` |
| Catalogues | States, types, currencies, departments | The reference tables |
| Contracts | Award outcome per process | Denormalised award columns on the opportunity row |

## Sync shape

1. **Listing phase.** Query the dataset for the window, page by page, keeping only the fields the
   platform needs. Each row is fingerprinted.
2. **Detail phase.** For rows whose fingerprint changed, fetch the full record and map it.
3. **Upsert.** Rows are matched on the external process code; a changed fingerprint triggers an
   update, an unchanged one is skipped. Inserts and updates are counted per run.
4. **Bookkeeping.** The run is recorded with its window, counters, errors and message, and the
   caches are invalidated.

The window is derived from the last successful run minus an overlap, so a late publication at the
source is not missed. Ingestion is idempotent: re-running a window corrects instead of duplicating.

## Data quality rules

| Rule | Handling |
| --- | --- |
| Missing amount | Stored as null; the UI shows "not published" instead of zero |
| Missing close date | The process is not treated as open, and it is flagged in the analysis context |
| Unknown state or type code | Stored as received; the catalogue refresh adds the label when the source publishes it |
| Duplicated process code | The last row of the window wins; the fingerprint records the change |
| Text with encoding damage | Normalised, and the raw payload is kept in `datos_origen` for inspection |
| Amount in a foreign currency | Stored with its ISO code; comparisons use the recorded currency |

## Documents

Documents are not part of the dataset; they are links published with the process. The platform
downloads them only on request or during an explicit indexing pass, subject to the host allowlist,
the size limit and the supported-type list. Downloaded bytes go to object storage, the extracted
text to the database.

## What the platform never does

- It does not scrape the transactional SECOP interface; it uses the open-data API.
- It does not present itself as the entity or the bidder.
- It does not republish the data as its own; the source is named in the interface and in the API.

## Related sections

- [Implementation: data ingestion](../05-implementation/data-ingestion.md) for the client and the
  mapping code.
- [Relational model](data-model.md) for the tables the data lands in.
- [Data lifecycle](data-lifecycle.md) for what is retained.
