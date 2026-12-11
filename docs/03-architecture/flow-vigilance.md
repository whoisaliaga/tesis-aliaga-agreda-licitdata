# Flow: Opportunity Vigilance

Vigilance watches the opportunity read model during business hours and alerts the
commercial team on Telegram when an open process looks relevant for the company. Its
design minimises AI cost and keeps every decision explainable: deterministic rules
decide the obvious cases and only an uncertain "grey band" reaches the AI model. The
rationale is in [ADR-0013](../04-design-decisions/adr-0013-rule-first-vigilance.md).

Code: `backend/src/licitdata/modules/vigilancia/` (`application/service.py`,
`domain/scoring.py`, `domain/horario.py`, `domain/mensaje.py`, `domain/models.py`,
`application/criterios.py`, `infrastructure/repository.py`,
`infrastructure/analizador.py`, `infrastructure/telegram.py`), invoked from
`backend/src/licitdata/workers/sync_diario.py`.

## Activation and schedule

Vigilance runs inside the `worker` process and is independent of `SYNC_ENABLED`.

| Setting | Default | Meaning |
|---|---|---|
| `VIGILANCIA_ENABLED` | `false` | Master switch; nothing is selected or evaluated when off |
| `VIGILANCIA_ZONA` | `America/Bogota` | Time zone of the business-hours window |
| `VIGILANCIA_HORA_INICIO`, `VIGILANCIA_HORA_FIN` | 8, 18 | Window `[start, end)` in local hours (a window that crosses midnight is supported; equal values never open) |
| `VIGILANCIA_DIAS` | `1,2,3,4,5` | ISO weekdays (Monday to Friday) |
| `VIGILANCIA_INTERVALO_MINUTOS` | 60 | Interval between passes |
| `VIGILANCIA_LOTE` | 10 | Candidates per pass |
| `VIGILANCIA_MAX_SCREENINGS_DIA` | 20 | Daily cap of AI calls (the main cost brake) |
| `VIGILANCIA_UMBRAL` | 70 | Minimum AI interest score to notify |
| `TELEGRAM_ENABLED`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | off, empty | Telegram channel |
| `TELEGRAM_MAX_INTENTOS` | 3 | Delivery attempts per alert |
| `APP_PUBLIC_URL` | — | Base URL for the button that opens the process in LicitData |

## Four cost gates

`VigilanciaService` applies four gates, in this order:

```mermaid
flowchart TD
    start([vigilance pass]) --> g1{inside business hours?}
    g1 -- no --> skip1[skip: nothing evaluated, nothing sent]
    g1 -- yes --> g2[Deterministic pre-filter in SQL:<br/>open, changed since last screening,<br/>keyword full-text match, minimum amount]
    g2 --> each{for each candidate}
    each --> fp{screening exists for this fingerprint?}
    fp -- yes --> each
    fp -- no --> g3[Rule score 0–100]
    g3 --> band{band}
    band -- descartada / baja --> d[store decision modelo='reglas', descartar]
    band -- alta --> n[store decision modelo='reglas', notificar -> outbox]
    band -- gris --> g4{AI available and daily cap not reached?}
    g4 -- no --> p[postpone: not stored, retried next pass]
    g4 -- yes --> ai[AI screening -> store, notify if decision=notificar and interes >= umbral]
    d --> each
    n --> each
    p --> each
    ai --> each
```

1. **Business hours** — outside the configured window the model is not called and no
   message is sent.
2. **Pre-filter** — the candidate query (`repository.candidatos`) selects open processes
   (same definition as the opportunity list) that have no screening created after their
   last `updated_at`, that match at least one criteria keyword through the Spanish
   full-text index (`search_vector @@ plainto_tsquery('spanish', ...)`) and that reach the
   minimum amount, newest first, limited to `VIGILANCIA_LOTE`.
3. **Rule score** — deterministic scoring decides the low and high bands.
4. **Daily cap** — AI screenings never exceed `VIGILANCIA_MAX_SCREENINGS_DIA` per local
   day; only calls to the model count, rule decisions do not.

## Deterministic score

`domain/scoring.py::puntuar` normalises the process name and description (lower case,
no accents, single spaces) and matches criteria phrases on word boundaries.

| Step | Effect |
|---|---|
| Exclusion phrase found | Band `descartada`, score 0 |
| Amount below `monto_minimo` or above `monto_maximo` | Band `descartada`, score 0 |
| Each keyword found | Adds its weight (1–100); keyword total capped at **60** |
| Process business area in the criteria areas | **+20** |
| Entity matches a priority-entity phrase | **+10** |
| Amount known and a minimum amount is configured | **+10** |
| Final score | Capped at 100 |
| Score ≥ `banda_alta` (default 80) | Band `alta` -> notify without AI |
| Score < `banda_baja` (default 30) | Band `baja` -> discard without AI |
| Otherwise | Band `gris` -> AI screening |

Every decision carries its reasons, each prefixed with `[Reglas]` (for example
`[Reglas] Keyword 'ciberseguridad' (+30)`), so the commercial team can see why a process
was or was not notified.

## Criteria

The criteria live in the single-row table `vigilancia_criterios` (JSONB) and are edited
by administrators in **Administration -> Vigilance criteria**
(`GET/PUT /api/v1/admin/vigilancia/criterios`) without a deployment. Validation
(`application/criterios.py::validar`) requires at least one keyword, weights between 1
and 100, non-negative amounts with minimum ≤ maximum, and `0 ≤ banda_baja < banda_alta ≤ 100`.
The table is seeded with an initial proposal derived from the company's service lines
(cloud, data centre, cybersecurity, managed services, IT service management). If the row
is empty, the service falls back to an AI-only mode in which every pre-filtered
candidate is screened by the model within the daily cap.

## AI screening

The grey band is evaluated with a lightweight prompt
(`modules/ia/application/prompts.py::prompt_screening`) that uses only process metadata:
it downloads no documents, performs no OCR and collects no bidders. The system prompt
declares the process content untrusted, forbids inventing facts and asks the model to be
conservative ("notify only with a concrete signal of fit"). The output schema is
`{interes: 0–100, decision: notificar|descartar, motivos[], senales[]}`, validated by
`validar_screening`. The same provider, model and credentials as the full analysis are
used (see [ADR-0009](../04-design-decisions/adr-0009-ai-providers-and-hybrid-keys.md)).

## Fingerprints

`Candidato.huella()` is a SHA-256 over the fields the screening uses (name,
description, entity, amount, currency, close date, areas, participation flag and
`updated_at`). `vigilancia_screenings` has a unique constraint on
`(licitacion_id, input_hash)`, so the same state of a process is never paid for twice;
when the process changes, it becomes a candidate again.

## Telegram outbox

```mermaid
sequenceDiagram
    participant V as VigilanciaService
    participant D as PostgreSQL
    participant T as Telegram Bot API

    V->>D: INSERT vigilancia_envios (pendiente) — unique (licitacion_id, canal, tipo)
    Note over V: dispatch step, same pass
    V->>D: up to 20 pending envios with latest screening
    loop each envio
        V->>V: format message (interest bar, entity, amount, close date, reasons)
        V->>T: sendMessage (HTML, inline buttons)
        alt delivered
            V->>D: estado enviado, enviado_en
        else failed
            V->>D: intentos + 1, ultimo_error; estado error after TELEGRAM_MAX_INTENTOS
        end
    end
```

- The unique key `(licitacion_id, canal, tipo)` prevents notifying the same process twice
  on the same channel.
- Delivery happens only inside business hours and only when Telegram is enabled and
  configured.
- Messages are designed for a phone: interest level and bar first, then title, entity,
  amount and close date, then up to three reasons; links are inline buttons.
- The bot token is part of the Bot API URL; the client never chains the transport
  exception, so the token cannot leak into logs or into `ultimo_error`.

## Metrics

`vigilancia_decisiones_total{origen="reglas"|"ia"}`, `vigilancia_pospuestas_total` and
`vigilancia_alertas_total{resultado="enviada"|"fallida"}`. The ratio between rule and AI
decisions is the main indicator for calibrating the criteria.

## Limitations

- Rule quality depends entirely on the criteria; calibration is a manual, iterative task
  based on reviewing decisions and the metrics above.
- Keyword matching is lexical. Synonyms not present in the criteria are only caught by
  the AI screening when the process falls into the grey band.
- Grey-band candidates without quota are postponed, not lost, but on a day with many new
  processes some may be screened only on the next business day.
