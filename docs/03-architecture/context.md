# System Context

The system context places LicitData in its environment: who uses it, which external
systems it talks to, and where the trust boundaries are. It corresponds to level 1 of the
C4 model.

## Purpose of the system

Companies that sell goods and services to the Colombian State must monitor a large and
constantly changing set of public procurement processes published in SECOP II, decide
which ones match their portfolio, read long tender documents, look at who else is
bidding, and prepare questions for the contracting entity before the closing date.
LicitData supports this commercial workflow:

1. It keeps a local, searchable read model of SECOP II procurement processes.
2. It collects the documents and the bidders of a process on demand.
3. It extracts the text of the documents (including scanned PDFs through OCR).
4. It asks an AI model for a structured assessment grounded in that evidence.
5. It lets an analyst review the assessment, answer the questions for the entity and
   keep a traceable history.
6. It watches new processes during business hours and alerts the sales team when a
   process matches configurable criteria.

The platform is operated by one bidding company. Throughout this documentation "the
company" means the organization that operates LicitData and bids in public procurement.
Its tax identifiers (NIT) are configured with `EMPRESA_NITS`
(`backend/src/licitdata/shared/config.py`) and are used to detect the processes in which
the company already participates.

## Actors

| Actor | Role in the system | Main goals |
|---|---|---|
| Analyst (`analista`) | Base role of every account | Search and filter opportunities, follow processes, request and review AI analyses, answer questions for the entity, upload documents, manage alerts and profile |
| Administrator (`admin`) | Privileged role | Everything an analyst does, plus manage analyst accounts, read the access and activity logs, queue synchronizations, choose the AI provider and model, edit vigilance criteria |
| Superadministrator (`superadmin`) | Highest privileged role | Everything an administrator does, plus manage privileged accounts and load or remove AI provider API keys from the interface |
| Commercial team (Telegram group) | Recipient of vigilance alerts | Learn quickly about new processes that match the company's criteria |
| Operator | Person who runs the stack | Deploy, configure secrets, run migrations and CLI commands, back up and restore |

The role hierarchy and its enforcement are described in
[ADR-0003](../04-design-decisions/adr-0003-identity-sessions-and-roles.md) and
[ADR-0012](../04-design-decisions/adr-0012-role-model-and-ai-cost-guard.md).

## External systems

| System | Direction | Purpose | Protocol | Code |
|---|---|---|---|---|
| SECOP II processes dataset `p6dx-8zbt` on `datos.gov.co` | Inbound | Procurement processes (the opportunity read model) | Socrata Open Data API (SODA) over HTTPS | `modules/ingesta/infrastructure/soda.py` |
| SECOP II bidders dataset `hgi6-6wh3` | Inbound | Bidders per process; company participation | SODA over HTTPS | `modules/ofertas/infrastructure/soda.py`, `ingesta/infrastructure/soda.py` |
| SECOP document archive datasets (one per year range: `dmgg-8hin`, `nbae-kzan`, `3skv-9na7`, `kgcd-kt7i`, `f8va-cf4m`) | Inbound | Index of the documents of each process (file name, download URL, identifier) | SODA over HTTPS | `modules/documentos/infrastructure/archivos.py` |
| SECOP document download service | Inbound | The document files themselves | HTTPS, allowlisted official hosts only | `modules/documentos/application/service.py` |
| OpenAI-compatible AI provider (MiniMax, LLMAPI, OpenRouter or SubQ) | Outbound | Structured analysis and vigilance screening | HTTPS `POST /chat/completions` | `modules/ia/infrastructure/cliente.py`, `modules/configuracion_ia/domain/politica.py` |
| Telegram Bot API (`api.telegram.org`) | Outbound | Vigilance alerts to a configured group | HTTPS | `modules/vigilancia/infrastructure/telegram.py` |

Internal infrastructure (PostgreSQL, MinIO, Redis, the observability stack) is described
in [Containers](containers.md); it is part of the system, not of its context.

## Context diagram

```mermaid
flowchart TB
    analyst([Analyst])
    admin([Administrator / Superadministrator])
    sales([Commercial team on Telegram])
    operator([Operator])

    subgraph boundary [LicitData]
        sys[LicitData platform<br/>web, API, workers, data stores]
    end

    soda[(datos.gov.co<br/>SECOP II open datasets)]
    docs[(SECOP document<br/>download service)]
    ai[[AI provider<br/>OpenAI-compatible API]]
    tg[[Telegram Bot API]]

    analyst -->|search, analyze, review| sys
    admin -->|manage users, AI, criteria, sync| sys
    operator -->|deploy, configure, CLI, backups| sys
    sys -->|SODA queries| soda
    sys -->|download documents| docs
    sys -->|structured prompts| ai
    sys -->|alerts| tg
    tg --> sales
```

## Boundaries and constraints

**Data acquisition boundary.** LicitData reads only official open data and the official
download endpoint. The download client sends a `Referer: https://community.secop.gov.co/`
header and accepts only HTTPS URLs whose host belongs to an allowlist
(`DESCARGA_HOSTS_PERMITIDOS`, by default `secop.gov.co`, `datos.gov.co`,
`colombia.gov.co`, `contratacion.gov.co`, `colombiacompra.gov.co`). The public process
pages of SECOP II are protected by reCAPTCHA; the platform does not attempt to read
them. When the official archive has not yet published the documents of a recent process,
an analyst can upload a file manually; the upload is recorded with `origen = 'manual'`.

**AI boundary.** The AI provider receives only the context needed for one analysis or one
screening: process metadata, document metadata, extracted text (capped), bidders, the
company service catalogue and the matches against it. Collection evidence is excluded
from the prompt. Documents are declared untrusted in the system prompt and the model has
no tools. API keys are never returned to clients; they come from the server environment
or are stored encrypted (see
[ADR-0009](../04-design-decisions/adr-0009-ai-providers-and-hybrid-keys.md)).

**Messaging boundary.** Telegram receives only alert messages for processes that passed
the vigilance decision. The bot token is part of the Bot API URL, so the client replaces
any transport error with a message that does not contain the URL before it reaches logs
or the database.

**Tenancy boundary.** The platform serves one company. There is no multi-tenancy: all
accounts share the same opportunities, analyses and catalogues.

**Language boundary.** The user interface, API messages and AI output are in Spanish
because the users and the source data are Colombian. Field names, error codes and this
documentation are language-neutral or in English.

## Scope

In scope:

- Opportunity search, follow-up and export of SECOP II processes.
- Document and bidder collection for a single process, with evidence of every query.
- AI-assisted assessment with human review and question management.
- Close-date alerts inside the application and vigilance alerts on Telegram.
- Administration of users, AI configuration, vigilance criteria and synchronizations.
- Auditing of authentication events and user activity.

Out of scope:

- Submitting bids or interacting with SECOP II on behalf of the company.
- Scraping web pages or bypassing access controls.
- Email delivery (password recovery is administrator-managed, see
  [ADR-0010](../04-design-decisions/adr-0010-administrator-managed-recovery.md)).
- Serving several independent companies from one deployment.
