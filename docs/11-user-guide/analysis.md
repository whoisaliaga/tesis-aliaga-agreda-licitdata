# AI analysis

The **Análisis** page is where LicitData helps you answer the question *should we
bid on this process?* (the page subtitle reads "Perfil Presente: ¿nos conviene
participar en este proceso?"). It brings together the documents, the bidders and
an AI-generated executive report, and records the human decision.

Two rules shape how this page behaves:

1. **The analysis is shared.** There is one analysis per process for the whole
   team. If a colleague already analyzed the process, you see their analysis
   immediately and no new AI work is spent.
2. **The AI recommends; people decide.** Always read the evidence and record your
   own review.

## Opening an analysis

- From the process detail in **Licitaciones**, select **Análisis**; or
- open **Análisis** in the side menu, which lists **Análisis recientes** (*recent
  analyses*) with their state, recommendation and the **Desactualizado** tag when
  applicable. Select one to open it.

If the process has no analysis yet, it **starts automatically** when you open the
page. It also restarts automatically if the existing analysis ended in error or
is outdated. In every other case the existing analysis is shown as it is.

Starting or regenerating an analysis uses one unit of your personal quota of **20
per hour**. Opening an analysis that already exists does not use the quota. If
you exceed the quota, the message tells you how long to wait.

## Following the progress

The header card shows the process name, its code, state and entity, a **Ver en
SECOP** link, the budget, the closing date, whether the company bid
(**Participamos**) and who requested the analysis (**Solicitado por**). The state
tag shows where the analysis is:

| Tag | State | Meaning |
| --- | --- | --- |
| **En cola** | `pendiente` | Waiting for the analysis worker |
| **Recopilando insumos** | `recopilando` | Fetching bidders and documents, downloading files, extracting text |
| **Analizando** | `analizando` | The AI is producing the report |
| **Listo** | `listo` | The report is ready |
| **Error** | `error` | Something failed; the message explains what |
| **Sin IA configurada** | `sin_ia` | Inputs were collected, but no AI provider key is configured |

While it runs, a progress panel shows three steps: **Recopilando insumos**,
**Extrayendo texto** (with *documents with text / total documents*) and
**Analizando**. The analysis runs on the server: you can leave the page and come
back later. It runs only once and becomes available to the whole team.

If the analysis shows no progress for more than three minutes, the page says the
worker was interrupted and suggests **Regenerar**.

## Reading the report

When the analysis is ready, the top of the report shows the **recommendation of
the AI** with its **confidence** as a percentage:

| Recommendation | Meaning |
| --- | --- |
| **Participar** (green) | The AI suggests bidding |
| **No participar** (red) | The AI suggests not bidding |
| **Analizar más** (orange) | The AI suggests gathering more information before deciding |

**Ver oferta en SECOP** opens the official process page. Below, the report is
organized in tabs:

| Tab | Content |
| --- | --- |
| **Resumen** (*summary*) | **Por qué** (*why*: the rationale), **Condiciones para reconsiderar** (*conditions to reconsider*), **Resumen ejecutivo** (*executive summary*), **Información clave** (*key information*) and the **Revisión humana** panel |
| **Riesgos** (*risks*) | The risks identified, ordered by an estimated severity (**ALTA**, **MEDIA**, **BAJA**). The severity is inferred from the wording of each risk; read the risk itself |
| **Preguntas** (*questions*) | Questions to ask the contracting entity, with space to record the answers (see below) |
| **Mercado** (*market*) | **Competencia conocida** (*known competition*) and the **Matriz de la empresa vs requisitos** (*company versus requirements matrix*): for each service, the gap (**Brecha**) and the action (**Acción**); expand a row to see the supporting evidence |
| **Evidencia** (*evidence*) | Citations grouped by document: the quoted text and an **Abrir pág. N** button |
| **Fuentes** (*sources*) | Everything that was collected (see below) |

### Checking the evidence

Every relevant statement of the AI must cite a document and page from the
collected inputs; citations to documents that were not collected are discarded by
the system. In **Evidencia**, select **Abrir pág. N** to open the cited document
in a new tab at that page and verify the quote yourself.

### The sources panel

**Fuentes** (also shown while the analysis runs) explains what the AI worked with:

- Four counters: **Documentos**, **Con texto** (*with text*, extracted or by OCR),
  **Oferentes** (*bidders*) and **Caracteres** (*characters of analyzable text*),
  and a bar with the percentage of documents with text.
- **Faltantes que reducen la confianza** (*gaps that reduce confidence*): missing
  information you should check before deciding. It opens automatically when there
  are gaps.
- **Insumos recopilados** (*collected inputs*): each document with its extraction
  method, pages, characters and state, and any extraction error.
- **Señales del catálogo de servicios** (*service catalog signals*): keyword
  matches between the process and the company's services, with their score. They
  are hints; the AI judges the real relevance.
- **Evidencia de recopilación** (*collection evidence*): one row per query made to
  an official dataset, with the source, the dataset id, the query, the rows
  returned, **OK** or **Error**, and when the dataset was last updated. Zero rows
  means the source reported nothing at that moment; it is not a failure of the
  analysis.
- **Oferentes en el contexto**: the bidders given to the AI, with their NIT.
- **Oferentes (traer desde SECOP)** and **Documentos del proceso**: the bidders and
  documents of the process, described next.

### Bidders and documents

In **Oferentes (traer desde SECOP)**, select **Traer oferentes** (*fetch bidders*)
to query the official bidder dataset. The list shows NIT, supplier name, supplier
code and publication date. Fetching is safe to repeat; it never duplicates.

In **Documentos del proceso**:

- **Traer documentos** (*fetch documents*) indexes the documents of the process
  from the official SECOP archive and schedules their download in the background;
  the list refreshes by itself when they are ready.
- **Subir archivo** (*upload file*) uploads files you downloaded yourself.
- The list shows each document's name, type, size, origin (**Oficial** or
  **Manual**) and state; ready documents have a **Descargar** button.

## When documents or bidders are missing

The official SECOP document archive is a periodic dump, so recent processes can
lack documents for some days. When an analysis finds no documents, a warning
**SECOP no devolvió documentos para este proceso** appears with:

1. **Abrir en SECOP**, to open the process page and download the files;
2. an upload area: drag the files there (PDF, Word, Excel or ZIP; several at once);
3. **Reanalizar ahora** (*re-analyze now*), enabled when the uploads finish; or
   check **Reanalizar automáticamente al terminar de subir** to re-analyze
   automatically after the last upload.

Uploaded files are marked as manual. Each file is limited in size (50 MB by
default) and ZIP files may contain other ZIP files.

When the bidder dataset has no bidders for the process, an information message
explains that open processes may not publish offers until they close.

## Outdated analyses and regeneration

If documents, bidders or process data change after the analysis was produced, the
analysis is tagged **Desactualizado** and a warning **Los insumos cambiaron desde
este análisis** appears. Select **Regenerar** and confirm: documents and bidders
are collected again and a new report is produced. **Regenerar** is disabled while
an analysis is running (unless it is stalled).

## Errors and missing AI configuration

- **Sin IA configurada**: the documents and bidders were collected and saved and
  will be reused, but no AI key is available. Administrators see a **Configurar
  IA** button; analysts should ask an administrator.
- **El análisis falló** (*the analysis failed*): the message explains the cause;
  select **Reintentar** (*retry*). The collected inputs are kept.
- **No se pudo cargar el análisis**: a connection or server problem; the page
  retries automatically.

## Human review

The **Revisión humana** panel, in the **Resumen** tab, records your judgment:

1. Choose **De acuerdo con la IA** (*agree*), **Parcialmente de acuerdo**
   (*partially agree*) or **En desacuerdo** (*disagree*).
2. Optionally write **Notas de revisión** (up to 2,000 characters).
3. Select **Marcar como revisado** (first review) or **Registrar nueva revisión**.

The panel keeps the full history as a timeline: reviewer, date, agreement level,
the AI decision at that moment, and the notes. Review again whenever the
information changes.

## Questions for the entity

The **Preguntas** tab lists the questions the AI suggests asking the contracting
entity, with a counter of answered questions.

- Write the entity's answer (or your clarification) under each question, up to
  4,000 characters, and select **Guardar** (*save*). Answered questions show a
  green check, the author and the date.
- Questions from a previous version of the report are tagged **Pregunta
  anterior**.
- **Historial** (*history*) shows previous versions of each answer with author,
  date and version number.
- **Exportar CSV** downloads all questions and answers as
  `preguntas-<code>.csv`.

## Good practices

- Read **Faltantes que reducen la confianza** before trusting the recommendation.
- Verify at least the citations that support the decisive points.
- Upload missing documents and regenerate rather than deciding on partial inputs.
- Record a review for every decision, even when you agree with the AI.
