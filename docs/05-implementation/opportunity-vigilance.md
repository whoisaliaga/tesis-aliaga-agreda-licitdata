# Opportunity vigilance

Opportunity vigilance watches newly published or changed open tenders and alerts
the organisation through Telegram when one looks worth a human review. The full
analysis described in [AI-assisted analysis](ai-analysis.md) is too expensive to
run on every tender, so vigilance uses a lightweight triage ("screening") that
looks only at metadata and decides most cases with deterministic rules.

The feature lives in `backend/src/licitdata/modules/vigilancia/` and runs inside
the ingestion worker (see [Workers and CLI](workers-and-cli.md)). It is disabled
by default and is enabled with `VIGILANCIA_ENABLED=true`.

## Design goal: bounded cost

The module docstring in `application/service.py` states the central design
constraint: cost is bounded by four gates applied in order.

```mermaid
flowchart TD
    T[Open tenders] --> G1{1. Within working<br/>hours window?}
    G1 -- no --> X1[Do nothing]
    G1 -- yes --> G2[2. Deterministic pre-filter:<br/>open, matches criteria,<br/>changed since last screening]
    G2 --> G3{3. Rule-based score band}
    G3 -- descartada / baja --> D[Store 'descartar'<br/>no AI call]
    G3 -- alta --> N[Store 'notificar'<br/>no AI call<br/>enqueue Telegram]
    G3 -- gris --> G4{4. Daily AI cap<br/>and AI available?}
    G4 -- no --> P[Postpone to next pass<br/>nothing stored]
    G4 -- yes --> AI[AI screening]
    AI -->|notificar and interes >= umbral| N2[Enqueue Telegram]
    AI -->|otherwise| D2[Store result]
```

1. **Working hours.** Outside the configured window nothing runs: no model calls
   and no messages.
2. **Pre-filter.** Only open tenders that match the minimum criteria and whose
   data changed since their last screening are considered.
3. **Rule-based score.** Obvious cases are decided by code. Only the grey zone
   reaches the model.
4. **Daily cap.** Model calls never exceed `VIGILANCIA_MAX_SCREENINGS_DIA`
   (default 20) per calendar day. Grey-zone candidates beyond the cap are
   postponed, not stored, so they are retried on the next pass.

## Working-hours window (`domain/horario.py`)

`dentro_de_horario(now, zone, start, end, days)` evaluates the window in the
configured time zone (`VIGILANCIA_ZONA`, default `America/Bogota`), never in UTC,
because working hours are local. Days use ISO numbering (1 = Monday). The default
window is 08:00 to 18:00, Monday to Friday (`VIGILANCIA_HORA_INICIO`,
`VIGILANCIA_HORA_FIN`, `VIGILANCIA_DIAS`). A window with equal start and end
never opens; a start later than the end crosses midnight. A naive timestamp is
rejected with an error, which prevents silent time-zone bugs.

## Candidate selection (`infrastructure/repository.py`)

`candidatos()` returns open tenders (the same definition used by the tender
search, see [Tender search and catalogs](tender-search.md)) for which no screening
exists with `created_at >= updated_at`. Because the ingestion upsert only moves
`updated_at` on real change, a tender re-enters the candidate set exactly when
its data changes.

Optional SQL conditions narrow the set further:

- `monto_estimado >= <minimum>` when a minimum amount is configured;
- `area_codigos && <areas>` (array overlap) when business areas are configured;
- `search_vector @@ plainto_tsquery('spanish', <keyword>)` combined with `OR`
  for each keyword.

Candidates are ordered by publication date (newest first) and limited to the
batch size (`VIGILANCIA_LOTE`, default 10).

### Fingerprint

`Candidato.huella()` is a SHA-256 over a canonical JSON of the fields the
screening uses: name, description, entity, amount, currency, closing date,
business areas, participation flag and `updated_at`. Screenings are unique per
`(licitacion_id, input_hash)`, so the same state of a tender is never paid for
twice, even if the time-based filter were bypassed.

## Rule-based scoring (`domain/scoring.py`)

Administrators define scoring criteria (`CriteriosScoring`), stored as JSON in
the single-row table `vigilancia_criterios`:

| Field | Meaning |
| --- | --- |
| `keywords` | Map of phrase to weight (1-100) |
| `exclusiones` | Phrases that discard a tender outright |
| `areas` | Business-area codes of interest |
| `entidades` | Priority contracting entities |
| `monto_minimo`, `monto_maximo` | Amount range |
| `banda_baja`, `banda_alta` | Band thresholds (defaults 30 and 80) |

`puntuar(candidate, criteria)` computes a score from 0 to 100 on the normalised
text of name and description (lower case, accents removed, single spaces).
Phrases match on word boundaries, so `"red"` does not match inside `"redes"`.

| Step | Effect |
| --- | --- |
| Any exclusion phrase present | Score 0, band `descartada` |
| Amount below minimum or above maximum | Score 0, band `descartada` |
| Each keyword present | Adds its weight; keyword points are capped at 60 |
| Business area overlaps | +20 |
| Entity matches a priority entity | +10 |
| Amount known and a minimum is configured (already within range) | +10 |
| Total | Capped at 100 |

The band follows from the thresholds: `alta` when `score >= banda_alta`, `baja`
when `score < banda_baja`, and `gris` otherwise. Every contribution produces a
human-readable reason prefixed with `[Reglas]` (for example
`[Reglas] Keyword '<phrase>' (+<weight>)` or `[Reglas] Área de interés (+20)`), so each automatic decision is
explainable and auditable. The cap on keyword points prevents a long list of weak
keywords from pushing a tender into the high band without any structural signal
(area, entity or amount).

### Criteria validation (`application/criterios.py`)

`validar()` normalises phrases and removes duplicates, and rejects inconsistent
criteria with a business-rule error: at least one keyword is required, weights
must be between 1 and 100, bands must satisfy `0 <= baja < alta <= 100`, and
amounts must be non-negative with minimum not greater than maximum. The admin
endpoints `GET` and `PUT /api/v1/admin/vigilancia/criterios` read and save the
criteria (admin or superadmin), and saving is recorded in the activity audit.

## Execution modes (`application/service.py`)

`VigilanciaService.ejecutar(now)` chooses between two modes.

**Band mode** (criteria saved). Candidates are pre-filtered by the saved
keywords and minimum amount. For each candidate without a screening for its
fingerprint:

- bands `descartada`, `baja` or `alta` are stored immediately with
  `modelo = 'reglas'`, zero tokens and the rule reasons; `alta` also enqueues a
  Telegram message;
- band `gris` goes to the model if it is available and the daily cap has room;
  otherwise it is postponed.

**AI-only mode** (no criteria saved). Every candidate selected with the
environment criteria (`VIGILANCIA_AREA_CODIGOS`, `VIGILANCIA_KEYWORDS`,
`VIGILANCIA_MONTO_MINIMO`) is screened by the model, within the daily cap. Absent
criteria never mean "discard everything".

The daily count (`screenings_hoy`) includes only screenings whose model is not
`reglas`: rule decisions are free and do not consume the cap. The count is taken
on the calendar day of the configured zone.

A pass returns a `ResultadoVigilancia` with candidates, evaluated, notified,
errors, rule-resolved and postponed counts, and flags for the reasons a pass was
skipped (disabled, outside hours, no cap, no AI). The worker turns these into the
metrics `vigilancia_decisiones_total` (by origin `reglas` or `ia`) and
`vigilancia_pospuestas_total`.

## AI screening (`infrastructure/analizador.py`)

`AnalizadorScreeningLLMAPI` reuses the provider configuration and the
OpenAI-compatible client of the analysis feature. It does not download documents,
run OCR or collect bidders: it sends only the candidate's metadata (code, name,
description, entity, amount, currency, closing date, areas, participation) and
the organisation's criteria. Saved criteria take precedence; the environment
criteria are the fallback.

The system prompt (`SISTEMA_SCREENING` in `modules/ia/application/prompts.py`)
asks the model to decide whether the process deserves human attention and
contains the same untrusted-data and no-invention rules as the full analysis,
plus an explicit bias toward caution: notify only with a concrete signal of fit,
and discard when in doubt. The output schema is:

```json
{"interes": 0, "decision": "notificar | descartar", "motivos": [], "senales": []}
```

`validar_screening()` validates the structure and normalises the decision: only
`notificar` (or `notificar oportunidad`) yields a notification; anything else
becomes `descartar`. A tender is notified only when the decision is `notificar`
**and** `interes >= VIGILANCIA_UMBRAL` (default 70). A failed AI call is stored
as a screening in state `error` and counted, without stopping the pass.

## Telegram delivery

### Outbox

Notifications are not sent inline. `encolar_envio()` inserts a row into
`vigilancia_envios` with `ON CONFLICT (licitacion_id, canal, tipo) DO NOTHING`,
which guarantees **at most one message per tender** for the screening channel,
regardless of how many times the tender is re-screened. This outbox separates
the decision from the delivery and makes delivery retryable.

`despachar(now)` runs after each screening pass, only when vigilance and
Telegram (`TELEGRAM_ENABLED`) are enabled, within working hours and with a bot
token and chat identifier configured. It takes up to 20 pending messages in
creation order, joins the latest screening for each, formats and sends them. A
failure increments the attempt counter and stores the error; after
`TELEGRAM_MAX_INTENTOS` (default 3) the message is marked `error` and no longer
retried. Results are counted in `vigilancia_alertas_total` by `enviada` or
`fallida`.

### Message format (`domain/mensaje.py`)

`formatear_mensaje()` produces Telegram HTML designed to be read on a phone at a
glance, in this order:

1. interest level with a colour marker (high at 80 or more, medium at 60 or more,
   low otherwise), a ten-segment bar and the score out of 100;
2. the tender name (up to 180 characters);
3. entity, formatted amount and closing date with a relative hint ("closes
   today", "closes tomorrow", "in N days", "already closed") computed in the
   configured zone;
4. up to three reasons (up to 170 characters each), and whether the evaluation
   came from the vigilance rules or from the AI;
5. inline buttons to open the tender in LicitData (`APP_PUBLIC_URL`) and in
   SECOP.

All user-derived text is HTML-escaped. Buttons are added only for public URLs,
because Telegram rejects buttons pointing to `localhost` or hosts without a
domain.

### Client (`infrastructure/telegram.py`)

`TelegramClient` posts to the Bot API `sendMessage` method with httpx and a
15-second timeout. The bot token is part of the URL, so the client never chains
the original httpx exception: errors are replaced by messages that contain only
the exception type or HTTP status. This prevents the token from reaching logs or
the `ultimo_error` column. A response with `ok: false` is reported with the
description returned by Telegram, truncated to 300 characters.

## Configuration summary

| Variable | Default | Purpose |
| --- | --- | --- |
| `VIGILANCIA_ENABLED` | `false` | Master switch |
| `VIGILANCIA_ZONA` | `America/Bogota` | Time zone of the window and the daily cap |
| `VIGILANCIA_HORA_INICIO` / `VIGILANCIA_HORA_FIN` | `8` / `18` | Working hours |
| `VIGILANCIA_DIAS` | `1,2,3,4,5` | Working days (ISO) |
| `VIGILANCIA_INTERVALO_MINUTOS` | `60` | Time between passes |
| `VIGILANCIA_MAX_SCREENINGS_DIA` | `20` | Daily AI call cap |
| `VIGILANCIA_LOTE` | `10` | Candidates per pass |
| `VIGILANCIA_AREA_CODIGOS`, `VIGILANCIA_KEYWORDS`, `VIGILANCIA_MONTO_MINIMO` | empty, empty, `0` | Fallback criteria when none are saved |
| `VIGILANCIA_UMBRAL` | `70` | Minimum AI interest to notify |
| `TELEGRAM_ENABLED` | `false` | Enables delivery |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | empty | Bot credentials and destination chat |
| `TELEGRAM_MAX_INTENTOS` | `3` | Delivery attempts per message |

## Limitations

- Screening sees metadata only; a tender whose relevance is visible only in its
  documents can be missed. The full analysis remains available on demand.
- Keyword matching is lexical; synonyms must be listed explicitly.
- Delivery targets a single Telegram chat; per-user routing is not implemented.
- The daily cap can postpone grey-zone tenders for several passes on busy days.
