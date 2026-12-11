# 1. Introduction

LicitData is a thesis project developed by Manuel Aliaga and Oscar Agreda at the Pontificia Universidad Católica del Perú (PUCP), Peru.

LicitData is a public procurement intelligence platform for **SECOP II**, the
transactional electronic procurement system of the Colombian State. It ingests the
official open data that the Colombian procurement agency publishes on
`datos.gov.co`, collects the documents and the bidders of each procurement process
on demand, extracts the text of those documents (including OCR for scanned PDFs),
and produces an evidence-based, AI-assisted executive report that helps a
commercial team decide whether to bid. A person always reviews the AI result and
makes the final decision.

This section introduces the project. It explains the problem it addresses, the
objectives and the scope of the system, and gives a high-level view of the
solution before the detailed chapters on requirements, architecture and
implementation.

## Contents

| Page | What it covers |
| --- | --- |
| [Motivation and problem statement](motivation-and-problem.md) | The public procurement context in Colombia, the information problem faced by bidders, and why a dedicated platform is justified |
| [Objectives and scope](objectives-and-scope.md) | General and specific objectives, scope boundaries, target users and the product principles that guide every design decision |
| [Solution overview](solution-overview.md) | What LicitData does end to end, its capability map, the main data flow, the technology stack and the repository layout |
| [Glossary](glossary.md) | Procurement, data, AI and engineering terms used throughout the documentation |

## The project at a glance

| Aspect | Summary |
| --- | --- |
| Domain | Public procurement (Colombia, SECOP II) |
| Users | Commercial analysts and bid managers of a bidding company; platform administrators |
| Data sources | Official SECOP open datasets on `datos.gov.co` (Socrata SODA API) and the official SECOP document archive datasets; no web scraping |
| Core value | One shared place to find opportunities, collect documents and bidders once, and obtain an AI report with citations that a human reviews |
| Architecture | Modular monolith: FastAPI backend, React single-page application, PostgreSQL, S3-compatible object storage (MinIO), optional Redis, two background workers |
| AI | OpenAI-compatible large language model providers selected by an administrator; strict JSON output contract validated by the backend |
| Interface language | Spanish (the users are Colombian); this documentation is in English |
| Source of truth | The code and configuration in this repository; every page cites repository paths |

## How to read this documentation

The documentation follows the order in which a thesis reader usually needs it:

1. **Introduction** (this section): context, motivation, objectives, scope.
2. [Requirements](../02-requirements/index.md): actors, functional and
   non-functional requirements, user stories, use cases, limitations and future work.
3. [Architecture](../03-architecture/index.md) and
   [design decisions](../04-design-decisions/index.md): the structure of the system
   and the rationale behind it.
4. [Implementation](../05-implementation/index.md), [data](../06-data/index.md) and
   [API](../07-api/index.md): how each module is built.
5. [Quality](../08-quality/index.md) and
   [security and governance](../09-security-and-governance/index.md): how the system
   is verified and protected.
6. [Operations](../10-operations/index.md), the [user guide](../11-user-guide/index.md)
   and [development](../12-development/index.md): how the system is run, used and
   extended.

## Conventions

- Repository paths are written relative to the repository root, for example
  `backend/src/licitdata/modules/analisis/`.
- Spanish identifiers from the code (module names such as `licitaciones`,
  `ingesta`, `vigilancia`) and the Spanish labels of the user interface are kept
  as they appear in the system, with an English explanation next to them.
- Dates are stored in UTC and displayed in the `America/Bogota` time zone, as the
  system does.
