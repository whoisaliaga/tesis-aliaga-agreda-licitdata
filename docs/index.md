# LicitData

LicitData is a thesis project developed by Manuel Aliaga and Oscar Agreda at the Pontificia
Universidad Católica del Perú (PUCP), Peru.

It is a platform for commercial intelligence on Colombian public procurement. It ingests the SECOP II
datasets, builds a searchable read model of opportunities, extracts and indexes the tender documents,
produces an evidence-grounded analysis with an AI model, and watches new opportunities against an
editable set of criteria so that the interesting ones arrive as a notification instead of being
found by hand.

## What the platform does

| Capability | Outcome |
| --- | --- |
| Ingestion | The opportunities, bidders and catalogues of SECOP II are synchronised idempotently |
| Search | Paged, filtered and fuzzy search over opportunities, with CSV export |
| Documents | Tender documents are downloaded, text-extracted (PDF, OCR, DOCX, XLSX) and indexed |
| Present analysis | A profile-driven analysis produces a summary, risks, questions, an evidence table and a recommendation |
| Vigilance | New opportunities are scored deterministically, screened by AI inside business hours, and delivered to Telegram |
| Administration | Users and roles, activity and authentication audit, synchronization, AI configuration and vigilance criteria |
| Security | Session handling with rotation and MFA, role enforcement, encrypted secrets, sanitised logs |

## Architecture at a glance

```mermaid
flowchart LR
    SECOP[SECOP II datasets] -->|ingestion| API
    API[API service] --> DB[(PostgreSQL)]
    API --> REDIS[(Redis)]
    API --> S3[(Object storage)]
    WORKER[Worker] --> DB
    WORKER -->|documents| S3
    WORKER -->|analysis| LLM[AI provider]
    WORKER -->|alerts| TG[Telegram]
    WEB[Web frontend] -->|REST| API
    DB -->|metrics| PROM[Prometheus]
    PROM --> GRAF[Grafana]
```

## Where to start

| If you want to | Read |
| --- | --- |
| Understand the problem and the objectives | [Introduction](01-introduction/index.md) |
| Know what the system must do | [Requirements](02-requirements/index.md) |
| Understand the design | [Architecture](03-architecture/index.md) |
| Understand why it is designed this way | [Design decisions](04-design-decisions/index.md) |
| See how it is implemented | [Implementation](05-implementation/index.md) |
| Understand the data | [Data](06-data/index.md) |
| Use the API | [API](07-api/index.md) |
| See how quality is established | [Quality](08-quality/index.md) |
| Understand security and governance | [Security and governance](09-security-and-governance/index.md) |
| Run and operate it | [Operations](10-operations/index.md) |
| Use the interface | [User guide](11-user-guide/index.md) |
| Work on the code | [Development](12-development/index.md) |

## Documentation map

| Section | Contents |
| --- | --- |
| [01 Introduction](01-introduction/index.md) | Motivation, objectives and scope, solution overview, glossary |
| [02 Requirements](02-requirements/index.md) | Stakeholders, use cases, user stories, functional and non-functional requirements, limitations |
| [03 Architecture](03-architecture/index.md) | System context, containers, backend, frontend, flows and quality attributes |
| [04 Design decisions](04-design-decisions/index.md) | The architecture decision records |
| [05 Implementation](05-implementation/index.md) | Backend structure, ingestion, search, documents, AI analysis, vigilance, notifications, frontend |
| [06 Data](06-data/index.md) | Relational model, reference catalogues, analysis persistence, indexing, lifecycle |
| [07 API](07-api/index.md) | Authentication, endpoint reference, conventions, generated reference |
| [08 Quality](08-quality/index.md) | Test strategy, quality gates, test catalogue, security testing, performance, acceptance |
| [09 Security and governance](09-security-and-governance/index.md) | Threat model, authentication, authorization, data protection, AI security, ISO/IEC 27001 and 42001 governance |
| [10 Operations](10-operations/index.md) | Installation, configuration, deployment, observability, backup, runbooks, support |
| [11 User guide](11-user-guide/index.md) | Getting started, opportunities, analysis, notifications |
| [12 Development](12-development/index.md) | Environment setup, repository layout, coding standards, contract, testing, workflow, commands |

## Quick start

```bash
cp env.example .env      # set the secrets and the public URL
make up                  # build and start the stack
make crear-admin EMAIL=admin@example.com
```

The detailed steps are in [installation](10-operations/installation.md).
