# Limitations and future work

This page states honestly what the current system does not do, why, and what
would be needed to do it. It serves the "limitations" and "future work" sections
of the thesis. Items are grouped by area; each has an identifier so it can be
referenced.

## Limitations of the current system

### Data sources

| ID | Limitation | Consequence | Mitigation in place |
| --- | --- | --- | --- |
| LIM-01 | The SECOP document archive datasets are periodic dumps | Recently published processes can lack documents for days, even when the process page on SECOP already lists them | Each analysis records the per-source query evidence and shows it; analysts upload missing files manually (origin `manual`) and re-analyze |
| LIM-02 | Automatic document retrieval is limited to the official archive and an allow-list of official hosts | No retrieval from other sources, by design (no scraping) | Manual upload |
| LIM-03 | The scheduled synchronization covers only the last `SYNC_DIAS_ATRAS` days (2 by default) | If the worker is stopped for longer, the missed days are not recovered automatically | Administrators synchronize an explicit date range from the UI; operators run `backfill` |
| LIM-04 | Bidders of open processes are often not published until the process closes | An analysis of an open process may show zero bidders | The UI explains the situation and the evidence panel shows the query |
| LIM-05 | A single analysis downloads at most `DOCUMENTOS_MAX_DESCARGA` pending files (40 by default) | Very large processes may be analyzed with part of their documents | The remaining indexed files stay available; the limit is configurable |

### AI

| ID | Limitation | Consequence | Mitigation in place |
| --- | --- | --- | --- |
| LIM-06 | The model context is bounded (100,000 characters in total, 30,000 per document) | Long documents are truncated | Gaps and confidence make the limitation visible |
| LIM-07 | Risk severity in the UI is inferred from the risk text with a heuristic, because the AI contract has no structured severity | Severity labels can be imprecise | Risks are always shown in full |
| LIM-08 | Provider rate limits and outages affect generation | Analyses may end in `error` | Inputs are preserved; retry and regeneration; per-user quota |
| LIM-09 | The quality of the recommendation depends on the provider and model chosen | Results vary between providers | Human review is mandatory in the workflow; prompt version and model are stored with every result |

### Product

| ID | Limitation | Consequence |
| --- | --- | --- |
| LIM-10 | No e-mail delivery | Alerts are in-app (and Telegram for vigilance); invitations and password recovery are handled by administrators |
| LIM-11 | Second-factor enrollment is available through the API and the command line, not through a profile screen | Enrollment requires assistance from an operator or an API client |
| LIM-12 | Saved views and table density are stored in the browser | They do not follow the user across devices |
| LIM-13 | The service catalog of the company is loaded through database migrations | Changing it requires a migration rather than an administration screen |
| LIM-14 | There is a single analysis profile (present analysis of open processes) | Historical market analysis of contracts and companies is out of scope |

### Operations

| ID | Limitation | Consequence | Mitigation in place |
| --- | --- | --- | --- |
| LIM-15 | Single-host deployment | The loss of the host means downtime until it is rebuilt | Backups with a verified restore procedure; see [operations](../10-operations/index.md) |
| LIM-16 | Backups stay on the same host until an external destination (`BACKUP_REMOTE`) is configured | Losing the host would also lose local backups | Scheduled daily backup and restore test |
| LIM-17 | Metrics and logs are collected and visualized, but no alerting channel is configured | Problems are detected by looking at dashboards | Prometheus recording rules precompute the key indicators (`observability/prometheus/rules.yml`); health endpoints |
| LIM-18 | Secrets live in a `.env` file on the server | No managed secret store | The application refuses to start with default or weak secrets in production |
| LIM-19 | The MinIO image comes from a public mirror, pinned by digest | Supply-chain dependency on the mirror | Digest pinning; the image is configurable (`MINIO_IMAGE`) |
| LIM-20 | Frontend behavior is covered mostly by end-to-end tests | Unit coverage of the frontend is lower than that of the backend | Playwright suite on desktop and mobile viewports, accessibility and visual checks; coverage ratchet; see [quality](../08-quality/index.md) |

## Future work

### Product and AI

| ID | Item | Closure criteria |
| --- | --- | --- |
| FW-01 | E-mail adapter (SMTP or provider API) | Invitations and alerts delivered through a real provider configured from the environment, with a verified sender domain |
| FW-02 | Second-factor enrollment screen in the profile | Users enroll and disable TOTP from **Mi perfil** without operator help |
| FW-03 | Structured risk severity in the AI contract | The JSON schema includes severity; the UI heuristic is removed |
| FW-04 | Per-analysis AI budget and cost reporting | Tokens and estimated cost per analysis and per user visible to administrators |
| FW-05 | Queue position in the analysis screen | The user sees how many analyses are ahead in the queue |
| FW-06 | Administration screen for the company service catalog | The catalog is edited without migrations |
| FW-07 | Validation of the vigilance criteria with real usage | The commercial team reviews a first sample of vigilance decisions and adjusts keywords, weights and bands |
| FW-08 | Evaluation of the AI output with human reviewers | A sample of analyses is reviewed and agreement rates are measured from the stored reviews |
| FW-09 | Institutional access to an official document API | Formal access that removes the need for manual uploads |
| FW-10 | Historical market analysis as a separate module | Contracts and companies analysis built on the integrated contracts dataset |

### Operations and security

| ID | Item | Closure criteria |
| --- | --- | --- |
| FW-11 | Alert delivery with Alertmanager | Operational alerts reach an agreed channel |
| FW-12 | Distributed tracing | Traces visible in Grafana next to metrics and logs |
| FW-13 | External, encrypted backup destination | `BACKUP_REMOTE` configured and a restore from the external copy rehearsed |
| FW-14 | Production go-live prerequisites | Domain, DNS records, open ports 80/443, TLS certificate, provisioned server, complete production `.env`, smoke test |
| FW-15 | Managed secret store | Decision recorded between a secret manager and the `.env` file |
| FW-16 | Dynamic security testing | Penetration test on a staging environment |
| FW-17 | High availability decision | Either a second host or a formally accepted single-host risk, with agreed RTO and RPO |
| FW-18 | Restricted access to observability | Grafana and Prometheus reachable only through a VPN or internal network |

### Governance

The security and AI governance documentation is aligned with ISO/IEC 27001 and
ISO/IEC 42001 (see [security and governance](../09-security-and-governance/index.md)).
Open governance work consists of putting the documented processes into practice:

| ID | Item |
| --- | --- |
| FW-19 | Appoint the governance roles (product owner, security officer, data protection officer, AI officer, operations lead, development lead, internal auditor) |
| FW-20 | Approve the scope, the risk register and risk acceptances, the statement of applicability and the policies |
| FW-21 | Run the first quarterly access review, the incident tabletop exercise, the AI impact assessment and the internal alignment review |
| FW-22 | Complete supplier due diligence for the AI providers, the messaging channel, hosting and backup destinations |
| FW-23 | Define and approve the retention and deletion policy for personal data |
| FW-24 | Deliver the initial security awareness training |

Certification against the ISO standards is outside the scope of the project; the
goal is alignment.

### Engineering

| ID | Item |
| --- | --- |
| FW-25 | Raise frontend unit coverage beyond the current ratchet |
| FW-26 | Adopt the remaining React compiler lint rules that are warnings today |
| FW-27 | Continuous integration pipeline (the quality gates run locally through Git hooks and `make` targets today) |
