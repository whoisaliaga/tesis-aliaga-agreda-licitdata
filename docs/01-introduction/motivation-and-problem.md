# Motivation and problem statement

## Context: public procurement in Colombia

Colombian public entities publish their procurement processes on **SECOP II**
(*Sistema Electrónico de Contratación Pública*), the transactional e-procurement
platform operated by the national public procurement agency. Every process has a
public page with its schedule, its budget, its terms documents (*pliegos*) and
annexes, and, once offers are received, the list of bidders.

In parallel, the agency publishes the same information as **open data** on
`datos.gov.co`, the national open data portal, through the Socrata Open Data API
(SODA). LicitData relies on these official datasets exclusively:

| Dataset id | Content | Used by |
| --- | --- | --- |
| `p6dx-8zbt` | SECOP II procurement processes | Daily ingestion (`backend/src/licitdata/modules/ingesta/infrastructure/soda.py`) |
| `hgi6-6wh3` | Bidders (*proponentes*) per process | Bidder collection (`backend/src/licitdata/modules/ofertas/infrastructure/soda.py`) |
| `dmgg-8hin`, `nbae-kzan`, `3skv-9na7`, `kgcd-kt7i`, `f8va-cf4m` | SECOP document archive (*SECOP Archivos*), one dataset per year range | Document index (`backend/src/licitdata/modules/documentos/infrastructure/archivos.py`) |

The data exists and is public. The difficulty lies in turning it into a decision.

## The problem

A company that sells to the Colombian State has to answer the same question for
every opportunity: **should we bid?** Answering it requires work that is
fragmented, repetitive and error-prone:

1. **Finding opportunities.** New processes are published every day. The
   relevant ones must be filtered by state, modality, region, budget, entity and
   business area, and tracked until they close.
2. **Collecting the documents.** The terms documents and annexes are scattered
   files: PDFs (often scanned), Word and Excel files, and ZIP archives that may
   contain other ZIP archives. Each analyst downloads them by hand, often the same
   files several times across the team.
3. **Understanding the requirements.** The relevant information (eligibility
   requirements, deadlines, guarantees, technical conditions, evaluation criteria)
   is buried in long documents. Reading them takes hours per process.
4. **Assessing the competition.** Who else is bidding lives in a different dataset
   from the process itself, so it has to be looked up separately.
5. **Matching against the company's capabilities.** The analyst must judge
   whether the company's own service catalog covers what the entity asks for and
   what gaps must be closed.
6. **Not missing deadlines.** Closing dates must be monitored for every process
   the team cares about.
7. **Keeping a trace.** Decisions, their rationale, the questions to ask the
   entity and the answers received are usually lost in e-mail and spreadsheets.

Generic search on the procurement portal solves only the first step, and only
partially. Large language models can read documents quickly, but used naively
they introduce new risks: unsupported claims, hidden missing information,
prompt injection from untrusted documents, uncontrolled cost and decisions taken
without human accountability.

## Why a dedicated platform

LicitData addresses these problems with a single shared workspace grounded in
official data:

| Problem | How LicitData addresses it | Where in the code |
| --- | --- | --- |
| Finding opportunities | Daily ingestion of SECOP II processes; server-side search combining Spanish full-text search, accent-insensitive matching and trigram similarity; rich filters; saved views; follow and participation flags | `backend/src/licitdata/modules/ingesta/`, `backend/src/licitdata/modules/licitaciones/` |
| Collecting documents | On-demand indexing from the official archive, download to object storage once per process, manual upload when the archive lags | `backend/src/licitdata/modules/documentos/` |
| Understanding requirements | Text extraction for PDF, DOCX, XLSX and nested ZIP; OCR for scanned PDFs; AI executive report with mandatory citations to document and page | `backend/src/licitdata/modules/analisis/application/extractor.py`, `backend/src/licitdata/modules/ia/` |
| Assessing competition | Bidders fetched from the official bidder dataset, shown in the analysis context and used by the AI | `backend/src/licitdata/modules/ofertas/` |
| Matching capabilities | Keyword signals against the company's service catalog; a company-versus-requirements matrix in the AI report | `backend/src/licitdata/modules/analisis/` |
| Not missing deadlines | In-app close-date alerts according to each user's preferences; optional opportunity vigilance with Telegram messages | `backend/src/licitdata/modules/notificaciones/`, `backend/src/licitdata/modules/vigilancia/` |
| Keeping a trace | One shared analysis per process, human review history, versioned answers to the entity questions, activity log and access audit | `backend/src/licitdata/modules/analisis/`, `backend/src/licitdata/modules/auditoria/` |

## Research and engineering questions

The project is also an engineering study. The repository makes it possible to
examine, with working code and tests, questions such as:

- How can an AI assistant be integrated into a decision process so that it
  **assists but does not decide**? (Human review is a first-class entity; the AI
  output is a validated JSON contract; every recommendation carries a confidence
  and conditions.)
- How can **evidence and missing information** be made visible instead of hidden?
  (Each analysis records the queries made to every source and the number of rows
  returned; missing inputs are listed as "gaps that reduce confidence".)
- How can **AI cost** be bounded in a multi-user system? (A shared analysis per
  process, a per-user sliding-window quota on regenerations, a rules-first
  vigilance pipeline with a daily cap on model calls.)
- How far can a **modular monolith** with strict layering (domain, application,
  infrastructure, api) go for a small team, compared with a distributed design?
- How can a small system adopt **security and AI governance practices** aligned
  with ISO/IEC 27001 and ISO/IEC 42001 without the overhead of certification?

The answers are developed in the [architecture](../03-architecture/index.md),
[design decisions](../04-design-decisions/index.md) and
[security and governance](../09-security-and-governance/index.md) sections.

## Design stance

Three choices follow from the problem and shape the whole system:

1. **Official data only.** LicitData never scrapes websites. All data comes from
   the official datasets listed above. When the document archive has not yet
   published the files of a recent process, the system says so explicitly and lets
   the analyst upload the files manually, marking them with their origin.
2. **Store once, share always.** A process, its documents, its bidders and its
   analysis are stored once and shared by the whole team. Two analysts who open the
   same process see the same analysis, and the AI runs once.
3. **Evidence before opinion.** The AI must cite the document and page that
   support its statements; the system records what each source returned; and a
   person records agreement or disagreement with the recommendation.

Continue with [objectives and scope](objectives-and-scope.md).
