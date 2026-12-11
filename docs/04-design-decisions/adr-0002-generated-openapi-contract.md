# ADR-0002: The Generated OpenAPI Document Is the Only API Contract

- **Status:** Accepted
- **Scope:** Backend–frontend integration

## Context

The frontend and the backend are written in different languages (TypeScript and
Python). If request and response shapes are defined separately on each side, every
change must be synchronised by hand and drift is discovered only at runtime. The thesis
also needs an authoritative, always-current description of the HTTP interface.

## Decision

1. FastAPI is the single source of truth for the contract. Pydantic response and
   request models produce the OpenAPI document.
2. `make contract` writes `backend/openapi.json` from `licitdata.main:app` and runs
   `npm run gen:api`, which generates `frontend/src/shared/api/schema.d.ts` with
   `openapi-typescript`. Generated types are never edited by hand.
3. JSON uses **camelCase** at the HTTP boundary and **snake_case** in Python. The
   conversion happens only in Pydantic schemas (`alias_generator=to_camel`).
4. Successful responses return the resource directly, without an envelope.
5. Errors use one envelope: `{"error": {"code", "message", "details"}}`, declared as
   the `ErrorOut` model so that documented error responses describe the real body.
6. Endpoints that require more than a session publish their `403` response in the
   contract; the generated reference derives the access level from it.
7. A human-readable reference is generated from the same document by
   `scripts/generar_referencia_api.py` (`make api-reference`) and checked for drift
   by `make docs`.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| Hand-written TypeScript types | Drift between client and server; duplicated effort |
| Contract-first (hand-written OpenAPI, generated server stubs) | Adds a second artefact to maintain; FastAPI already derives an accurate schema from typed code |
| GraphQL | Not needed for a single first-party client; adds a query layer and tooling |

## Consequences

**Positive**

- Renaming or removing a field breaks the frontend type check in the same change.
- The API reference in this documentation cannot drift from the code.
- A new endpoint without a response model is visible in review.

**Negative**

- Contract regeneration is a manual step (`make contract`) that must accompany backend
  changes.
- In non-local environments the interactive documentation and `/openapi.json` are
  disabled, so consumers rely on the committed contract.

## Implementation references

- `Makefile` targets `contract`, `api-reference`, `docs`
- `backend/src/licitdata/shared/schemas.py` (`ErrorOut`)
- `backend/src/licitdata/shared/errors.py`
- `scripts/generar_referencia_api.py`
- [API section](../07-api/index.md)
