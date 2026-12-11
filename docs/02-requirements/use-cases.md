# Use cases

This page details the main use cases of LicitData. Each use case lists its actor,
preconditions, main flow, alternative flows and postconditions, and references
the functional requirements it realizes
([functional requirements](functional-requirements.md)).

## Use case diagram

```mermaid
flowchart LR
    analyst([Analyst])
    admin([Administrator])
    sadmin([Super administrator])
    operator([Operator])
    worker([Ingestion worker])

    subgraph LicitData
        uc1((UC-1 Sign in))
        uc2((UC-2 Find and track<br/>opportunities))
        uc3((UC-3 Analyze a process))
        uc4((UC-4 Review the analysis<br/>and answer questions))
        uc5((UC-5 Upload missing<br/>documents))
        uc6((UC-6 Receive close-date<br/>alerts))
        uc7((UC-7 Manage users))
        uc8((UC-8 Synchronize<br/>SECOP data))
        uc9((UC-9 Configure the AI))
        uc10((UC-10 Vigilance of<br/>new opportunities))
        uc11((UC-11 Audit activity))
    end

    analyst --- uc1
    analyst --- uc2
    analyst --- uc3
    analyst --- uc4
    analyst --- uc5
    analyst --- uc6
    admin --- uc7
    admin --- uc8
    admin --- uc9
    admin --- uc10
    admin --- uc11
    sadmin --- uc9
    operator --- uc8
    worker --- uc8
    worker --- uc6
    worker --- uc10
```

## UC-1 Sign in

| Field | Value |
| --- | --- |
| Actor | Any user |
| Preconditions | The user has an active account |
| Requirements | FR-AUTH-01 … FR-AUTH-05 |

**Main flow**

1. The user opens the application and is redirected to the login page.
2. The user enters e-mail and password and selects **Entrar** (*Sign in*).
3. The API verifies the credentials, issues an access token and sets the refresh
   cookie.
4. The application opens the page the user originally requested, or **Inicio**.

**Alternative flows**

- *3a. Second factor enabled.* The API answers with a challenge; the login page
  asks for the 6-digit code from the authenticator app; the user submits it to
  `/api/v1/auth/mfa/login`; on success, the flow continues at step 4.
- *3b. Invalid credentials.* A generic error is shown. After 5 failures for the
  account or 20 from the IP address in 5 minutes, further attempts are rejected
  until the window passes.
- *3c. Forgotten password.* The user selects **Olvidé mi contraseña** (*I forgot
  my password*); the application explains that an administrator provides a
  one-use recovery link valid for 30 minutes (see UC-7).

**Postconditions**: a session exists; the event is recorded in the access audit.

## UC-2 Find and track opportunities

| Field | Value |
| --- | --- |
| Actor | Analyst |
| Preconditions | Signed in; processes have been synchronized |
| Requirements | FR-OPP-01 … FR-OPP-11 |

**Main flow**

1. The analyst opens **Licitaciones**. By default the list shows open processes,
   newest publication first, 20 per page.
2. The analyst types a search text and selects **Buscar**, and optionally opens
   **Filtros** to filter by state, modality, department, dates, budget, business
   area, city or number of responses.
3. The list, the counters of the KPI strip and the active filter chips update.
4. The analyst selects a row; a drawer shows the process detail.
5. The analyst selects **Seguir** (*Follow*) to track the process.

**Alternative flows**

- *2a.* The analyst selects a KPI card (*Abiertas*, *En curso*, *Seguidas*, *Con
  oferta propia*) to apply that view.
- *2b.* The analyst saves the current filters as a named view.
- *4a.* The analyst exports the current list with **Exportar CSV**.
- *4b.* The analyst moves through the list with `j`/`k` and opens a row with
  `Enter`; inside the drawer, the arrows open the previous or next process.

**Postconditions**: followed processes appear in *Mis seguidas*, produce
close-date alerts and are excluded from retention.

## UC-3 Analyze a process

| Field | Value |
| --- | --- |
| Actor | Analyst |
| Preconditions | Signed in; the process exists |
| Requirements | FR-ANA-01 … FR-ANA-11, FR-DOC-01 … FR-DOC-06, FR-BID-01 |

```mermaid
sequenceDiagram
    autonumber
    actor U as Analyst
    participant W as Web
    participant A as API
    participant Q as Analysis worker
    participant S as datos.gov.co
    participant L as AI provider

    U->>W: Select "Análisis" in the process drawer
    W->>A: GET /analisis/presente/{codigo}
    alt no analysis (404), or error, or outdated
        W->>A: POST /analisis/presente/{codigo}
        A->>A: Consume quota unit, create or reuse analysis
        A-->>W: 202 Accepted (pendiente)
    end
    loop until final state
        W->>A: GET /analisis/presente/{codigo} (and /progreso while collecting)
    end
    Q->>A: (database) take queued analysis
    Q->>S: Bidders and document index queries
    Q->>Q: Download, extract text, OCR
    Q->>L: Prompt with untrusted context + JSON schema
    L-->>Q: JSON report
    Q->>Q: Validate, discard unknown citations, store (listo)
    W-->>U: Recommendation, tabs, evidence
```

**Main flow**

1. From the process drawer, the analyst selects **Análisis**.
2. If the process has no analysis, the application requests one automatically;
   otherwise it shows the existing shared analysis.
3. While the analysis runs, the page shows its steps: *Recopilando insumos*
   (collecting inputs), *Extrayendo texto* (with documents with text over total)
   and *Analizando*. The analyst can leave the page.
4. When the state becomes `listo`, the page shows the recommendation with its
   confidence and the tabs *Resumen*, *Riesgos*, *Preguntas*, *Mercado*,
   *Evidencia* and *Fuentes*.

**Alternative flows**

- *2a. Quota exhausted.* The API answers `429` with the seconds to wait.
- *3a. No documents in the archive.* A warning explains that the official archive
  has not published documents for this process yet and offers to open the process
  on SECOP and upload the files (UC-5).
- *3b. No bidders.* An information message explains that open processes may not
  publish offers until they close.
- *3c. No AI key.* The analysis ends in `sin_ia`; the collected inputs are kept;
  administrators see a shortcut to **Configuración IA**.
- *3d. Provider or validation failure.* The analysis ends in `error` with the
  message; **Reintentar** (*Retry*) queues it again.
- *3e. Stalled.* No progress for more than three minutes; the page suggests
  **Regenerar**.

**Postconditions**: one analysis per process is stored with its context,
collection evidence, result, model and prompt version, and token usage.

## UC-4 Review the analysis and answer questions

| Field | Value |
| --- | --- |
| Actor | Analyst, bid manager |
| Preconditions | The analysis is `listo` |
| Requirements | FR-ANA-11 … FR-ANA-13 |

**Main flow**

1. The analyst reads the rationale, conditions, executive summary and key
   information in *Resumen*.
2. In *Evidencia*, the analyst selects **Abrir pág. N** to open the cited
   document at the cited page.
3. In *Revisión humana*, the analyst selects an agreement level and writes notes,
   then **Marcar como revisado** (*Mark as reviewed*).
4. In *Preguntas*, the bid manager writes the entity's answer to each question
   and saves it.

**Alternative flows**

- *3a.* Later reviews are added with **Registrar nueva revisión**; the history is
  kept as a timeline.
- *4a.* Editing an answer creates a new version; **Historial** shows previous
  versions; **Exportar CSV** downloads all answers.

**Postconditions**: reviews and answer versions are stored with author and time;
the activity log records the actions.

## UC-5 Upload missing documents

| Field | Value |
| --- | --- |
| Actor | Analyst |
| Preconditions | The process exists; the official archive lacks some documents |
| Requirements | FR-DOC-03, FR-ANA-08, FR-ANA-09 |

**Main flow**

1. The analyst downloads the files from the process page on SECOP.
2. In the analysis page, the analyst drags the files (PDF, Word, Excel or ZIP) to
   the upload area.
3. Each file is uploaded, stored with origin `manual`, and its text is extracted.
4. The analyst selects **Reanalizar ahora** (*Re-analyze now*).

**Alternative flows**

- *4a.* With **Reanalizar automáticamente al terminar de subir** checked, the
  analysis is regenerated automatically when the last upload finishes.
- *3a.* A file exceeding the size limit or of an unsupported type is rejected
  with a message.

**Postconditions**: the analysis is regenerated with the new documents.

## UC-6 Receive close-date alerts

| Field | Value |
| --- | --- |
| Actor | Analyst (receiver); ingestion worker (producer) |
| Preconditions | Alert preferences saved (or defaults: 5, 3, 1 days, followed and participated) |
| Requirements | FR-NOT-01 … FR-NOT-03 |

**Main flow**

1. The worker generates, once a day, the notifications for processes in the
   user's scope whose closing date falls on one of the chosen thresholds.
2. The bell in the header shows the unread count.
3. The analyst opens **Notificaciones** and selects an alert, which is marked as
   read and opens the process in **Licitaciones**.

**Postconditions**: at most one notification per user, process, threshold and
closing date.

## UC-7 Manage users

| Field | Value |
| --- | --- |
| Actor | Administrator or super administrator |
| Preconditions | Signed in with a privileged role |
| Requirements | FR-ADM-01 … FR-ADM-04, FR-AUTH-08 |

**Main flow**

1. The administrator opens **Administración / Usuarios** and selects **Nuevo
   usuario** (*New user*).
2. The administrator enters e-mail, name, temporary password and a role among
   those they may manage.
3. The new user signs in and changes the temporary password in **Mi perfil**.

**Alternative flows**

- *Change role or state.* The administrator changes the role or activates or
  deactivates the account; the server rejects changes outside the hierarchy.
- *Recover access.* The administrator opens **Restablecer contraseña** for the
  user and either sets a new temporary password (shared through a secure channel)
  or generates a one-use recovery link, valid for 30 minutes, and copies it.

**Postconditions**: the change is recorded in the activity log and, for password
operations, in the access audit.

## UC-8 Synchronize SECOP data

| Field | Value |
| --- | --- |
| Actor | Ingestion worker (scheduled); administrator (on demand); operator (CLI) |
| Requirements | FR-ING-01 … FR-ING-06 |

**Main flow (scheduled)**

1. Every 24 hours the worker queries dataset `p6dx-8zbt` for processes published
   or modified in the last two days.
2. It inserts new processes and updates existing ones.
3. It refreshes bidders, marks company participation, generates the day's
   close-date alerts and indexes documents of open processes.
4. It records the run with its window, state and counters.

**Alternative flows**

- *On demand.* An administrator selects an optional date range in
  **Administración / Sincronización** and starts a run; the API queues it
  (`202 Accepted`) and the worker executes it.
- *CLI.* An operator runs `python -m licitdata.cli backfill` or `sincronizar`.

## UC-9 Configure the AI

| Field | Value |
| --- | --- |
| Actor | Administrator; super administrator for keys |
| Requirements | FR-AI-01 … FR-AI-04 |

**Main flow**

1. The administrator opens **Administración / Configuración IA**, selects a
   provider card and a model, and saves.
2. The administrator tests the connection; the result shows success or the
   provider's error.

**Alternative flow (keys)**

- If the provider has no key, a super administrator pastes it and selects
  validate-and-save; the key is tested against the provider and stored encrypted
  only if valid. If the key comes from the server environment, the UI shows the
  environment variable name and does not allow changes.

## UC-10 Vigilance of new opportunities

| Field | Value |
| --- | --- |
| Actor | Ingestion worker; administrator (criteria) |
| Preconditions | `VIGILANCIA_ENABLED=true`; for messages, `TELEGRAM_ENABLED=true` with bot token and chat id |
| Requirements | FR-VIG-01 … FR-VIG-07 |

```mermaid
flowchart TD
    start([Pass every 60 min]) --> hours{Within working<br/>hours?}
    hours -- no --> stop([Skip])
    hours -- yes --> crit{Criteria saved?}
    crit -- no --> aionly[Every candidate goes to the AI<br/>within the daily cap]
    crit -- yes --> cand[Select open candidates<br/>changed since last screening]
    cand --> excl{Exclusion or budget<br/>out of range?}
    excl -- yes --> discard[Discard]
    excl -- no --> score[Score: keywords ≤60, area +20,<br/>entity +10, budget +10]
    score --> band{Band}
    band -- "< lower (30)" --> discard
    band -- ">= upper (80)" --> notify[Queue Telegram message]
    band -- grey --> cap{Daily AI cap<br/>left?}
    cap -- no --> postpone[Postpone to next pass]
    cap -- yes --> ai[AI screening:<br/>interest 0-100, notify/discard]
    ai --> thr{notify and<br/>interest ≥ threshold?}
    thr -- yes --> notify
    thr -- no --> discard
    aionly --> thr
```

## UC-11 Audit activity

| Field | Value |
| --- | --- |
| Actor | Administrator |
| Requirements | FR-AUD-01 … FR-AUD-04 |

**Main flow**

1. The administrator opens **Administración / Auditoría** to review access events,
   filtering by success or failure.
2. The administrator opens **Administración / Actividad** to see what users did,
   filtering by e-mail, action and date range.
