# Frontend application

The user interface is a single-page application in `frontend/` (package
`licitdata-web`). It is written in strict TypeScript with React 19, uses Ant
Design 6 as component library, TanStack Query 5 for server state and React
Router 7 for navigation, and is built with Vite. The interface language is
Spanish, matching its users; Ant Design is configured with the `es_ES` locale.

## Source layout

```text
frontend/src/
├── main.tsx              # Entry point: theme provider, fonts, global CSS
├── app/
│   ├── ThemedApp.tsx     # Ant Design config, QueryClient, router, auth provider
│   ├── router.tsx        # Route table with lazy-loaded pages and guards
│   └── AppLayout.tsx     # Authenticated shell: menu, header, palette, footer
├── features/             # One directory per functional area
│   ├── admin/            # Users, audit, activity, synchronization, AI config, vigilance criteria
│   ├── analisis/         # Analysis workspace and panels
│   ├── auth/             # Login, MFA, password reset, session provider
│   ├── catalogos/        # Reference catalogs page
│   ├── inicio/           # Home page
│   ├── licitaciones/     # Tender list, detail drawer, documents and bidders
│   ├── notificaciones/   # Bell and notifications page
│   ├── perfil/           # Profile and active sessions
│   └── usuarios/         # Avatar helpers
└── shared/
    ├── api/              # HTTP client and generated OpenAPI types (schema.d.ts)
    ├── auth/             # ProtectedRoute and RoleRoute guards
    ├── hooks/            # useAhora, useSpotlight
    ├── theme/            # Light/dark theme provider and Ant Design tokens
    ├── ui/               # Reusable presentational components
    └── brand.ts          # Product name, subtitle, colours, fonts
```

Code is organised **by feature**, not by technical type. Each feature directory
typically contains an `api.ts` (typed calls to the backend), a `queries.ts`
(TanStack Query hooks), page and panel components, and small pure helper modules
(for example `analisis/sondeo.ts`, `analisis/inicio.ts`, `licitaciones/formato.ts`)
with unit tests next to them.

## Bootstrapping

`main.tsx` renders `ThemeProvider` around `ThemedApp` in React `StrictMode` and
loads the Geist and Geist Mono variable fonts. `ThemedApp` composes the
application providers from the outside in:

```mermaid
flowchart TB
    TP[ThemeProvider<br/>light/dark mode] --> CP[Ant Design ConfigProvider<br/>es_ES locale + theme tokens]
    CP --> AA[Ant Design App<br/>message and modal context]
    AA --> QC[QueryClientProvider<br/>retry 1, no refetch on focus]
    QC --> BR[BrowserRouter]
    BR --> AP[AuthProvider<br/>session state]
    AP --> RT[AppRoutes]
```

The Ant Design theme is rebuilt only when the mode changes (`useMemo` over
`buildTheme(mode)`), because rebuilding it on every render would re-inject the
design tokens into the whole tree.

## Routing and guards (`app/router.tsx`)

| Path | Page | Guard |
| --- | --- | --- |
| `/login` | Login (eager) | public |
| `/reset-password` | Password reset | public |
| `/` | Home | authenticated |
| `/licitaciones` | Tender list | authenticated |
| `/analisis` | Analysis workspace | authenticated |
| `/catalogos` | Catalogs | authenticated |
| `/notificaciones` | Notifications | authenticated |
| `/perfil` | Profile | authenticated |
| `/admin/usuarios`, `/admin/logs`, `/admin/actividad`, `/admin/sincronizacion`, `/admin/config-ia`, `/admin/vigilancia` | Administration | `admin` or `superadmin` |

Every page except login is loaded with `React.lazy`, and so is the authenticated
shell (`AppLayout`), so the login screen does not download the menu, header or
command palette. `ProtectedRoute` shows a spinner while the session is being
restored and redirects to `/login` (remembering the original path) when there is
no user. `RoleRoute` redirects to `/licitaciones` when the user's role is not in
the allowed list. Unknown paths redirect to `/`.

Client-side guards only improve the experience; authorisation is always enforced
by the API (see [Security and governance](../09-security-and-governance/index.md)).
The helper `esAnalista()` in `features/admin/roles.ts` mirrors the backend rule
so that the interface does not offer actions the server would reject.

## Session handling

The session uses two tokens with different storage, which balances security and
usability:

| Token | Storage | Lifetime (backend defaults) |
| --- | --- | --- |
| Access token (JWT) | JavaScript memory only (`shared/api/client.ts`) | 15 minutes |
| Refresh token | `HttpOnly` cookie set by the API (`licitdata_refresh`) | 30 days, rotated on use |

Keeping the access token out of `localStorage` means a cross-site scripting bug
cannot read a long-lived credential; the refresh cookie is not readable by
JavaScript at all.

`AuthProvider` (`features/auth/AuthProvider.tsx`):

- restores the session at start-up by calling `POST /api/v1/auth/refresh`;
- registers a *refresh handler* and a *session-expired handler* in the HTTP
  client;
- exposes `iniciarSesion`, `iniciarMfa`, `cerrarSesion` and `actualizarUsuario`
  through a memoised context value, so consumers re-render only when the session
  changes;
- clears the token, the user and the whole query cache when the session ends.

Login may return `{ mfaRequired: true, challenge }`, in which case the login page
asks for the TOTP code and completes the session with `/api/v1/auth/mfa/login`.

`refreshSession()` in `features/auth/api.ts` is **single-flight**: concurrent
callers share one in-flight promise. Without this, two simultaneous refreshes
(for example the double mount of `StrictMode`) would present the same refresh
token twice, and the backend's token-reuse detection would treat it as theft and
revoke the session.

## HTTP client (`shared/api/client.ts`)

All requests go through one small client built on `fetch`:

- it adds `Authorization: Bearer <token>` when a token is in memory and sends
  cookies (`credentials: 'include'`);
- it aborts requests after 15 seconds and maps aborts and network failures to
  `ApiError` with codes `timeout` and `network_error`;
- on `401` for a non-auth route it calls the refresh handler once and retries the
  original request; if refreshing fails it calls the session-expired handler;
- it parses the backend error envelope into
  `ApiError(status, code, message, details)`;
- it offers `apiGet`, `apiPost`, `apiPut`, `apiPatch`, `apiDelete`, `apiBlob`
  (downloads such as CSV exports and documents) and `apiUpload` (multipart).

### Generated contract types

`shared/api/schema.d.ts` is generated from the backend OpenAPI document with
`openapi-typescript` (`npm run gen:api`, or `make contract` from the repository
root). Feature modules derive their types from it, for example
`type LicitacionResumen = components['schemas']['LicitacionResumenOut']`. API
response types are not written by hand, so a backend change that breaks the
contract becomes a TypeScript compile error. JSON fields are camelCase on the
wire because the backend schemas use a camelCase alias generator.

## Server state (TanStack Query)

Server data lives in the TanStack Query cache, never duplicated in component
state. The default client retries a failed query once and does not refetch on
window focus.

Conventions visible in the `queries.ts` files:

- **Query keys describe the request.** The tender list key is
  `['licitaciones', construirParams(filtros)]`, the serialised query string,
  rather than the filters object whose identity changes on every render.
- **Previous data as placeholder.** The tender list keeps showing the previous
  page while the next one loads (`placeholderData: (anterior) => anterior`).
- **Cheap counters.** `useConteo()` requests `pageSize: 1` and selects only
  `totalRecords` to feed summary cards.
- **Targeted invalidation.** Following a tender invalidates the list and that
  tender's detail; uploading a document invalidates its document list and every
  analysis query.
- **Stale times** of 30 to 60 seconds for lists, statistics and catalog data.

### Polling strategies

Several screens reflect background work. Polling is adaptive, so it stops as
soon as there is nothing to wait for:

| Data | Interval | Condition |
| --- | --- | --- |
| Analysis body | 2.5 s | while `pendiente` or `recopilando` (body still small) |
| Analysis body | 5 s | while `analizando` (body already carries the full context) |
| Analysis body | none | final states (`listo`, `error`, `sin_ia`) |
| Extraction progress | 3 s | only while `recopilando` |
| Tender documents | 3 s | while any document is `pendiente` or `descargando` |
| Unread notifications | 60 s | always |

The analysis rules are pure functions in `features/analisis/sondeo.ts`
(`intervaloCuerpo`, `debeSondearProgreso`) with unit tests, which keeps the
cadence logic testable apart from React.

## Feature highlights

### Tender list (`features/licitaciones/LicitacionesPage.tsx`)

- **URL as the source of truth for filters.** Filters are serialised to the query
  string with `construirParams()` and parsed back with `filtrosDesdeParams()`.
  Views are therefore shareable and bookmarkable, and the browser back button
  restores the previous search.
- **Saved views** are stored in `localStorage` under `licitdata-vistas`
  (name plus query string), and the table density under `licitdata-densidad`.
- **KPI strip** (`KpiStrip.tsx`) switches between the open, in-progress,
  followed and participated views.
- **Freshness indicator.** The subtitle shows the end of the last successful
  synchronization and turns into a warning when it is older than 36 hours.
- **Detail drawer** (`LicitacionDetalleDrawer.tsx`) with documents and bidders
  (`DocumentosOferentes.tsx`); search terms are highlighted (`Resaltado.tsx`).
- **CSV export** downloads the current filtered view through `apiBlob`.

### Analysis workspace (`features/analisis/`)

`PresenteWorkspace.tsx` orchestrates the analysis of one tender:

- On opening, it **reads first** and requests a new analysis only when the
  decision function `debeIniciar()` (`inicio.ts`) says so: no analysis exists
  (the read returned `404`), the existing one is in `error`, or it is
  `desactualizado`. A transient failure (network or `5xx`) never triggers a
  request, because the analysis may well exist and a blind request would consume
  a quota unit. A ref keyed by tender code prevents duplicate requests across
  re-renders.
- A step indicator shows queued, collecting, analysing and ready
  (`resumen.ts`).
- A job without heartbeat for more than three minutes is flagged as stuck
  (`useAhora` refreshes the current time every 30 seconds), and the regenerate
  action is unlocked.
- Panels present the evidence context and source-query trace
  (`ContextoPanel.tsx`, `RecopilacionPanel.tsx`), the structured AI result and
  recommendation with confidence (`ResultadoPanel.tsx`), human review with
  agreement level (`RevisionPanel.tsx`), questions to the entity with answers and
  history (`PreguntasPanel.tsx`), and manual document upload
  (`CargaDocumentos.tsx`).

### Administration (`features/admin/`)

Pages for user management, the authentication audit log, the activity log,
synchronization history and requests, AI provider configuration (provider and
model choice, key validation and masking, origin of each key) and vigilance
criteria (keywords with weights, exclusions, areas, entities, amount range and
bands). Help modals explain how the activity log and synchronization work.

### Shell (`app/AppLayout.tsx`)

A collapsible side menu groups work pages and, for administrators, administration
pages. The header holds the page title, a command palette trigger, the theme
toggle, the notification bell and the user menu. The **command palette**
(`shared/ui/CommandPalette.tsx`) opens with Ctrl/Cmd+K, offers navigation
commands and searches tenders remotely (five results). It is fetched right after
the shell loads but outside the initial bundle, and is mounted closed so that the
first keystrokes are not lost.

## Theming and branding

`shared/brand.ts` centralises the product name, subtitle, primary colour, light
and dark palettes and font stacks; the same values are exposed as CSS variables
in `styles.css`. `ThemeProvider` resolves the initial mode from `localStorage`
(`licitdata-theme`) or from the operating system preference
(`prefers-color-scheme`), writes it to `document.documentElement.dataset.theme`,
updates the `theme-color` meta tag and animates the switch.
`useSpotlight()` adds a cursor-following highlight on cards using one delegated
listener batched with `requestAnimationFrame`, and does nothing on devices
without a fine pointer.

## Build and delivery

- `npm run build` runs the TypeScript check and then `vite build` targeting
  `es2022`.
- `vite.config.ts` splits third-party code into explicit chunks:
  `vendor-react` (React and the router), `vendor-query` (TanStack) and
  `vendor-antd` (Ant Design, restricted to modules used by the initial screen).
  Lazy routes keep their own chunks. A chunk-size warning is raised above 450 kB.
- In development, Vite serves on port 5173 and proxies `/api` and `/health` to
  the backend (`VITE_API_PROXY_TARGET`, default `http://localhost:5099`).
- In containers, nginx (`frontend/nginx.conf`) serves the static build and
  proxies `/api/` and `/health` to the API service. It sets security headers
  (a restrictive Content-Security-Policy, `X-Frame-Options: DENY`,
  `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`),
  hides the nginx version, overwrites `X-Forwarded-For` with the real client
  address so clients cannot spoof the IP used for rate limiting and auditing,
  streams uploads without buffering and allows request bodies up to 50 MB to
  match the document limit. TLS termination is added by the production overlay
  described in [Operations](../10-operations/index.md).

## Quality tooling

- `npm run typecheck` (strict `tsc --noEmit`) and `npm run lint` (ESLint flat
  configuration with React Hooks rules).
- `npm test` runs Vitest unit and component tests (`src/**/*.test.ts(x)`);
  `npm run test:cov` enforces non-regression coverage thresholds.
- Playwright end-to-end tests live in `frontend/e2e/` and include accessibility
  checks with axe.

Testing strategy and results are covered in [Quality](../08-quality/index.md).

## Limitations

- The interface is Spanish only.
- Saved views and display preferences are stored per browser, not per account.
- Background progress is observed by polling rather than server push.
