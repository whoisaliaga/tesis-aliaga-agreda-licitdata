# Functional requirements

Each requirement states a behavior of the implemented system and points to the
module that implements it. Paths are relative to `backend/src/licitdata/` for the
backend and to `frontend/src/` for the frontend unless written in full.

## Identity and access (AUTH)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-AUTH-01 | The system authenticates users with e-mail and password and returns a short-lived access token plus a rotating refresh token in an HTTP-only cookie (`licitdata_refresh`) | `modules/identidad/api/router_auth.py` (`POST /api/v1/auth/login`, `/refresh`, `/logout`) |
| FR-AUTH-02 | Invalid credentials produce a generic error that does not reveal whether the account exists | `modules/identidad/application/service.py` |
| FR-AUTH-03 | Repeated failed logins are rate limited per account (5 in 5 minutes) and per IP address (20 in 5 minutes) | `shared/ratelimit.py` (`login_limiter`, `login_ip_limiter`) |
| FR-AUTH-04 | The session survives page reloads: the frontend restores it through the refresh cookie | `features/auth/AuthProvider.tsx`, `POST /api/v1/auth/refresh` |
| FR-AUTH-05 | An account can enable a TOTP second factor; when enabled, login returns a challenge and the user must submit a 6-digit code | `shared/totp.py`, `/api/v1/auth/mfa/configurar`, `/mfa/confirmar`, `/mfa/login`, `/mfa/deshabilitar`; CLI `mfa-habilitar`, `mfa-confirmar`, `mfa-deshabilitar`; `features/auth/LoginPage.tsx` |
| FR-AUTH-06 | Passwords follow a configurable policy (minimum length 12 by default, never below 8; optional mixed character classes) exposed to the frontend for client-side validation | `shared/config.py` (`PASSWORD_MIN_LENGTH`, `PASSWORD_REQUIERE_MIXTA`), `GET /api/v1/auth/politica-password`, `features/auth/usePoliticaPassword.ts` |
| FR-AUTH-07 | A user changes their own password by providing the current one; after the change the session is closed | `POST /api/v1/usuarios/me/password`, `features/perfil/PerfilPage.tsx` |
| FR-AUTH-08 | Password recovery is managed by an administrator: either a temporary password or a one-use recovery link that expires after 30 minutes (`RESET_TOKEN_MINUTES`) | `POST /api/v1/admin/usuarios/{id}/password`, `/reset-link`; `POST /api/v1/auth/reset-password`; `features/auth/ResetPasswordPage.tsx` |
| FR-AUTH-09 | Resetting a password through a recovery link closes all active sessions of the user | `features/auth/ResetPasswordPage.tsx` (success message), identity service |
| FR-AUTH-10 | A user lists their active sessions (device, IP, start, last activity, duration, expiry) and closes one session or all the others | `GET /api/v1/auth/sesiones`, `DELETE /sesiones/{id}`, `POST /sesiones/revocar-otras`; `features/perfil/SesionesPerfil.tsx` |

## Administration (ADM)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-ADM-01 | Administrators list and search users by e-mail or name, with role, state, last login and last activity | `GET /api/v1/admin/usuarios`, `features/admin/UsuariosPage.tsx` |
| FR-ADM-02 | Administrators create users with e-mail, name, temporary password and role, restricted to the roles they may manage | `POST /api/v1/admin/usuarios`, `Rol.puede_gestionar` |
| FR-ADM-03 | Administrators activate or deactivate accounts and change roles within the role hierarchy, enforced on the server | `PATCH /api/v1/admin/usuarios/{id}/estado`, `/rol` |
| FR-ADM-04 | The first super administrator is created from the command line | `cli.py crear-admin` |
| FR-ADM-05 | Administrators trigger a synchronization for the default window or an explicit date range, and follow the history of runs | `POST /api/v1/admin/sincronizacion`, `GET /api/v1/admin/sincronizacion`; `features/admin/SincronizacionPage.tsx` |
| FR-ADM-06 | Every administration page offers an in-app explanation of how it works | `features/admin/ComoFunciona*Modal.tsx`, `SeguridadClavesModal.tsx`, explanatory blocks in `CriteriosVigilanciaPage.tsx` |

## Catalogs (CAT)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-CAT-01 | The system exposes read-only master catalogs: process states, procurement modalities, currencies, business areas and departments (DANE code) | `modules/catalogos/`, `GET /api/v1/catalogos` and per-catalog routes |
| FR-CAT-02 | Catalogs require an authenticated session and are cached (`CATALOGOS_TTL_S`, 600 s by default, in Redis when available) | `modules/catalogos/api/router.py`, `shared/cache.py` |
| FR-CAT-03 | Catalog content is versioned in database migrations | `backend/migrations/versions/` |

## Opportunities (OPP)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-OPP-01 | Users search processes by free text over name, description, entity, code, reference and entity NIT; the search combines Spanish full-text search (`websearch_to_tsquery`, supporting quoted phrases and exclusions), accent-insensitive matching and trigram similarity for typing errors | `modules/licitaciones/infrastructure/repository.py`, migration `0019_busqueda_inteligente.py` |
| FR-OPP-02 | Users filter by state (multiple), modality, department, city, business area, publication date range, budget range, number of responses, "with closing date", followed and participated | `GET /api/v1/licitaciones`, `features/licitaciones/api.ts` (`FiltrosLicitaciones`) |
| FR-OPP-03 | Results are paginated and sortable by publication date, closing date, name, budget and code; filters are reflected in the URL so a view can be shared or bookmarked | `features/licitaciones/api.ts` (`construirParams`, `filtrosDesdeParams`) |
| FR-OPP-04 | The system offers four quick views with counters: open (closing date today or later, not cancelled), in progress (activity in the last 30 days), followed, and with the company's own offer | `features/licitaciones/KpiStrip.tsx`, `GET /api/v1/licitaciones` with `solo*` flags |
| FR-OPP-05 | Users follow and unfollow a process idempotently; followed processes drive close-date alerts and are excluded from retention | `PUT/DELETE /api/v1/licitaciones/{codigo}/seguimiento` |
| FR-OPP-06 | The system marks the processes where the company has submitted an offer, using the bidder dataset and the company NITs (`EMPRESA_NITS`) | `modules/ingesta/` (participation marking), CLI `marcar-participacion` |
| FR-OPP-07 | Users open a process detail with entity, NIT, budget, department, city, dates, responses, unique suppliers, lots, duration, award information when available, a timeline of elapsed time, and a link to the process on SECOP | `GET /api/v1/licitaciones/{codigo}`, `features/licitaciones/LicitacionDetalleDrawer.tsx` |
| FR-OPP-08 | Users export the current filtered list as CSV; cells that could be interpreted as spreadsheet formulas are neutralized | `GET /api/v1/licitaciones/exportar`, `shared/csv_seguro.py` |
| FR-OPP-09 | Dates are shown in the `America/Bogota` time zone and closing badges indicate days left | `features/licitaciones/formato.ts` |
| FR-OPP-10 | Users save named views of the current filters in the browser and reapply or delete them; table density is a user preference | `features/licitaciones/LicitacionesPage.tsx` (`licitdata-vistas`, `licitdata-densidad` in local storage) |
| FR-OPP-11 | The list shows when the last synchronization finished and warns when it is older than 36 hours | `GET /api/v1/sincronizacion/ultima`, `LicitacionesPage.tsx` |

## Ingestion (ING)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-ING-01 | A worker synchronizes SECOP II processes from dataset `p6dx-8zbt` every `SYNC_INTERVAL_HOURS` (24) over the last `SYNC_DIAS_ATRAS` (2) days; it can be disabled with `SYNC_ENABLED=false` | `workers/sync_diario.py`, `modules/ingesta/` |
| FR-ING-02 | A synchronization inserts new processes and updates existing ones without duplicating them, and records rows read, inserted, updated and errors | `modules/ingesta/infrastructure/repository.py` |
| FR-ING-03 | Synchronizations queued from the administration UI are executed by the worker | `POST /api/v1/admin/sincronizacion` (202 Accepted), `workers/sync_diario.py` |
| FR-ING-04 | After a synchronization the worker refreshes bidders of relevant processes, generates the close-date alerts of the day and indexes documents of open processes | `workers/sync_diario.py`, `ComoFuncionaSincronizacionModal.tsx` |
| FR-ING-05 | Operators backfill past date ranges idempotently from the command line | `cli.py backfill`, `sincronizar` |
| FR-ING-06 | Retention removes closed processes older than `RETENCION_MESES` (24) that are neither followed nor marked as participated (soft delete by default, hard delete optional) | `modules/ingesta/infrastructure/repository.py` (`retener_cerradas`), `cli.py retener` |

## Documents (DOC)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-DOC-01 | Users fetch the document index of a process from the official archive datasets; the index is chosen by publication year | `modules/documentos/infrastructure/archivos.py`, `POST /api/v1/licitaciones/{codigo}/documentos/sincronizar` |
| FR-DOC-02 | Indexed documents are downloaded in the background to object storage, only over HTTPS and only from allowed hosts, with a limit on redirects | `modules/documentos/application/service.py`, `DESCARGA_HOSTS_PERMITIDOS` |
| FR-DOC-03 | Users upload documents manually (PDF, DOC/DOCX, XLS/XLSX, ZIP) up to `DOCUMENTO_MAX_MB` (50 MB by default); uploaded documents are marked with origin `manual` | `POST /api/v1/licitaciones/{codigo}/documentos`, `features/licitaciones/DocumentosOferentes.tsx`, `features/analisis/CargaDocumentos.tsx` |
| FR-DOC-04 | The system extracts text from PDF (native text, or OCR when a page has less than 50 characters), DOCX, XLSX and ZIP | `modules/analisis/application/extractor.py` |
| FR-DOC-05 | OCR runs with Tesseract (`spa+eng`) at 150 DPI, on at most 60 pages per document, with a timeout per page | `extractor.py` (`_MAX_PAGINAS_OCR`, `_DPI_OCR`, `_TIMEOUT_OCR_PAGINA`) |
| FR-DOC-06 | ZIP archives are processed with guards: at most 1,000 entries, 64 MB per entry, 192 MB uncompressed in total, 4,000,000 characters and a nesting depth of 2 | `extractor.py` (`_MAX_*_ZIP`) |
| FR-DOC-07 | Users list documents with type, size, origin (official or manual) and state, and download ready documents | `GET /api/v1/licitaciones/{codigo}/documentos`, `/{documento_id}/archivo` |

## Bidders (BID)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-BID-01 | Users fetch the bidders of a process on demand from dataset `hgi6-6wh3`; the operation is idempotent | `modules/ofertas/`, `POST /api/v1/licitaciones/{codigo}/oferentes/sincronizar` |
| FR-BID-02 | The bidder list shows NIT, name, supplier code and publication date | `features/licitaciones/DocumentosOferentes.tsx` |

## Analysis (ANA)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-ANA-01 | There is at most one present analysis per process, shared by all users; requesting it again reuses the existing one | `modules/analisis/infrastructure/repository.py` (`ON CONFLICT (licitacion_id, perfil)`) |
| FR-ANA-02 | The API only enqueues analyses; a dedicated worker executes them, taking queued work with row locks so that a process is analyzed once at a time | `workers/analisis.py`, `FOR UPDATE SKIP LOCKED` in the repository |
| FR-ANA-03 | The analysis collects documents (downloading at most `DOCUMENTOS_MAX_DESCARGA`, 40 by default, pending files), bidders and catalog signals, and extracts the text before calling the AI | `modules/analisis/application/service.py` |
| FR-ANA-04 | The analysis records, for every source queried, the dataset, the query, the rows returned, the status and the dataset update time | `modules/ingesta/domain/evidencia.py`, `features/analisis/RecopilacionPanel.tsx` |
| FR-ANA-05 | The AI response must follow the JSON schema of the present analysis (summary, key information, risks, entity questions, company matrix, competition, evidence, recommendation); the backend validates it | `modules/ia/application/prompts.py`, `modules/ia/application/validacion.py` |
| FR-ANA-06 | The analysis exposes its state (`pendiente`, `recopilando`, `analizando`, `listo`, `error`, `sin_ia`) and the extraction progress (documents with text over total) while it runs | `GET /api/v1/analisis/presente/{codigo}`, `/progreso` |
| FR-ANA-07 | Without an AI key, the analysis ends in `sin_ia` after collecting and storing the inputs, which are reused when the AI is configured | `modules/analisis/application/service.py`, `PresenteWorkspace.tsx` |
| FR-ANA-08 | The system detects that inputs changed after an analysis (input hash) and flags it as outdated | `modules/analisis/application/service.py` (`input_hash`) |
| FR-ANA-09 | Users start (`POST /api/v1/analisis/presente/{codigo}`) or regenerate (`POST .../{codigo}/regenerar`) an analysis. Each request that queues new AI work consumes one unit of a per-user quota of 20 per hour in a sliding window; the unit is returned when the existing analysis is reused or the request fails before doing work; an exhausted quota answers `429` with `Retry-After`, and an unavailable Redis answers `503` (fail closed) | `modules/analisis/api/router.py`, `shared/ratelimit.py` (`analisis_cuota`) |
| FR-ANA-10 | The UI detects an analysis that made no progress for more than three minutes and offers to regenerate it | `features/analisis/PresenteWorkspace.tsx` |
| FR-ANA-11 | Users open the document cited by the AI at the cited page | `features/analisis/ResultadoPanel.tsx` (`Evidencia`) |
| FR-ANA-12 | Users record a human review with an agreement level (`de_acuerdo`, `parcial`, `en_desacuerdo`) and optional notes (up to 2,000 characters); the history of reviews is kept with reviewer, time and the AI decision at that time | `POST /api/v1/analisis/presente/{codigo}/revision`, `GET /revisiones`, `RevisionPanel.tsx` |
| FR-ANA-13 | Users answer the questions for the entity (up to 4,000 characters per answer); every change creates a new version with author and time; the answers can be exported as CSV | `GET/PUT /api/v1/analisis/presente/{codigo}/preguntas`, `/preguntas/historial`, `/preguntas/exportar`, `PreguntasPanel.tsx` |
| FR-ANA-14 | Users list recent analyses with state, recommendation and outdated flag | `GET /api/v1/analisis/presente`, `AnalisisRecientes.tsx` |

## AI configuration (AI)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-AI-01 | Administrators choose the active AI provider and model from a fixed list of OpenAI-compatible providers with fixed base URLs and allowed models | `modules/configuracion_ia/domain/politica.py`, `PUT /api/v1/admin/configuracion-ia` |
| FR-AI-02 | Administrators test the connection to the active provider | `POST /api/v1/admin/configuracion-ia/probar` |
| FR-AI-03 | Provider keys follow a hybrid model: a key in the server environment takes precedence and cannot be changed from the UI; otherwise a super administrator loads a key, which is validated against the provider before being stored encrypted | `modules/configuracion_ia/application/service.py`, `PUT/DELETE /api/v1/admin/configuracion-ia/claves/{proveedor}` |
| FR-AI-04 | The API never returns a full key; only a mask with the last four characters and the origin (`env` or `interfaz`) | `ConfiguracionIAService._mascara` |

## Notifications (NOT)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-NOT-01 | Users choose the days before closing at which they are alerted and the scope (followed, participated or both); the default is 5, 3 and 1 days | `PUT /api/v1/notificaciones/preferencias`, `modules/notificaciones/application/service.py` |
| FR-NOT-02 | The system generates at most one alert per user, process, threshold and scheduled closing date | `modules/notificaciones/infrastructure/repository.py` (`ON CONFLICT`) |
| FR-NOT-03 | Alerts are shown in the application: a bell with the unread count and a paginated list; users mark one or all as read; opening an alert navigates to the process | `features/notificaciones/` |

## Vigilance (VIG)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-VIG-01 | When enabled (`VIGILANCIA_ENABLED`), the worker screens open processes during working hours (08:00–18:00, Monday–Friday, `America/Bogota`, configurable) every `VIGILANCIA_INTERVALO_MINUTOS` (60) | `modules/vigilancia/application/service.py`, `domain/horario.py` |
| FR-VIG-02 | Each candidate is scored by rules: keywords (weighted, up to 60 points), business area (+20), priority entity (+10), budget within range (+10); an exclusion phrase or a budget out of range discards it | `modules/vigilancia/domain/scoring.py` |
| FR-VIG-03 | Scores below the lower band (30 by default) are discarded, scores at or above the upper band (80) are notified, and only the grey band in between is sent to the AI, within a daily cap (`VIGILANCIA_MAX_SCREENINGS_DIA`, 20) | `scoring.py`, `service.py` |
| FR-VIG-04 | A candidate is screened again only when its data changed (fingerprint) | `VigilanciaService`, `existe_screening` |
| FR-VIG-05 | Selected opportunities are sent to a Telegram chat with retries (`TELEGRAM_MAX_INTENTOS`, 3) | `modules/vigilancia/infrastructure/telegram.py`, `domain/mensaje.py` |
| FR-VIG-06 | Administrators edit the criteria (keywords and weights, areas, budget range, priority entities, exclusions, bands) in the UI; without saved criteria every candidate goes to the AI within the daily cap | `GET/PUT /api/v1/admin/vigilancia/criterios`, `CriteriosVigilanciaPage.tsx` |
| FR-VIG-07 | Every decision stores its reasons, prefixed `[Reglas]` when taken by rules, so it can be explained | `scoring.py` |

## Audit (AUD)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-AUD-01 | The system records access events (logins, logouts, failures, password changes and recovery, MFA, AI key changes) with e-mail, action, result and IP | `modules/identidad/`, `GET /api/v1/admin/logs`, `LogsPage.tsx` |
| FR-AUD-02 | The system records user activity with audit value (process views and exports, document uploads and views, analysis requests and reviews, answers, every administrative change) but not list searches; it never records passwords or keys | `modules/auditoria/`, `GET /api/v1/admin/actividad`, `ActividadPage.tsx`, `accionesActividad.ts` |
| FR-AUD-03 | Administrators filter activity by user e-mail, action and date range | `ActividadPage.tsx` |
| FR-AUD-04 | Access events are retained `AUTH_EVENTOS_RETENCION_DIAS` (365) days and activity `ACTIVIDAD_RETENCION_DIAS` (180) days, after which they are deleted automatically | `shared/config.py`, purge executed by `workers/sync_diario.py` |

## Profile (PRO)

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-PRO-01 | Users edit their name, position, phone and biography (up to 500 characters) | `PATCH /api/v1/usuarios/me`, `PerfilPage.tsx` |
| FR-PRO-02 | Users upload (JPEG, PNG, WebP, up to 2 MB) and remove an avatar | `POST/DELETE /api/v1/usuarios/me/avatar`, `AVATAR_MAX_BYTES` |
| FR-PRO-03 | Users switch between light and dark themes; the choice is remembered | `shared/theme/ThemeProvider.tsx` |
| FR-PRO-04 | A command palette (`Ctrl+K` / `⌘K`) navigates to any page and searches processes | `shared/ui/CommandPalette.tsx`, `app/AppLayout.tsx` |
