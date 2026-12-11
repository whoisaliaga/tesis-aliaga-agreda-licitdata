# Limitations

This page lists what the verification of LicitData does not cover, and the risks that are
accepted by design. Each item states why it is not covered and what mitigates it. The
product-level limitations and future work are described in
[Requirements](../02-requirements/index.md).

## Gaps in the verification

| Item | Why it is not covered | Mitigation |
| --- | --- | --- |
| Load, stress and soak tests | No target for concurrent users or response time has been agreed; without a target, a load test cannot pass or fail | A reproducible baseline of the search endpoint exists (`make load-baseline`), and Grafana records latency and queue depth; see [Performance](performance.md) |
| Real AI provider in automated suites | Provider calls cost tokens and their output is not deterministic | The AI client is tested with a replaced HTTP layer covering the failure modes; a manual smoke test (TC-MAN-01) checks a real provider |
| Independent penetration test and dynamic scanning (DAST) | Not performed within the project | Security controls are pinned by regression tests, static security rules and supply-chain audits; see [Security testing](security-testing.md) |
| HTTPS with a real certificate and domain | Requires a public domain, DNS and open ports | The production overlay is exercised with `scripts/rehearsal_tls.sh` using a self-signed or supplied certificate; HTTPS redirect and headers are also pinned by `test_redireccion_https.py` |
| Restore from an external backup destination in a real deployment | `BACKUP_REMOTE` is empty until a deployment provides a destination | `scripts/rehearsal_backup_externo.sh` rehearses the mechanism against a second MinIO; the local restore is verified by `scripts/restore_test.sh` against the row-count manifest |
| Acceptance run | No acceptance run or signed record exists in the repository | The procedure, the walkthrough and the evidence script are ready; see [Acceptance testing](acceptance-testing.md) |
| Relevance quality of search | Tests assert the query shape, the indexes and that search works, but there is no data set of queries with expected rankings | Accent-insensitive and typo-tolerant behaviour is exercised through the general search tests and the end-to-end suite |
| Frontend unit coverage | The unit threshold is modest (25 % lines) because screens are tested end to end, which line coverage does not measure | Playwright covers every user-visible flow; the threshold is a ratchet against regression |
| Development toolchain advisories | `make audit` audits production dependencies only; linters and test runners are excluded | Development dependencies never reach the browser bundle or the backend image |

## Constraints of the test setup

| Constraint | Consequence | How it is handled |
| --- | --- | --- |
| Integration and end-to-end suites share the Compose PostgreSQL | Running them concurrently produces ambiguous failures | Run them one after the other; the end-to-end global setup re-seeds the QA data |
| End-to-end specs select elements by visible text, labels and placeholders | Changing a label can break a spec without a functional defect | Run the end-to-end suite after any change to a page, label or placeholder |
| The end-to-end suite runs with one worker | Longer execution time | Required for a deterministic, order-independent run on shared data |
| The smoke test triggers the per-IP login limit | Suites that log in within five minutes afterwards fail | The smoke test runs last in every sequence |
| No hosted CI | A gate protects only when it is run | Hooks enforce lint, secret scanning and the backend unit suite on every commit and push; the full gate is part of the release procedure |
| Two React Compiler lint rules are warnings | Some components still set state in effects or read the clock during render | The rules remain visible in every lint run; rewriting those components carries behaviour risk and is planned separately |

## Accepted risks

| Risk | Reason for acceptance | Mitigation |
| --- | --- | --- |
| Secrets live in the server `.env` instead of a managed secret store | Keeps the deployment self-contained on one host | The `.env` is checked by `scripts/check_env_produccion.py`, which requires every secret, rejects development defaults and requires restrictive file permissions; the application refuses to start with unsafe secrets |
| The object-storage image comes from a third-party registry mirror | Public registries may require authentication for the upstream image | The image is pinned by digest (`MINIO_IMAGE` in `env.production.example`) and can be copied to a private registry |
| No outbound email | Password recovery is administrator-managed | Administrators set temporary passwords or issue single-use recovery links; see [Security and governance](../09-security-and-governance/index.md) |
| No automatic alerting from the observability stack | Prometheus rules in `observability/prometheus/rules.yml` are recording rules for dashboards, not alerts | Dashboards report API, queue, AI and host metrics; operational checks are described in [Operations](../10-operations/index.md) |
| Documents of very recent processes can be missing from the official yearly SECOP archive | The archive is published by the data source with a delay | Users can upload documents manually and re-run the analysis |
