# Frontend Architecture

The frontend is a React 19 single-page application written in TypeScript, built with
Vite and served by Nginx from the `web` container. It uses Ant Design 6 for components,
TanStack Query for server state and React Router 7 for navigation. This page describes
its architecture; feature-level implementation details are in
[Implementation](../05-implementation/index.md) and the end-user view is in the
[User guide](../11-user-guide/index.md).

## Structure

```text
frontend/src/
  main.tsx            Bootstraps React, the query client, the theme and the router
  app/
    router.tsx        Route table with lazy-loaded pages and route guards
    AppLayout.tsx     Application shell (navigation, header, command palette)
    ThemedApp.tsx     Ant Design theme binding
  features/           One folder per business vertical
  shared/
    api/              HTTP client and generated OpenAPI types (schema.d.ts)
    auth/             ProtectedRoute and RoleRoute guards
    theme/            Light/dark theme provider persisted in localStorage
    ui/               Shared primitives (PageHeader, StatusPill, StatCard, EmptyState, CommandPalette, ...)
    hooks/            Small reusable hooks
    brand.ts          Product name and brand configuration
  styles.css          Global design tokens and layout
```

The frontend mirrors the vertical organisation of the backend: each folder under
`features/` owns its API calls (`api.ts`), its query hooks (`queries.ts`), its pages
and components, and its tests.

| Feature | Responsibility | Backend modules used |
|---|---|---|
| `auth` | Login (including the second factor), session bootstrap and refresh, password reset by administrator link | `identidad` |
| `inicio` | Landing dashboard | `licitaciones`, `analisis`, `ingesta` |
| `licitaciones` | Search, filters, KPI strip, detail drawer, documents and bidders, follow, CSV export | `licitaciones`, `documentos`, `ofertas` |
| `catalogos` | Master data views | `catalogos` |
| `analisis` | Analysis workspace: start or regenerate, collection evidence, result, review, questions, manual document upload | `analisis`, `documentos` |
| `notificaciones` | In-app notifications and read state | `notificaciones` |
| `perfil` | Profile, avatar, password, sessions, second factor, alert preferences | `identidad`, `notificaciones` |
| `admin` | Users, access logs, activity log, synchronizations, AI configuration, vigilance criteria | `identidad`, `auditoria`, `ingesta`, `configuracion_ia`, `vigilancia` |
| `usuarios` | Avatar hooks shared by the shell | `identidad` |

## Routing and guards

`frontend/src/app/router.tsx` declares three route groups. Every page is loaded with
`React.lazy`, so each route is a separate chunk.

| Group | Routes | Guard |
|---|---|---|
| Public | `/login`, `/reset-password` | none |
| Authenticated | `/`, `/licitaciones`, `/catalogos`, `/notificaciones`, `/analisis`, `/perfil` | `ProtectedRoute` (valid session) |
| Administration | `/admin/usuarios`, `/admin/logs`, `/admin/actividad`, `/admin/sincronizacion`, `/admin/config-ia`, `/admin/vigilancia` | `RoleRoute roles={['admin', 'superadmin']}` |

Route guards improve the user experience; they are not a security control. The API
enforces every permission on the server (see
[ADR-0012](../04-design-decisions/adr-0012-role-model-and-ai-cost-guard.md)).

## Session handling in the browser

```mermaid
sequenceDiagram
    participant UI as React app
    participant C as shared/api/client.ts
    participant API as API

    UI->>C: request(path)
    C->>API: fetch with Authorization: Bearer <access token in memory>
    API-->>C: 401
    C->>API: POST /api/v1/auth/refresh (HttpOnly cookie)
    API-->>C: new access token (cookie rotated)
    C->>API: retry original request once
    API-->>C: 200
    C-->>UI: data
```

- The access token is kept only in a module variable of `shared/api/client.ts`; it is
  never written to `localStorage` or `sessionStorage`.
- On page load the app calls `POST /api/v1/auth/refresh`; the refresh token travels in
  the `HttpOnly` cookie `licitdata_refresh`, which JavaScript cannot read.
- On a `401` the client refreshes once and retries the request once; if the refresh
  fails, the session-expired handler sends the user to the login page.
- Every error is normalised into an `ApiError` (status, code, message, details) from the
  backend envelope; network failures and the 15-second timeout become `network_error`
  and `timeout`.

## Server state

TanStack Query owns all server state: caching, background refetching, polling and
invalidation after mutations. Query keys are scoped by feature. The analysis workspace
polls adaptively (`features/analisis/sondeo.ts`): every 2.5 s while the analysis is
`pendiente` or `recopilando`, every 5 s while it is `analizando` (the body is larger
because it already contains the collected context), and not at all in the final states
`listo`, `error` and `sin_ia`.

## Contract-driven types

The type definitions in `frontend/src/shared/api/schema.d.ts` are generated from the
backend OpenAPI document with `openapi-typescript` (`npm run gen:api`, invoked by
`make contract`). Renaming a backend field therefore breaks the TypeScript build in the
same change. See
[ADR-0002](../04-design-decisions/adr-0002-generated-openapi-contract.md).

## Presentation layer

- Ant Design components themed through `shared/theme/antdTheme.ts`, with light and dark
  modes; the user's choice is persisted in `localStorage`.
- Shared primitives in `shared/ui/` keep pages consistent.
- A command palette provides keyboard navigation across pages.

## Build and delivery

`frontend/Dockerfile` has two stages: a Node 22 stage that runs the Vite build and an
Nginx 1.27 stage that serves the static files and proxies `/api` and `/health` to
`api:8000`. The initial bundle and lazy route chunks are checked against size budgets by
`scripts/check_bundle_budget.py` and `scripts/check_lazy_route_budget.py`
(`make budget`).
