# ADR-0001: Modular Monolith Organised by Business Verticals

- **Status:** Accepted
- **Scope:** Backend structure

## Context

LicitData combines several business capabilities that evolve at different speeds:
opportunity search, SECOP ingestion, document handling, AI analysis, vigilance,
notifications, identity and auditing. The platform is built and operated by a small team
on a single host, without a hosted CI/CD platform or an orchestration cluster. Business
rules (how a SECOP row maps to an opportunity, when an opportunity is "open", how a
vigilance score is computed, who may manage whom) must be easy to read, test and
change, and the people reading the code for a thesis must be able to follow a rule from
the HTTP request to the database without jumping between languages.

## Decision

1. The backend is a **modular monolith**: a single Python package
   (`backend/src/licitdata`) deployed as one image.
2. Each business capability is a **vertical module** under
   `backend/src/licitdata/modules/<module>/` with four layers:
   - `domain`: entities, value objects, invariants and pure rules (no I/O);
   - `application`: use cases and ports expressed as `typing.Protocol`;
   - `infrastructure`: adapters (PostgreSQL repositories with explicit SQL, SODA,
     MinIO, AI provider, Telegram);
   - `api`: FastAPI routers and Pydantic schemas.
3. **Business logic lives in Python**, not in the database. PostgreSQL stores, indexes
   and enforces integrity (keys, checks, unique indexes); there are no stored procedures
   or business triggers. Complex queries are explicit SQL inside repositories.
4. **Schema changes are Alembic migrations** in a single linear history
   (`backend/migrations/versions`).
5. `backend/src/licitdata/shared` contains only cross-cutting infrastructure
   (configuration, connection pool, errors, logging, security primitives, storage,
   metrics, rate limiting).
6. The same image runs as separate processes for the API and the two workers (see
   [ADR-0007](adr-0007-database-backed-work-queues.md)).

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| Microservices per capability | Network boundaries, distributed transactions, service discovery and per-service deployment would dominate the effort of a small team on one host, without a scaling need that justifies them |
| Layered monolith (global `models/`, `services/`, `routes/` folders) | Spreads one capability across the whole tree; changes to a rule touch unrelated files |
| Logic in stored procedures | Rules become hard to test in isolation, to review and to trace from the API; mixing Python and PL/pgSQL doubles the languages a reader must master |
| ORM-centric active-record models | Hides the SQL that matters for performance and couples domain objects to persistence |

## Consequences

**Positive**

- A rule change usually touches one layer of one module and its tests.
- Ports allow unit tests to replace every adapter with fakes (`backend/tests/fakes`).
- One deployment unit simplifies operations, backups and local development.
- Explicit SQL can be measured with `pg_stat_statements` and tuned with targeted indexes.

**Negative**

- Module boundaries are enforced by convention and review, not by the runtime.
- All modules share one database; a careless cross-module query can couple modules.
- Writing SQL by hand is more verbose than using an ORM.

## Implementation references

- Module layout: `backend/src/licitdata/modules/`
- Application factory: `backend/src/licitdata/main.py`
- Example of a pure domain rule: `backend/src/licitdata/modules/vigilancia/domain/scoring.py`
- Example of a port: `backend/src/licitdata/modules/analisis/application/ports.py`
- Architecture description: [Backend architecture](../03-architecture/index.md)
