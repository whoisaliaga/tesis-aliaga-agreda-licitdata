# ADR-0006: Open Opportunities, Participation, Retention and On-Demand Documents

- **Status:** Accepted
- **Scope:** What data is kept and when documents are collected

## Context

The company can act only on processes that are still open; closed processes are
history, but they remain valuable for competitive intelligence and for the processes in
which the company took part. Documents are large and numerous: downloading every file of
every process would consume storage and bandwidth for documents nobody reads.

## Decision

1. **Open is the default view.** Openness is computed (see
   [ADR-0004](adr-0004-opportunity-read-model.md)); the frontend filters by it by default.
2. **Participation** is detected by querying the bidders dataset `hgi6-6wh3` for the
   company NITs configured in `EMPRESA_NITS` and stored as `participamos`.
3. **Retention:** processes closed more than `RETENCION_MESES` (24) months ago are
   soft-deleted (`deleted_at`), except those participated or followed by any user.
   Processes without a close date in a final state are retained by their last update.
   Physical deletion is possible only through the CLI (`retener --hard`).
4. **Documents on demand:**
   - metadata of open processes is indexed in bulk from the yearly archive datasets
     (cheap, no files);
   - files are downloaded only when an analysis runs or a user requests it, at most
     `DOCUMENTOS_MAX_DESCARGA` (40) per run, newest first;
   - files go to MinIO with their SHA-256; the UI shows the status of each document;
   - when the archive lacks a document, an analyst uploads it manually
     (`origen = 'manual'`).
5. **Close-date alerts** belong to the notifications module: per-user preferences
   (offsets of 1, 3, 5, 7 or 10 days; scope followed, participated or both), a daily job,
   and deduplication by user, process, offset and scheduled date.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| Keep only open processes | Loses competitor and participation history |
| Keep everything forever | Inflates the operational tables and indexes without benefit |
| Download all documents eagerly | Storage and bandwidth spent on documents that are never analysed |
| Scrape the process page for missing documents | Protected by reCAPTCHA; out of the ethical and legal scope of the project |

## Consequences

**Positive**

- The default list is small and actionable.
- History needed for decisions is kept for at least 24 months, and indefinitely for
  followed or participated processes.
- Documents do not block requests or consume storage until needed.

**Negative**

- Participation detection depends on the quality of `hgi6-6wh3`.
- A recent process may show zero documents until the yearly archive is refreshed.

## Implementation references

- `backend/src/licitdata/modules/ingesta/infrastructure/repository.py` (retention)
- `backend/src/licitdata/modules/documentos/`
- `backend/src/licitdata/modules/notificaciones/`
