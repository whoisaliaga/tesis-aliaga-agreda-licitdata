# Objectives and scope

## General objective

Build a web platform that supports the bid/no-bid decision of a company that sells
to the Colombian State, by consolidating the official SECOP II data of each
procurement process, its documents and its bidders in one shared workspace, and
by producing an AI-assisted, evidence-based executive report that a person reviews
before deciding.

## Specific objectives

Each specific objective maps to modules and features that exist in the
repository.

| # | Specific objective | Realized by |
| --- | --- | --- |
| O1 | Keep an up-to-date local copy of SECOP II procurement processes from the official open data, without scraping | Daily ingestion worker (`backend/src/licitdata/workers/sync_diario.py`) and module `ingesta`; manual and date-range synchronizations from the administration UI |
| O2 | Let users find and track relevant opportunities quickly | Module `licitaciones`: server-side search and filters, KPI views, follow, participation flag, CSV export; page **Licitaciones** (`frontend/src/features/licitaciones/`) |
| O3 | Collect the documents and bidders of a process once and share them | Modules `documentos` and `ofertas`; object storage in MinIO; manual upload with origin tracking |
| O4 | Turn heterogeneous documents into analyzable text | Extractor for PDF (native text or OCR with Tesseract, `spa+eng`), DOCX, XLSX and nested ZIP with size and depth guards (`backend/src/licitdata/modules/analisis/application/extractor.py`) |
| O5 | Produce a structured AI report with citations, risks, questions for the entity, competition, a company-versus-requirements matrix and a recommendation with confidence | Modules `analisis` and `ia`; JSON schema in `backend/src/licitdata/modules/ia/application/prompts.py`; dedicated analysis worker (`backend/src/licitdata/workers/analisis.py`) |
| O6 | Keep a person accountable for each decision | Human review with agreement level and notes, review history, versioned answers to the entity questions |
| O7 | Warn users before deadlines and surface promising opportunities proactively | Module `notificaciones` (in-app close-date alerts) and module `vigilancia` (rules-first scoring, AI only for the grey band, Telegram messages) |
| O8 | Operate securely and traceably | Module `identidad` (JWT access tokens, rotating refresh cookie, roles, TOTP second factor, password policy, sessions), module `auditoria` (access audit and activity log), encrypted AI keys, production configuration checks |
| O9 | Be observable and recoverable | Prometheus metrics, Grafana dashboards, Loki logs, health endpoints, scripted backups with a restore test (see [operations](../10-operations/index.md)) |
| O10 | Be maintainable by a small team | Modular monolith with four layers per module, OpenAPI contract with generated frontend types, automated tests at unit, integration and end-to-end levels (see [quality](../08-quality/index.md)) |

## Target users

| User | Primary need | Role in the system |
| --- | --- | --- |
| Commercial analyst | Decide whether the company should participate in an opportunity | `analista` |
| Bid manager | Understand requirements, deadlines, risks and missing information; coordinate questions to the entity | `analista` |
| Administrator | Manage analyst accounts, review audit and activity, trigger synchronizations, choose the AI provider and model, tune vigilance criteria | `admin` |
| Super administrator | Everything an administrator does, plus manage privileged accounts and load AI provider keys from the UI | `superadmin` |
| Operator (technical) | Install, configure, back up and monitor the platform | Command line, Compose, observability stack |

`analista` is the base role: every authenticated user can search, follow, request
and review analyses and answer questions. There is no read-only role
(`backend/src/licitdata/modules/identidad/domain/models.py`). Roles are described
in detail in [requirements](../02-requirements/index.md).

## Scope

### In scope

- SECOP II procurement processes from the official open data, refreshed daily and
  on demand.
- Master catalogs: process states, procurement modalities, currencies,
  departments and business areas.
- Search, filtering, follow, participation marking and CSV export of processes.
- Documents of a process: indexing from the official archive, download to object
  storage, manual upload, text extraction and OCR.
- Bidders of a process from the official bidder dataset.
- The **present analysis** (*análisis Presente*): one shared AI analysis per open
  process, with human review, questions for the entity and their answers.
- In-app close-date alerts and the user profile.
- Opportunity vigilance with Telegram messages (disabled by default; enabled by
  configuration).
- Administration: users and roles, access audit, activity log, synchronizations,
  AI configuration and vigilance criteria.
- Security, observability, backup and restore, and production deployment
  artifacts.

### Out of scope

- Scraping or any non-official source of data.
- Historical market analysis of contracts and companies.
- Preparing or submitting bids, or executing contracts.
- Payments, invoices or contract management.
- E-mail delivery: alerts are delivered in the application (and to Telegram for
  vigilance); password recovery is handled by an administrator.

Items that are planned but not implemented are listed in
[limitations and future work](../02-requirements/index.md).

## Product principles

These principles appear repeatedly in the code and in the design decisions:

| Principle | How it shows in the system |
| --- | --- |
| **Evidence before opinion** | The AI output must include citations (`documento`, `pagina`, `cita`); the UI opens the cited document at the cited page; each analysis stores the queries made to each source and the rows they returned |
| **AI assists, humans decide** | The recommendation (`participar`, `no_participar`, `analizar_mas`) comes with a confidence (0–100) and conditions; a human review panel records agreement (`de_acuerdo`, `parcial`, `en_desacuerdo`) and notes |
| **Data is stored once and shared** | One analysis per process, reused by everyone; documents and bidders are collected once; the API reuses an existing analysis instead of creating a new one |
| **Missing information is visible, not hidden** | Gaps that reduce confidence are listed explicitly; zero documents or zero bidders show an explanation and the query evidence |
| **Every external dependency has a failure state** | Analysis states `sin_ia` (no AI key) and `error`; stalled analyses are detected after three minutes without progress; rate limiters fail closed when Redis is configured but unavailable |
| **Cost is bounded by design** | Per-user regeneration quota (20 per hour), document download cap per analysis (`DOCUMENTOS_MAX_DESCARGA`, default 40), vigilance daily cap on model calls (`VIGILANCIA_MAX_SCREENINGS_DIA`, default 20) |

Continue with the [solution overview](solution-overview.md).
