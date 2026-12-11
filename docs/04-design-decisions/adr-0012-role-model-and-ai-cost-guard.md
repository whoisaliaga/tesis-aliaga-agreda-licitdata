# ADR-0012: Single Base Role and Cost Guard for AI-Consuming Actions

- **Status:** Accepted
- **Scope:** Authorization of actions that spend money or write shared records

## Context

Some actions are reads (viewing processes, analyses, documents), while others spend AI
provider tokens (requesting or regenerating an analysis), write shared records that
others rely on (the human review, answers to the entity's questions) or hit official
sources on demand (document and bidder synchronization). The company decided that every
account is an analyst: there is no read-only account. Cost must still be bounded, and a
future change of the role model must not require touching every endpoint.

## Decision

1. **Every account has at least the base role `analista`**; the role set is
   `superadmin`, `admin`, `analista` (database check constraint).
2. **Actions that cost or write go through one rule**: `Rol.puede_analizar`, enforced
   by `exigir_analisis` in the routers. Today it returns true for every role, which
   keeps a single place to tighten the rule if a lower role is introduced.
3. Those endpoints **publish their `403` response** in the OpenAPI contract, and the
   authorization test suite walks the whole route catalogue, classifying every route as
   public, session, analysis or administration; an unclassified route fails the suite.
4. **Cost is bounded by quotas, not by role**:
   - 20 analysis requests per user per hour, sliding window, refunded when no new work
     is created (`shared/ratelimit.py::analisis_cuota`);
   - fail-closed `503` when the shared quota cannot be enforced because Redis is down;
   - one shared analysis per process;
   - daily AI cap and rule-first decisions for vigilance
     ([ADR-0013](adr-0013-rule-first-vigilance.md)).
5. **Administration endpoints** require a privileged role; AI key management requires
   `superadmin`.
6. The frontend mirrors the rules to avoid offering actions the API would reject; the API
   remains the authority.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| A read-only role that cannot analyse | Rejected by the company: every user must be able to analyse |
| Role checks scattered per endpoint | Hard to audit and to change consistently |
| No quota | One user or a script could exhaust the provider budget |

## Consequences

**Positive**

- One rule and one test suite define who may spend AI tokens.
- AI spending per user is bounded and visible (`analisis_cuota_rechazos_total`,
  `analisis_cuota_degradada_total`).

**Negative**

- Because every role can analyse, cost control depends on the quota and the provider's
  budget, not on separation of duties.
- A Redis outage blocks new analyses in production (by design).

## Implementation references

- `backend/src/licitdata/modules/identidad/domain/models.py` (`Rol`)
- `backend/src/licitdata/modules/identidad/domain/errors.py` (`exigir_analisis`)
- `backend/src/licitdata/modules/analisis/api/router.py`
- `backend/tests/test_matriz_autorizacion.py`, `backend/tests/test_autorizacion_matriz.py`
