# User stories

The stories describe the system from the point of view of its users. Every story
listed here is implemented. The evidence column points to the code and to the
test suites that exercise it: backend tests in `backend/tests`, frontend unit and
component tests next to the code (`frontend/src/**/*.test.ts(x)`), and end-to-end
tests in `frontend/e2e`.

Stories that are not implemented are listed in
[limitations and future work](limitations-and-future-work.md).

## Identity and access

| ID | As a… | I want to… | So that… | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- |
| US-AUTH-01 | user | sign in with my e-mail and password | I can use the platform | Valid credentials open a session; invalid credentials show a generic error; repeated failures are temporarily blocked | `frontend/e2e/auth.spec.ts`, `backend/tests/test_identidad_api.py`, `backend/tests/test_ratelimit.py` |
| US-AUTH-02 | user | stay signed in when I reload the page | I do not lose my work | The refresh cookie rotates and restores the session | `frontend/src/features/auth/refresh.test.ts` |
| US-AUTH-03 | user | protect my account with a second factor | a stolen password is not enough | With TOTP enabled, login asks for a 6-digit code; wrong codes are rate limited | `backend/tests/test_identidad_mfa.py`, `backend/tests/test_totp.py` |
| US-AUTH-04 | user who forgot the password | recover access through an administrator | I can sign in again without e-mail | An administrator sets a temporary password or generates a one-use link valid for 30 minutes; using the link closes my other sessions | `frontend/e2e/auth-recuperacion.spec.ts`, `backend/tests/test_identidad_service.py` |
| US-AUTH-05 | user | see and close my active sessions | I can cut access from a lost device | The list shows device, IP and times; I can close one session or all the others | `frontend/src/features/perfil/SesionesPerfil.tsx`, `backend/tests/test_identidad_api.py` |

## Administration

| ID | As a… | I want to… | So that… | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- |
| US-ADM-01 | administrator | create users and manage roles and state | the right people have the right access | The role hierarchy is enforced on the server: admins manage analysts, only super administrators manage privileged accounts | `frontend/e2e/admin.spec.ts`, `backend/tests/test_identidad_dominio.py`, `backend/tests/test_autorizacion_matriz.py` |
| US-ADM-02 | administrator | review access events | I can detect suspicious access | Events can be filtered by result (success or failure) | `frontend/src/features/admin/LogsPage.tsx`, `backend/tests/test_identidad_api.py` |
| US-ADM-03 | administrator | see what each user did | I can answer "who did what and when" | Activity filtered by user, action and date range; 180-day retention | `frontend/e2e/actividad.spec.ts`, `frontend/src/features/admin/accionesActividad.test.ts`, `backend/tests/test_auditoria.py` |
| US-ADM-04 | administrator | trigger a synchronization for a date range | I can recover missed days | The run is queued, executed by the worker, and its counters appear in the history | `backend/tests/test_ingesta_api.py`, `backend/tests/test_ingesta_cola.py` |
| US-ADM-05 | administrator | choose the AI provider and model and test the connection | analyses use the provider we pay for | Only allowed models are offered; the test reports success or the provider error | `backend/tests/test_configuracion_ia.py` |
| US-ADM-06 | super administrator | load a provider key from the UI | I do not need server access to rotate a key | The key is validated before saving, stored encrypted, shown only as a mask; a key in `.env` takes precedence | `backend/tests/test_configuracion_ia.py` |
| US-ADM-07 | administrator | edit the vigilance criteria | the alerts match our commercial focus | Keywords with weights, areas, budget range, priority entities, exclusions and bands are saved and applied on the next pass | `frontend/src/features/admin/criteriosVigilancia.test.ts`, `backend/tests/test_vigilancia_criterios.py` |

## Opportunities

| ID | As a… | I want to… | So that… | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- |
| US-OPP-01 | analyst | search open processes with filters | I find relevant opportunities quickly | Server-side search tolerant to accents and typing errors; filters; pagination; sorting; filters reflected in the URL | `frontend/src/features/licitaciones/LicitacionesPage.test.tsx`, `api.filtros.test.ts`, `backend/tests/test_licitaciones_api.py` |
| US-OPP-02 | analyst | open a process detail | I understand it at a glance | Entity, NIT, budget, dates and timeline, responses, award data when available, link to SECOP | `frontend/e2e/drawer.spec.ts` |
| US-OPP-03 | analyst | follow a process | I get closing alerts for it | Follow and unfollow are idempotent; followed processes are never removed by retention | `backend/tests/test_licitaciones_api.py`, `backend/tests/test_licitaciones_integration.py` |
| US-OPP-04 | analyst | export the current list | I can work with it in a spreadsheet | CSV with formula injection protection | `backend/tests/test_licitaciones_api.py` |
| US-OPP-05 | analyst | see closing times in Bogota time | I do not miscalculate deadlines | Dates rendered in `America/Bogota`; closing badges with days left | `frontend/src/features/licitaciones/formato.test.ts`, `formato.cierre.test.ts` |
| US-OPP-06 | analyst | save a set of filters as a named view | I can reapply it later | Views stored in the browser; can be reapplied and deleted | `frontend/src/features/licitaciones/LicitacionesPage.tsx` |
| US-OPP-07 | analyst | see at a glance how many processes are open, in progress, followed and bid on | I know where to focus | KPI cards with counters that apply the view on click | `frontend/src/features/licitaciones/KpiStrip.test.tsx` |

## Documents and bidders

| ID | As a… | I want to… | So that… | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- |
| US-DOC-01 | analyst | collect the documents of a process | I do not download them by hand | Index from the official archive, background download to storage, visible state | `frontend/e2e/documentos-oferentes.spec.ts`, `backend/tests/test_documentos_service.py`, `backend/tests/test_documentos_descarga_segura.py` |
| US-DOC-02 | analyst | get the text of scanned PDFs | the analysis can read them | Native text or OCR | `backend/tests/test_extractor.py` |
| US-DOC-03 | analyst | process ZIP files | annexes inside archives are not lost | Nested ZIP support with size, entry and depth guards | `backend/tests/test_extractor.py` |
| US-DOC-04 | analyst | upload documents myself when the archive lags | I can analyze recent processes | Multiple upload; files marked as manual; optional automatic re-analysis after upload | `frontend/src/features/analisis/CargaDocumentos.tsx`, `backend/tests/test_documentos_api.py` |
| US-BID-01 | analyst | see who bid on a process | I know the competition | Bidders from the official dataset, fetched on demand, idempotent | `backend/tests/test_ofertas.py` |

## Analysis

| ID | As a… | I want to… | So that… | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- |
| US-ANA-01 | analyst | analyze an open process | I can decide whether to bid | Opening the analysis starts it automatically if none exists; inputs are collected once and shared | `frontend/src/features/analisis/inicio.test.ts`, `frontend/e2e/analisis.spec.ts`, `backend/tests/test_analisis.py` |
| US-ANA-02 | analyst | follow the progress of an analysis | I know when it is ready | States and steps (collecting, extracting text with counts, analyzing); I can leave the page | `frontend/src/features/analisis/PresenteWorkspace.test.tsx`, `sondeo.test.ts`, `backend/tests/test_worker_analisis.py` |
| US-ANA-03 | analyst | receive an executive recommendation | I save hours of reading | Decision with confidence, rationale, conditions, summary, key information, risks, questions, market, evidence | `frontend/src/features/analisis/resumen.test.ts`, `backend/tests/test_ia.py` |
| US-ANA-04 | analyst | verify the AI's claims | I can trust the report | Citations open the document at the page; collection evidence explains zero results; gaps are listed | `frontend/src/features/analisis/ContextoPanel.test.tsx`, `backend/tests/test_archivos_evidencia.py` |
| US-ANA-05 | analyst | record my agreement with the AI | a person is accountable for the decision | Agreement level and notes; history with reviewer, time and AI decision | `backend/tests/test_analisis.py` |
| US-ANA-06 | bid manager | record answers to the questions for the entity | the team shares what the entity said | Versioned answers with author and time; CSV export | `frontend/src/features/analisis/PreguntasPanel.test.tsx`, `backend/tests/test_respuestas_integration.py` |
| US-ANA-07 | analyst | know when an analysis is outdated | I do not decide on stale information | Changed inputs flag the analysis; regeneration available | `frontend/src/features/analisis/PresenteWorkspace.test.tsx`, `backend/tests/test_analisis.py` |

## Notifications and profile

| ID | As a… | I want to… | So that… | Acceptance criteria | Evidence |
| --- | --- | --- | --- | --- | --- |
| US-NOT-01 | analyst | choose when I am alerted before a closing date | alerts fit my workflow | Days 7, 5, 3, 1 and scope (followed, participated, both) | `backend/tests/test_notificaciones_service.py` |
| US-NOT-02 | analyst | receive alerts in the application | I do not miss deadlines | One notification per process, threshold and closing date; unread counter on the bell | `frontend/src/features/notificaciones/api.test.ts`, `backend/tests/test_notificaciones.py` |
| US-VIG-01 | commercial team | be told about promising new opportunities | we react early | During working hours, rules score candidates, the AI screens the grey band, and selected ones reach the team's Telegram chat | `backend/tests/test_vigilancia_service.py`, `test_vigilancia_scoring.py`, `test_vigilancia_telegram.py` |
| US-PRO-01 | user | edit my profile and avatar | colleagues recognize me | Name, position, phone, biography, image | `frontend/src/features/perfil/PerfilPage.tsx`, `backend/tests/test_identidad_api.py` |
