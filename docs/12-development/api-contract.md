# API contract

The backend and the frontend are developed together but compiled by different toolchains.
The API contract is the bridge between them. LicitData makes the backend the single source
of truth for that contract and generates everything else from it.

## Source of truth

FastAPI derives an OpenAPI document from the routers and the Pydantic schemas. In local
environments it is served at `/openapi.json`, with Swagger UI at `/docs` and ReDoc at
`/redoc`. Outside local environments the three routes are disabled
(`backend/src/licitdata/main.py`), so the production surface does not advertise its
endpoints; `backend/tests/test_endurecimiento_http.py` pins that behaviour.

The committed file `backend/openapi.json` is a snapshot of that document, and the
committed file `frontend/src/shared/api/schema.d.ts` contains the TypeScript types
generated from it. No API type is written by hand in the frontend.

```mermaid
flowchart LR
    routers["FastAPI routers<br/>+ Pydantic schemas"] -->|app.openapi()| json["backend/openapi.json"]
    json -->|openapi-typescript| types["frontend/src/shared/api/schema.d.ts"]
    types --> client["frontend/src/shared/api/client.ts<br/>and feature api.ts files"]
    json -->|scripts/generar_referencia_api.py| ref["API reference page"]
```

## Regeneration

```bash
make contract
```

The target performs two steps:

1. Imports `licitdata.main:app` in the backend environment and writes `app.openapi()` to
   `backend/openapi.json`. A throwaway `JWT_SECRET` is supplied if none is set, because the
   application validates its configuration when it is built.
2. Runs `npm run gen:api` in `frontend/`, which calls `openapi-typescript` to rewrite
   `src/shared/api/schema.d.ts`.

`make api-reference` regenerates the Markdown API reference from the same document with
`scripts/generar_referencia_api.py`, and `make docs` runs that script with `--check`, so a
stale reference fails the documentation build.

## Drift detection

The generated files are committed so that a reviewer sees the contract change in the
diff, and so that the frontend builds without running the backend. Drift is detected
by regenerating and comparing:

```bash
make contract
git diff --exit-code -- backend/openapi.json frontend/src/shared/api/schema.d.ts
```

A non-empty diff means that a backend change was committed without regenerating the
derived artefacts. The fix is to commit the regenerated files together with the backend
change. Because the frontend compiles against the generated types, `npm run typecheck`
then reveals every frontend call site that the change breaks.

## Rules

| Rule | Reason |
| --- | --- |
| Every endpoint declares a response model | The OpenAPI document, and therefore the frontend types, describe the real payload |
| Success returns the resource directly; errors use the uniform envelope `{"error": {"code", "message", "details"}}` | One error-handling path in the client (`frontend/src/shared/api/client.ts`) |
| JSON uses camelCase; Python uses snake_case | Base schemas in `backend/src/licitdata/shared/schemas.py` use Pydantic's `to_camel` alias generator with `populate_by_name=True`, so each language keeps its idiom |
| Business endpoints live under `/api/v1`; only the health probes `/health` and `/health/ready` are outside it | A version prefix leaves room for a future incompatible revision without breaking deployed clients |
| `schema.d.ts` is never edited by hand | It is overwritten on every regeneration |
| Request and response schemas are not duplicated in Markdown | The OpenAPI document and the generated reference are authoritative |

## Authorisation as part of the contract

Each endpoint has a minimum role: public, any session, `analista`, `admin` or
`superadmin`. The classification is not only a convention: the integration test
`backend/tests/test_matriz_autorizacion.py` walks every path in `create_app().openapi()`
and calls it with each role, asserting `401` without a session and `403` for roles below
the minimum. A new endpoint that is not classified in that file fails the suite, so adding
an endpoint forces a decision about who may call it.

Tests that enumerate routes must read `create_app().openapi()["paths"]`: the module routers
are mounted lazily and do not appear as `APIRoute` objects in `app.routes`.

The endpoint catalogue is documented in [API](../07-api/index.md).
