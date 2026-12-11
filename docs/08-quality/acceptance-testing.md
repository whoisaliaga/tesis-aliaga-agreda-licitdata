# Acceptance testing

Acceptance testing answers whether LicitData does what its users need, as opposed to
whether its code is correct. It is a guided walkthrough of the product's capabilities, run
on the QA stack in front of the people who accept the system, and backed by evidence that
the automated suites produce at the same time.

At the time of writing, no acceptance run or signed acceptance record exists in the
repository. This page is the procedure and the template for one.

## Scope

| Area | What is accepted |
| --- | --- |
| Identity | Sign in and out, session persistence, administrator-managed password recovery, second factor for privileged accounts, role permissions |
| Catalogues and search | Listing, server-side filters, free-text search, follow, CSV export |
| Opportunities | Detail with documents and bidders, close-date alerts |
| Documents | Listing, manual upload, download, text extraction (PDF, OCR, ZIP) |
| Bidders | Bidders per process |
| Analysis | Shared analysis per process, AI report with citations, human review, questions with answer history |
| Vigilance | Editable scoring criteria and alerts |
| Administration | Users and roles, authentication audit, activity log, synchronisations, AI configuration |
| Operations | Health, structured logs, metrics, dashboards, backup and restore |

Load tests, HTTPS with a real certificate and restore from an external backup destination
are outside the automated acceptance evidence; they are covered by manual cases or listed
in [Limitations](limitations.md).

## Collecting the evidence

```bash
scripts/uat_evidencia.sh                    # full run, evidence in evidencias/uat-<timestamp>/
scripts/uat_evidencia.sh --destino DIR      # write the evidence elsewhere
scripts/uat_evidencia.sh --rapido           # seed and smoke test only, for a short demonstration
```

The script records the environment (date in `America/Bogota`, host, commit and branch, and
the status of every Compose service) and then runs, in this order:

| Step | Command |
| --- | --- |
| Seed QA data | `make qa-seed` |
| End-to-end suite | `make qa-e2e` |
| Accessibility | `make qa-a11y` |
| Visual regression | `make qa-visual` |
| Integration suite | `make test-integration` |
| Backend tests | `make test-back` |
| Frontend tests | `make test-front` |
| Static analysis | `make lint` |
| Documentation | `make docs` |
| Stack smoke test | `bash scripts/smoke_stack.sh` |

The smoke test runs last on purpose: its rate-limit check blocks the host's IP for five
minutes, and suites that log in afterwards would fail for that reason rather than because of
a defect.

Each step writes its own log file. The script then writes `informe.md` with a table of
step, result (OK or failure) and log file, plus how to reproduce the run and the list of
manual cases still to execute. It exits with 1 if any step failed. The `evidencias/`
directory is the artefact attached to the acceptance record.

The script only seeds the deterministic QA data in the QA stack and reads everything else;
it does not modify real data.

## Walkthrough

The order below is the sequence followed with the acceptors. Each step has an expected
result and the automated test that covers the same behaviour.

| # | Step | Expected result | Automated coverage |
| --- | --- | --- | --- |
| 1 | Sign in as an administrator | The session opens and the menu shows the administration sections | `e2e/auth.spec.ts` |
| 2 | Sign in with a wrong password | A generic error that does not say which field failed | `e2e/auth.spec.ts` |
| 3 | List opportunities, filter by state and by amount | The list and the total match the filters | `e2e/licitaciones.spec.ts`, `e2e/licitaciones-filtros.spec.ts` |
| 4 | Search a term | Results are ordered by relevance and the process opens | `e2e/licitaciones.spec.ts` |
| 5 | Follow an opportunity and reload | It stays followed | `e2e/licitaciones.spec.ts` |
| 6 | Export the listing | A CSV with the same rows; a value starting with `=` is neutralised | `test_licitaciones_api.py` |
| 7 | Open a process | Documents, bidders, dates, budget and the link to SECOP II are shown | `e2e/drawer.spec.ts` |
| 8 | Upload a document manually | It is listed and its text is extracted | `e2e/documentos-oferentes.spec.ts` |
| 9 | Set alert preferences | Preferences are saved and the alert appears | `e2e/perfil.spec.ts`, `e2e/notificaciones.spec.ts` |
| 10 | Edit the profile and the photo | Changes are saved | `e2e/perfil.spec.ts` |
| 11 | Request an analysis of a process | It is queued and finishes with a report and citations | `e2e/analisis.spec.ts` |
| 12 | Answer an analysis question and review the analysis | The answer is saved with its author and appears in the history | `e2e/analisis.spec.ts` |
| 13 | As an analyst, try to open the administration | The routes are not offered and the API returns 403 | `e2e/permisos.spec.ts`, `e2e/permisos-roles.spec.ts` |
| 14 | As an administrator, create a user, deactivate it and change its role | The administration works and the audit records it | `e2e/usuarios-admin.spec.ts`, `e2e/admin.spec.ts` |
| 15 | Enter an AI provider key in the AI configuration and run an analysis | The key is stored encrypted, never shown again, and the analysis uses it | `e2e/admin.spec.ts`, TC-MAN-01 |
| 16 | Edit the vigilance criteria | Bands and keywords are shown; changes can be saved or discarded | `e2e/vigilancia-criterios.spec.ts` |
| 17 | Review and revoke active sessions | Sessions are listed and can be closed | `e2e/perfil.spec.ts` |
| 18 | Navigate with the keyboard and the command palette | The palette opens, filters and navigates | `e2e/licitaciones-teclado.spec.ts`, `e2e/navegacion.spec.ts` |
| 19 | Use the application on a phone | The menu opens, there is no horizontal scroll and controls are usable | `e2e/mobile.spec.ts` |
| 20 | Switch between light and dark themes | The theme applies and persists | `e2e/tema.spec.ts` |
| 21 | Open the Grafana dashboards | The dashboards show data | Manual observation |

### Manual cases in the acceptance

| ID | Case | When |
| --- | --- | --- |
| TC-MAN-01 | One analysis with a real AI provider key, with citations | When a production key is available |
| TC-MAN-02 | Restore a backup into an isolated database and compare the manifest | Before going live |
| TC-MAN-03 | HTTPS with the real certificate, redirect and renewal | When the domain exists |
| TC-MAN-04 | Post-installation checks | After deployment |
| TC-MAN-05 | Load baseline of the search endpoint | Before going live, once a target is agreed |

The procedures are in the [Test catalogue](test-catalogue.md).

## Acceptance record

The acceptors fill in and sign the following record. Defects found during the run are added
to the list of open items with a new identifier.

| Field | Value |
| --- | --- |
| Commit | |
| Environment | |
| Date and time (America/Bogota) | |
| Evidence attached | `evidencias/uat-<timestamp>/informe.md` |
| Cases executed | |
| Cases failed | |
| Defects found | |
| Result | Accepted / Accepted with conditions / Rejected |
| Signed by (name, role) | |
| Observations | |
