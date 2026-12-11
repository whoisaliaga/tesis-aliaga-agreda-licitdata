# Data

This section describes how LicitData stores information: the relational schema, the reference
catalogues, the persistence of AI analyses, the indexes that make tender search fast, and the
lifecycle rules that keep the database bounded.

LicitData keeps every piece of state in one PostgreSQL database. There is no second store for
business data: object storage holds the documents' bytes, Redis holds ephemeral caches and
counters, and everything else — opportunities, documents' metadata and extracted text, AI
analyses, users, audit trail and the vigilance pipeline — lives in PostgreSQL.

## Contents

| Page | What it covers |
| --- | --- |
| [Relational model](relational-model.md) | Every table, its purpose and its relationships, grouped by module |
| [Reference catalogues](reference-catalogues.md) | The small lookup tables the UI and the classifier depend on |
| [Analysis persistence](analysis-persistence.md) | How a present analysis, its questions, revisions and cost counters are stored |
| [Search and indexing](search-indexing.md) | The search read model, its indexes, and why the query is shaped that way |
| [Data lifecycle](data-lifecycle.md) | Retention windows, deletion rules and what is never stored |

## Design principles

- **One source of truth.** Tables are owned by exactly one module; other modules read through
  that module's repository, never by joining foreign tables directly.
- **Idempotent ingestion.** Rows coming from the SECOP datasets are keyed by external
  identifiers with a fingerprint column, so re-ingesting the same window updates instead of
  duplicating.
- **Derived data is never authoritative.** Scores, matches and analyses are recomputable from
  stored inputs; the `input_hash` column records which inputs produced them.
- **Retention is configuration, not a manual job.** Each table with a growth risk has a
  configured window and a worker that enforces it.
- **Sensitive values are stored encrypted or hashed.** Secrets use envelope encryption; session
  tokens are stored as hashes; nothing reversible is logged.

## Related sections

- [Architecture](../03-architecture/index.md) for the module that owns each table.
- [API](../07-api/index.md) for the operations that read and write this data.
- [Operations](../10-operations/index.md) for backup, restore and retention enforcement.
