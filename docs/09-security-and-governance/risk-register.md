# 9.10 Risk Register

The risk register lists the information-security, AI and continuity risks of LicitData,
their owners and their treatment. It is reviewed monthly by the security and risk
committee and in full every quarter by the steering committee
([9.9](governance-framework.md)). The procedure for adding and reviewing risks is in
[9.16](procedures-and-registers.md#risk-assessment).

## Methodology

Likelihood (L) and impact (I) are scored from 1 to 5: 1 = very low, 2 = low,
3 = medium, 4 = high, 5 = very high. The risk level is L × I.

| Level | Range | Required treatment |
|---|---|---|
| Critical | 20–25 | Mitigate before continuing; the sponsor decides |
| High | 12–19 | Treatment plan with a date; monthly follow-up |
| Medium | 6–11 | Planned treatment; quarterly follow-up |
| Low | 1–5 | Accept or monitor |

Treatment options: **mitigate**, **transfer** (insurance or contract), **accept** (with
the owner's approval) or **avoid**.

```mermaid
quadrantChart
    title Risk map (likelihood vs impact)
    x-axis Low likelihood --> High likelihood
    y-axis Low impact --> High impact
    quadrant-1 High priority
    quadrant-2 Monitor impact
    quadrant-3 Accept or monitor
    quadrant-4 Reduce likelihood
    R-01: [0.75, 0.75]
    R-02: [0.55, 0.95]
    R-03: [0.75, 0.55]
    R-04: [0.55, 0.75]
    R-06: [0.55, 0.75]
    R-08: [0.55, 0.75]
    R-12: [0.75, 0.55]
    R-16: [0.55, 0.75]
    R-15: [0.35, 0.35]
```

## Register

Target dates refer to the weeks of the [implementation plan](implementation-plan.md).

| ID | Risk | Cause / impact | L | I | Level | Owner | Treatment | Status | Target |
|---|---|---|---|---|---|---|---|---|---|
| R-01 | Source-control credentials exposed and not revoked | An access token appears in a chat, a tool memory or the history; an attacker gains repository access | 4 | 4 | **16 High** | Sponsor | Revoke at the provider and on the remote; rotate; verify the tree and history with `scripts/verificar_secretos.py`; pre-commit hook blocks key files | Open | Before handover |
| R-02 | Loss of the host means loss of the platform and its backups | Backups kept on the same host | 3 | 5 | **15 High** | Operations | Configure `BACKUP_REMOTE` and `age` encryption; test restore with `scripts/restore_test.sh` | Open | Week 6 |
| R-03 | Changes reach production without an automated gate | No CI/CD by project decision | 4 | 3 | **12 High** | Development | Documented manual gate: lint, tests, budgets, dependency audit, production compose check and CAB approval; Git hooks | Partially mitigated | Week 3 |
| R-04 | Data leakage to the AI provider | Analysis context is sent to an external provider | 3 | 4 | **12 High** | AI officer | Context minimization, AI policy, contract / DPA, human review | Partially mitigated | Week 5 |
| R-05 | SECOP unavailability or format change | Dependence on `datos.gov.co` | 3 | 3 | 9 Medium | Product | Retries, monitoring of source responses, communication plan | Partially mitigated | Week 8 |
| R-06 | Single host without high availability | One server | 3 | 4 | **12 High** | Operations | Define SLA and RTO; evaluate replica or documented rebuild | Accepted with plan | Week 8 |
| R-07 | Secrets in `.env` without a vault | Accepted design decision | 3 | 3 | 9 Medium | Operations | `.env` mode 600 (checked by `check_env_produccion.py`), rotation, encrypted backup; evaluate Vault or SOPS | Accepted | Week 8 |
| R-08 | Privileged accounts without a second factor | TOTP available but opt-in | 3 | 4 | **12 High** | Security | Enroll mandatory TOTP for `admin` and `superadmin` (policy P-02) | Partially mitigated | Week 2 |
| R-09 | Incidents not detected in time | No alerting rules or notification channel for operations | 3 | 3 | 9 Medium | Operations | Alert catalog and notification channel | Open | Week 8 |
| R-10 | Object-storage image from a third-party mirror | MinIO image pulled from an external mirror | 3 | 3 | 9 Medium | Operations | Copy the image to an own registry and pin the digest; `check_env_produccion.py` requires `MINIO_IMAGE` and warns unless pinned by digest | Open | Week 6 |
| R-11 | Prompt injection in documents | Untrusted documents reach the model | 3 | 3 | 9 Medium | AI officer | Delimited untrusted data, no tools, schema validation, citation check, human review | Mitigated | Ongoing |
| R-12 | Dependence on a single person (bus factor) | Concentrated knowledge | 4 | 3 | **12 High** | Sponsor | Handover documentation, runbooks, cross reviews | Partially mitigated | Week 10 |
| R-13 | Retention and erasure of personal data not defined | ISO/IEC 27701 requirement | 3 | 3 | 9 Medium | DPO | Retention and anonymization policy; erasure procedure | Open | Week 8 |
| R-14 | AI output errors with commercial impact | The model hallucinates or misreads | 3 | 3 | 9 Medium | Product | Mandatory human review, confidence score, citations, warnings | Mitigated | Ongoing |
| R-15 | Recent documents missing from the official archive | Limitation of the data source | 2 | 2 | 4 Low | Product | Manual upload as fallback | Accepted | — |
| R-16 | Suspension of the default AI provider subscription | The default provider plan is described as "for individuals" and is consumed by a multi-user platform | 3 | 4 | **12 High** | Sponsor | Deterministic pre-filter and daily cap bound the number of calls; key only in `.env`; exit plan to a pay-as-you-go key or another allowlisted provider without code changes | Accepted | Quarterly review |

## Risk-to-control traceability

| Risk | Technical controls | Pages |
|---|---|---|
| R-01, R-07 | Secret scanner, pre-commit hook, `.env` permission check, rotation guidance | [9.4](secrets-and-cryptography.md) |
| R-02, R-06 | Backup and restore scripts, DR plan | [9.15](suppliers-and-continuity.md) |
| R-03 | Git hooks, `make lint`, `make test`, `make audit`, `make check-prod-compose` | [9.5](hardening.md), [9.16](procedures-and-registers.md) |
| R-04, R-11, R-14, R-16 | Context caps, untrusted-data prompt rules, schema and citation validation, quotas, review records | [9.8](ai-security.md), [9.14](ai-governance.md) |
| R-08 | TOTP implementation and MFA login | [9.2](authentication-and-sessions.md) |
| R-09 | Prometheus metrics and recording rules (alerting still missing) | [Operations](../10-operations/index.md) |
| R-10 | Pinned images, production `.env` validation | [9.5](hardening.md) |
| R-13 | Retention jobs for logs and tokens | [9.7](data-protection.md) |

## Supplier-related risks

| Supplier | Associated risk | Control |
|---|---|---|
| AI providers | Availability, cost, data handling | R-04, R-14, R-16; contract and monitoring |
| `datos.gov.co` / SECOP | Availability and data quality | R-05; monitoring and retries |
| Hosting | Loss of the host, physical access | R-02, R-06; contract, backups, DR |
| Container registries | Compromised supply | R-10; digest pinning and own registry |
| Source-code hosting | Unauthorized access | R-01; MFA, access review |

## Review rules

Every risk has an owner. The security committee reviews high and critical risks every
month; the steering committee reviews the full register every quarter and approves
acceptances. A closed risk moves to "Closed" with a date and evidence; it is never
deleted.
