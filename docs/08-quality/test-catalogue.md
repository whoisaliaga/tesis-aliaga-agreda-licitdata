# Test catalogue

Each test case below states a verifiable property of LicitData and names the automated
test that executes it. Backend files are under `backend/tests/`, frontend unit files under
`frontend/src/`, and end-to-end specs under `frontend/e2e/`. The functional requirements
that these cases verify are described in [Requirements](../02-requirements/index.md).

The expected result of each case is the property stated in the "Case" column. A case
passes when the named tests pass.

## Identity and access

| ID | Case | Automated test |
| --- | --- | --- |
| TC-AUTH-01 | Valid credentials open a session; invalid credentials return a generic error that does not reveal which field failed | `test_identidad_api.py`, `e2e/auth.spec.ts` |
| TC-AUTH-02 | The session survives a reload; the refresh token rotates and a reused refresh token is rejected | `test_identidad_service.py`, `test_identidad_regresion.py`, `features/auth/refresh.test.ts` |
| TC-AUTH-03 | Brute-force and password-spray attempts are rate limited per IP and per IP plus email; limits can be shared through Redis and degrade safely without it | `test_identidad_api.py`, `test_ratelimit.py`, `test_redis.py` |
| TC-AUTH-04 | An administrator sets a temporary password or issues a single-use recovery link; existing sessions are revoked | `test_identidad_api.py`, `e2e/auth-recuperacion.spec.ts` |
| TC-AUTH-05 | SQL-injection attempts on identity inputs are harmless | `test_identidad_sqli_regresion.py` |
| TC-AUTH-06 | The password policy is enforced and published | `test_identidad_dominio.py` |
| TC-AUTH-07 | The TOTP second factor is generated, verified and enforced at login and through its life cycle | `test_totp.py`, `test_identidad_mfa.py` |
| TC-ROL-01 | Every route is classified; anonymous calls to private routes receive 401, roles below the minimum receive 403, public routes answer without a session, and the classification covers every endpoint | `test_matriz_autorizacion.py`, `test_autorizacion_matriz.py` |
| TC-ROL-02 | The roles are `analista` (base role of every authenticated user), `admin` and `superadmin`; actions that spend AI tokens or force synchronisations require at least `analista` | `test_matriz_autorizacion.py`, `e2e/permisos-roles.spec.ts`, `e2e/usuarios-admin.spec.ts` |
| TC-ROL-03 | Route guards hide administration pages from analysts | `shared/auth/guards.test.tsx`, `e2e/permisos.spec.ts` |
| TC-ADM-01 | An administrator lists, creates, activates and deactivates users and changes their role within the role hierarchy | `e2e/usuarios-admin.spec.ts`, `e2e/admin.spec.ts` |
| TC-ADM-02 | An administrator filters the authentication audit | `test_identidad_integration.py`, `e2e/admin.spec.ts` |
| TC-ADM-03 | An administrator sees the business actions of each user and filters them by user, action and date | `test_auditoria.py`, `test_auditoria_integration.py`, `features/admin/accionesActividad.test.ts`, `e2e/actividad.spec.ts` |
| TC-ADM-04 | An analyst cannot reach the activity log | `e2e/actividad.spec.ts` |

## Opportunities and catalogues

| ID | Case | Automated test |
| --- | --- | --- |
| TC-OPP-01 | Search with server-side filters, free-text search and pagination | `test_licitaciones_api.py`, `test_licitaciones_integration.py`, `features/licitaciones/api.filtros.test.ts`, `e2e/licitaciones.spec.ts`, `e2e/licitaciones-filtros.spec.ts` |
| TC-OPP-02 | Free-text search is parameterised (an injection attempt returns no error) and combines with the filters | `test_licitaciones_integration.py` |
| TC-OPP-03 | The detail drawer shows documents, bidders, dates, budget and the link to the SECOP II process | `e2e/drawer.spec.ts` |
| TC-OPP-04 | Follow and unfollow are idempotent | `test_licitaciones_api.py`, `e2e/licitaciones.spec.ts` |
| TC-OPP-05 | CSV export escapes commas, quotes and line breaks and neutralises formula prefixes (`=`, `+`, `-`, `@`, tab, carriage return) | `test_licitaciones_api.py` |
| TC-OPP-06 | Dates render in the `America/Bogota` time zone and the closing time is shown relative to now | `features/licitaciones/formato.cierre.test.ts`, `features/licitaciones/formato.test.ts` |
| TC-OPP-07 | Keyboard navigation, saved views and the command palette | `e2e/licitaciones-teclado.spec.ts`, `shared/ui/CommandPalette.test.tsx` |
| TC-OPP-08 | Large result sets keep the list responsive | `e2e/datos-masivos.spec.ts` |
| TC-OPP-09 | The KPI strip and the list page render their states | `features/licitaciones/KpiStrip.test.tsx`, `features/licitaciones/LicitacionesPage.test.tsx` |
| TC-CAT-01 | Catalogues are served and cached | `test_catalogos_api.py`, `test_catalogos_application.py`, `test_catalogos_integration.py` |

## Ingestion

| ID | Case | Automated test |
| --- | --- | --- |
| TC-ING-01 | SECOP II records map to the read model with normalised identities | `test_ingesta_mapper.py`, `test_ingesta_service.py` |
| TC-ING-02 | Repeated synchronisations are idempotent | `test_ingesta_integration.py` |
| TC-ING-03 | Source errors and rate limits are retried with back-off | `test_soda_reintentos.py` |
| TC-ING-04 | Synchronisations are queued and executed by the worker | `test_ingesta_cola.py`, `test_ingesta_api.py` |
| TC-ING-05 | Retention removes only closed opportunities that are neither followed nor marked as participated | `test_ingesta_integration.py` |

## Documents and bidders

| ID | Case | Automated test |
| --- | --- | --- |
| TC-DOC-01 | Documents are indexed, downloaded and stored with their status | `test_documentos_service.py`, `test_documentos_integration.py`, `e2e/documentos-oferentes.spec.ts` |
| TC-DOC-02 | Text is extracted from PDFs, with OCR for scanned pages, and from nested ZIP archives with guards | `test_extractor.py` |
| TC-DOC-03 | Downloads accept only HTTPS and allow-listed hosts, follow at most three revalidated redirects and stop at the size limit | `test_documentos_descarga_segura.py` |
| TC-DOC-04 | Manual upload is bounded and rejects oversized files without buffering them | `test_documentos_api.py` |
| TC-DOC-05 | The query to the official SECOP document archive records its evidence, including a measured zero | `test_archivos_evidencia.py` |
| TC-BID-01 | Bidders are listed and synchronised per process | `test_ofertas.py`, `test_ofertas_integration.py` |

## Alerts and profile

| ID | Case | Automated test |
| --- | --- | --- |
| TC-ALT-01 | Alert preferences (days before closing and scope) are saved | `test_notificaciones.py`, `features/notificaciones/api.test.ts` |
| TC-ALT-02 | One notification is created per process, threshold and close date | `test_notificaciones_service.py`, `test_notificaciones_integration.py`, `e2e/notificaciones.spec.ts` |
| TC-PRO-01 | The profile and the avatar are edited; sessions are listed and can be revoked | `e2e/perfil.spec.ts` |

## Analysis and AI

| ID | Case | Automated test |
| --- | --- | --- |
| TC-ANA-01 | An analysis is shared per process, queued and executed once | `test_analisis.py`, `test_worker_analisis.py`, `test_analisis_integration.py` |
| TC-ANA-02 | The AI result is validated; invalid JSON gets one repair attempt and then the analysis ends in `error` | `test_ia.py` |
| TC-ANA-03 | Human review stores reviewer, timestamp and notes, with history | `test_analisis.py`, `e2e/analisis.spec.ts` |
| TC-ANA-04 | A changed input marks the analysis as outdated | `test_analisis.py` |
| TC-ANA-05 | Without an AI key the analysis ends as `sin_ia` and keeps its collected inputs | `test_analisis.py`, `test_configuracion_ia.py` |
| TC-ANA-06 | The collection evidence shows measured zero documents or bidders | `test_archivos_evidencia.py`, `features/analisis/resumen.test.ts` |
| TC-ANA-07 | Answers to analysis questions keep every earlier version with its author and date; the current answer is the latest | `test_respuestas_integration.py`, `features/analisis/PreguntasPanel.test.tsx` |
| TC-ANA-08 | The analysis workspace polls progress and renders context | `features/analisis/sondeo.test.ts`, `features/analisis/ContextoPanel.test.tsx`, `features/analisis/PresenteWorkspace.test.tsx` |
| TC-IA-01 | The AI configuration stores the key encrypted and never returns it; the connection test reports success or failure | `test_configuracion_ia.py`, `test_configuracion_segura.py`, `e2e/admin.spec.ts` |

## Opportunity vigilance

| ID | Case | Automated test |
| --- | --- | --- |
| TC-VIG-01 | Rule scoring resolves the obvious cases without AI: exclusions and amounts outside the range discard, keywords, areas and entities add points, and the score falls in a band | `test_vigilancia_scoring.py` |
| TC-VIG-02 | The lightweight AI screening prompt uses the saved criteria and its response is validated | `test_ia_screening.py`, `test_vigilancia_analizador.py` |
| TC-VIG-03 | Vigilance runs only within business hours in the configured time zone | `test_vigilancia_horario.py` |
| TC-VIG-04 | The service respects the daily screening quota, de-duplicates alerts and sends pending ones | `test_vigilancia_service.py` |
| TC-VIG-05 | The Telegram message is formatted correctly; the Telegram client reports availability and never leaks its token | `test_vigilancia_mensaje.py`, `test_vigilancia_telegram.py` |
| TC-VIG-06 | The editable scoring criteria are validated and administered through the admin API and page | `test_vigilancia_criterios.py`, `features/admin/criteriosVigilancia.test.ts`, `e2e/vigilancia-criterios.spec.ts` |
| TC-VIG-07 | Vigilance metrics record who decided (rules or AI), postponed items and alerts sent | `test_vigilancia_metricas.py` |

## Platform, security and operations

| ID | Case | Automated test |
| --- | --- | --- |
| TC-SEC-01 | `/docs`, `/redoc` and `/openapi.json` are disabled, and the timing header is absent, outside local environments | `test_endurecimiento_http.py` |
| TC-SEC-02 | HTTP is redirected to HTTPS and security headers are present | `test_redireccion_https.py` |
| TC-SEC-03 | The application refuses to start with unsafe production configuration; the production `.env` checker reports every problem | `test_configuracion_segura.py`, `test_check_env_produccion.py` |
| TC-SEC-04 | The production Compose file defines every variable that the backend configuration requires | `test_check_compose_configuracion.py` |
| TC-SEC-05 | Main pages have no critical or serious accessibility violations | `e2e/a11y.spec.ts` |
| TC-PERF-01 | Queries, batches, singletons and performance settings behave as designed (SQL shape, statements sent, instances created, payload size) | `test_rendimiento.py` |
| TC-PERF-02 | Performance indexes exist in the migrated database, including the trigram index on the process code | `test_indices_integration.py` |
| TC-PERF-03 | The regeneration quota is atomic and expires correctly against a real Redis | `test_ratelimit_redis.py` |
| TC-OPS-01 | Health endpoints, structured JSON logs and Prometheus metrics | `test_salud_y_errores.py`, `test_logging_json.py`, `test_metricas.py` |
| TC-OPS-02 | The backup waits for a consistent snapshot; environment helpers behave | `test_backup_espera_snapshot.py`, `test_lib_entorno.py` |
| TC-OPS-03 | The load-baseline tool refuses to run without credentials and never accepts a password as an argument | `test_scripts_operacion.py` |
| TC-OPS-04 | The lazy-route budget fails without a build and passes within budget | `test_lazy_route_budget.py` |
| TC-UX-01 | Error states, navigation, theme, home page and the mobile viewport | `e2e/errores.spec.ts`, `e2e/navegacion.spec.ts`, `e2e/tema.spec.ts`, `e2e/inicio.spec.ts`, `e2e/mobile.spec.ts`, `shared/theme/ThemeProvider.test.tsx` |
| TC-UX-02 | Visual regression of key screens in light and dark themes | `e2e/visual.spec.ts` (`make qa-visual`) |

## Manual cases

These cases have no automated test and are executed by hand.

| ID | Case | Procedure |
| --- | --- | --- |
| TC-MAN-01 | Real AI provider smoke test | Enter a real key in the AI configuration page, run one analysis, check the report and its citations |
| TC-MAN-02 | Restore from backup | Run `scripts/restore_test.sh` against an isolated database and compare with the row-count manifest of the backup |
| TC-MAN-03 | HTTPS activation | Follow the TLS procedure in [Operations](../10-operations/index.md) with a real domain; check headers, redirect and renewal |
| TC-MAN-04 | Post-installation checks | Follow the post-deployment checklist in [Operations](../10-operations/index.md) |
| TC-MAN-05 | Load baseline of the search endpoint | `make load-baseline ARGS="--requests 200 --concurrency 10"` against the running stack; compare with [Performance](performance.md) |

## Suite inventory

The table counts test declarations in the source tree (`def test_` in pytest, `it(` or
`test(` in Vitest, `test(` in Playwright). Parametrised tests and tests generated in loops
expand to more executed cases at run time; for example, the authorisation matrix executes
one case per endpoint and role, and the accessibility and visual specs run once per theme.
Run the suites for executed counts.

### Backend (`backend/tests/`, 679 test functions)

| Area (file prefix) | Test functions |
| --- | --- |
| `identidad`, `totp` | 98 |
| `vigilancia` | 60 |
| `licitaciones` | 58 |
| `check` (production `.env` and Compose checkers) | 57 |
| `ingesta`, `soda` | 49 |
| `configuracion` (AI configuration and safe configuration) | 41 |
| `documentos`, `extractor`, `archivos` | 70 |
| `analisis`, `respuestas`, `worker` | 47 |
| `ratelimit`, `redis` | 33 |
| `rendimiento`, `indices`, `lazy` | 34 |
| `notificaciones` | 19 |
| `ia` | 19 |
| `auditoria` | 16 |
| `catalogos` | 12 |
| `matriz`, `autorizacion` | 12 |
| `ofertas` | 10 |
| Platform and operations (`salud`, `logging`, `metricas`, `endurecimiento`, `redireccion`, `backup`, `lib`, `scripts`, other) | 44 |

Sixteen files carry the `integration` marker and need PostgreSQL (and, for the quota tests,
Redis).

### Frontend

| Suite | Files | Declarations |
| --- | --- | --- |
| Vitest unit and component (`frontend/src/**/*.test.ts(x)`) | 23 | 88 |
| Playwright end to end (`frontend/e2e/*.spec.ts`) | 24 | 103 |

The visual specification compares eight committed baselines (four screens in two themes).
