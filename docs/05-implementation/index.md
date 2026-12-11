# 5. Implementation

This section describes how LicitData is built: the concrete code that turns the
architecture into a running system. It complements the structural view in
[Architecture](../03-architecture/index.md) and the rationale recorded in
[Design decisions](../04-design-decisions/index.md) by walking through the
modules, their algorithms, their failure handling and the trade-offs that the
code makes explicit.

LicitData is a thesis project developed by Manuel Aliaga and Oscar Agreda at the
Pontificia Universidad Católica del Perú (PUCP), Peru.

## Scope

LicitData is a public-procurement intelligence platform built on the open data
that Colombia publishes for SECOP II. The implementation has two deliverables:

| Deliverable | Location | Technology |
| --- | --- | --- |
| Backend (API, workers, operational CLI) | `backend/src/licitdata/` | Python 3.12, FastAPI, psycopg 3, PostgreSQL, Redis, MinIO |
| Frontend (single-page application) | `frontend/src/` | TypeScript, React 19, Ant Design 6, TanStack Query 5, Vite |

Every statement in this section is grounded in those two directories and in the
configuration files next to them (`backend/pyproject.toml`, `frontend/package.json`,
`frontend/vite.config.ts`, `frontend/nginx.conf`, `docker-compose.yml`).

## Contents

| Page | What it covers |
| --- | --- |
| [Backend structure](backend-structure.md) | Package layout, the four-layer module pattern, application assembly in `main.py`, the shared kernel (configuration, database pool, error envelope, storage, cache, logging, metrics, rate limiting, secrets) and activity auditing. |
| [Workers and command-line interface](workers-and-cli.md) | The three process types (API, ingestion worker, analysis worker), their scheduling loops, crash recovery and the operational CLI commands. |
| [Data ingestion](data-ingestion.md) | The Socrata (SODA) client, the daily synchronization pipeline, row mapping and normalization, business-area classification, idempotent upserts, participation marking, retention and bidder synchronization. |
| [Tender search and catalogs](tender-search.md) | The read model behind the tender list: filters, full-text and fuzzy search, relevance ordering, two-phase pagination, streaming CSV export, following tenders and cached reference catalogs. |
| [Documents and text extraction](documents-and-text-extraction.md) | Document indexing from the official file datasets, guarded downloads, manual uploads, object storage and text extraction from PDF (with OCR), DOCX, XLSX and ZIP. |
| [AI-assisted analysis](ai-analysis.md) | The analysis pipeline and its state machine, the job queue, context building, prompt construction, the provider-agnostic AI client, output validation, cost quotas, human review and the question-and-answer workflow. |
| [Opportunity vigilance](opportunity-vigilance.md) | Automatic screening of open tenders: working-hours window, deterministic pre-filter, rule-based scoring bands, AI screening of the grey zone, daily cap and Telegram delivery. |
| [Notifications](notifications.md) | In-app closing-date alerts: user preferences, idempotent generation, unread counters and the notification bell. |
| [Frontend application](frontend-application.md) | Bootstrapping, routing and guards, session handling, the API client, server-state management, feature modules, polling strategies, theming and the production build. |

## Module map

The backend is organised as a modular monolith: one deployable package with
strict internal module boundaries. The table maps each backend module to the
page that documents it.

| Module (`backend/src/licitdata/modules/...`) | Responsibility | Documented in |
| --- | --- | --- |
| `ingesta` | Synchronization of procurement processes from SECOP II open data | [Data ingestion](data-ingestion.md) |
| `ofertas` | Bidders per process | [Data ingestion](data-ingestion.md) |
| `licitaciones` | Tender read model, search, export, follow | [Tender search and catalogs](tender-search.md) |
| `catalogos` | Reference data (states, modalities, currencies, business areas, departments) | [Tender search and catalogs](tender-search.md) |
| `documentos` | Document index, downloads, uploads | [Documents and text extraction](documents-and-text-extraction.md) |
| `analisis` | Per-tender AI analysis, review, questions and answers | [AI-assisted analysis](ai-analysis.md) |
| `ia` | Prompts, AI client, output validation | [AI-assisted analysis](ai-analysis.md) |
| `configuracion_ia` | Active AI provider, model allowlist, API key management | [AI-assisted analysis](ai-analysis.md) |
| `vigilancia` | Automatic opportunity screening and Telegram delivery | [Opportunity vigilance](opportunity-vigilance.md) |
| `notificaciones` | In-app closing alerts | [Notifications](notifications.md) |
| `auditoria` | Activity log of authenticated users | [Backend structure](backend-structure.md) |
| `identidad` | Users, roles, sessions, MFA | [Security and governance](../09-security-and-governance/index.md) |
| `shared` (`backend/src/licitdata/shared/`) | Cross-cutting infrastructure | [Backend structure](backend-structure.md) |
| `workers` (`backend/src/licitdata/workers/`) | Long-running background processes | [Workers and CLI](workers-and-cli.md) |

## End-to-end flow

The diagram summarises how data moves through the implementation, from the
public data source to the analyst's screen.

```mermaid
flowchart LR
    SODA[(datos.gov.co<br/>SECOP II datasets)] -->|SODA API| ING[ingesta<br/>sync worker]
    ING --> DB[(PostgreSQL)]
    SODA -->|bidders| OF[ofertas]
    OF --> DB
    SODA -->|file index| DOC[documentos]
    DOC -->|downloads| S3[(MinIO / S3)]
    DOC --> DB
    DB --> LIC[licitaciones<br/>search API]
    DB --> AN[analisis<br/>analysis worker]
    S3 --> AN
    AN -->|chat/completions| LLM[[OpenAI-compatible<br/>AI provider]]
    DB --> VIG[vigilancia]
    VIG --> LLM
    VIG -->|Bot API| TG[[Telegram]]
    DB --> NOT[notificaciones]
    LIC --> WEB[React SPA]
    AN --> WEB
    NOT --> WEB
```

## Vocabulary

Source identifiers are written in Spanish because the domain (Colombian public
procurement) and the users are Spanish-speaking. The documentation keeps the
identifiers verbatim so that readers can search the code, and explains them in
English. The most frequent terms are:

| Identifier | Meaning |
| --- | --- |
| `licitacion` / `licitaciones` | Tender, procurement process |
| `proceso`, `codigo_externo` | Process; the SECOP II process identifier (`id_del_proceso`) used as natural key |
| `organismo`, `entidad` | Contracting public entity |
| `oferente`, `proponente` | Bidder |
| `portafolio` | SECOP II portfolio identifier that links a process to its files |
| `sincronizacion` | Synchronization run |
| `analisis`, `perfil 'presente'` | Analysis; the single analysis profile implemented ("present-state" analysis of a tender) |
| `vigilancia`, `screening` | Opportunity vigilance; the lightweight AI triage of a tender |
| `notificacion`, `alerta de cierre` | Notification; closing-date alert |
| `seguir` / `seguida` | Follow / followed (a user bookmarks a tender) |
| `participamos` | The organisation using the platform appears as a bidder in the process |
| `area de negocio` | Business area, a classification code assigned by keyword matching |
| `huella` | Fingerprint (content hash) |
| `cupo` / `cuota` | Quota |
| `ReglaNegocio` | Business-rule violation error (HTTP 400) |

## Related sections

- [Requirements](../02-requirements/index.md): the functional requirements that these modules satisfy.
- [Data model](../06-data/index.md): the tables referenced throughout this section.
- [API](../07-api/index.md): the HTTP contract exposed by the routers described here.
- [Quality](../08-quality/index.md): how the implementation is tested.
- [Security and governance](../09-security-and-governance/index.md): authentication, authorisation and AI security controls.
- [Operations](../10-operations/index.md): configuration reference, deployment and observability.
- [Development](../12-development/index.md): local setup and coding standards.
