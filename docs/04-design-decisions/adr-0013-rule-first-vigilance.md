# ADR-0013: Rule-First Opportunity Vigilance

- **Status:** Accepted
- **Scope:** Automatic screening of new processes and alerting

## Context

The commercial team wants to learn quickly about new processes that fit the company.
Sending every candidate to an AI model would spend the provider quota on cases a simple
rule resolves (an obvious exclusion, an amount out of range, a strong keyword match) and
would make each decision harder to explain.

## Decision

1. **Business-hours window**: vigilance evaluates and sends only inside a configurable
   local window (default Monday–Friday, 08:00–18:00, `America/Bogota`).
2. **Deterministic pre-filter in SQL**: open processes, changed since their last
   screening, matching at least one criteria keyword through the Spanish full-text
   index, and above the minimum amount.
3. **Deterministic score 0–100** (`vigilancia/domain/scoring.py`): exclusions and
   amounts out of range discard outright; weighted keywords add up to at most 60;
   business area +20; priority entity +10; amount in range +10.
4. **Two bands route the result**: below `banda_baja` (30) the process is discarded,
   from `banda_alta` (80) it is notified, and **only the grey band in between reaches
   the AI**, within a daily cap (`VIGILANCIA_MAX_SCREENINGS_DIA`, 20).
5. Rule decisions are stored with `modelo = 'reglas'` and their reasons; they do not
   consume AI quota. Grey-band candidates without quota are postponed, not stored, and
   retried in a later pass.
6. **Fingerprints** of the screened fields with a unique constraint guarantee the same
   state of a process is never paid for twice.
7. **Editable criteria** (keywords and weights, exclusions, areas, priority entities,
   amount range, bands) live in `vigilancia_criterios` and are edited by administrators
   without a deployment.
8. **Telegram outbox** with a unique key per process, channel and type, bounded
   retries (`TELEGRAM_MAX_INTENTOS`) and messages that state the interest level and the
   reasons.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| AI for every candidate | Cost grows with the volume of new processes; decisions are harder to explain |
| Rules only | Misses relevant processes described with vocabulary outside the criteria |
| Email alerts | No email provider; Telegram reaches the team on their phones |

## Consequences

**Positive**

- AI cost scales with the grey band, not with the number of new processes.
- Every alert carries human-readable reasons.
- Criteria can be calibrated by administrators.

**Negative**

- Quality depends on the criteria; calibration is iterative and manual, guided by the
  metric `vigilancia_decisiones_total{origen}` and by reviewing decisions.
- Lexical matching misses synonyms unless the process falls into the grey band.

## Implementation references

- `backend/src/licitdata/modules/vigilancia/`
- `backend/src/licitdata/workers/sync_diario.py`
- Flow description: [Architecture](../03-architecture/index.md)
