# 9.13 Incident Response

This plan applies to security, availability, data and AI incidents affecting LicitData.
Its goal is to detect, contain, eradicate, recover from and learn from incidents with a
known sequence, clear responsibilities and preserved evidence. It implements policy
[P-04](policies.md) and ISO/IEC 27001 controls 5.24–5.28.

## Roles

| Role | Responsibility |
|---|---|
| Incident commander | Leads the response, declares severity, owns communication |
| Operations | Technical diagnosis, containment, recovery |
| Security | Impact assessment, evidence, regulatory notification |
| Product | Business impact, communication with the platform's users and the deploying organization |
| AI officer | AI incidents (prompt injection, wrong output, provider behavior) |
| DPO | Incidents involving personal data and legal notification |
| Communications | Internal and external messages |

The commander is the on-call person; without an on-call rotation, the operations lead
takes the role until delegating it.

## Severities and deadlines

| Severity | Criteria | Response | Communication | Post-mortem |
|---|---|---|---|---|
| **P1** | Platform down, data breach, data loss, compromised privileged access | Immediate, 24×7 | Deploying organization within 1 h; steering committee within 2 h | Mandatory within 5 days |
| **P2** | Severe degradation, AI unavailable, analyses blocked, failed backup | Within 1 business hour | Deploying organization within 4 h | Mandatory within 10 days |
| **P3** | Secondary function affected, error with a workaround | Within 1 business day | According to impact | Recommended |
| **P4** | Question, improvement request, minor incident | Within 3 business days | Not required | No |

Targets: mean time to acknowledge (MTTA) below 15 minutes for P1 and below 1 hour for P2;
mean time to recover (MTTR) below 4 hours for P1 and below 1 day for P2.

## Workflow

```mermaid
flowchart LR
    D[1 Detect and report] --> C[2 Classify<br/>severity + ticket]
    C --> K[3 Contain<br/>isolate, preserve evidence]
    K --> E[4 Eradicate<br/>fix cause, rotate credentials]
    E --> R[5 Recover<br/>restore, health checks, smoke test]
    R --> M[6 Communicate]
    M --> L[7 Close and learn<br/>post-mortem, actions]
    L -.-> RR[Update risk register<br/>and threat model]
```

1. **Detect and report.** Anyone reports to the defined channel (email, ticket or on-call
   chat). Good-faith reports are never punished. External researchers follow
   `SECURITY.md`.
2. **Classify.** The commander assigns a severity and opens a ticket with the time.
3. **Contain.** Isolate the affected service or account. Preserve evidence before
   restarting or deleting anything.
4. **Eradicate.** Fix the cause; rotate credentials if anything was exposed
   ([9.4](secrets-and-cryptography.md#rotation-guidance)).
5. **Recover.** Restore the service and validate it with health checks and a smoke test.
6. **Communicate.** Use agreed messages; do not speculate and do not expose data.
7. **Close and learn.** Blameless post-mortem, actions with owner and date.

## Platform capabilities that support the response

| Need | Capability in LicitData |
|---|---|
| Contain a compromised account | Deactivate the user (revokes all sessions immediately); an administrator or the user can close sessions individually |
| Contain a stolen refresh token | Reuse detection revokes all sessions of the user automatically and records `refresh_reuse` |
| Contain a leaked AI key | Remove it from `.env` or delete it in the AI configuration page; revoke it at the provider |
| Contain a compromised signing or encryption secret | Rotate `JWT_SECRET` / `SECRETS_KEY` (forces re-login; stored keys must be re-entered) |
| Stop AI usage | Disable vigilance (`VIGILANCIA_ENABLED=false`); remove provider keys so analyses end in `sin_ia` with inputs preserved |
| Reconstruct what happened | `auth_eventos` (identity events with IP and user agent), `actividad` (business actions), JSON logs in Loki with correlation ids for unhandled errors, Prometheus metrics |
| Recover data | `scripts/backup.sh` / restore procedure; `scripts/restore_test.sh` to validate a backup first |

## Evidence

- API, nginx, audit and container logs for the period.
- Identity events and activity log entries.
- State snapshots (`docker compose ps`, metrics, dashboards).
- Chain of custody: who accessed what, when, and what was modified.
- Nothing is deleted until the commander authorizes it.

Note that identity events are kept for 365 days and the activity log for 180 days by
default ([9.3](authorization-and-audit.md#retention)); evidence for an incident must be
exported before those windows expire.

## AI incidents

An AI event is handled as a security incident when:

- prompt injection is suspected and has an observable effect,
- AI output led to a wrong commercial decision,
- sensitive data was sent to the provider,
- the provider changed the model or its behavior without notice,
- there is anomalous cost or quota abuse.

The AI officer leads, with security and product. The record includes the prompt version,
the model, the analysis id and the stored output and warnings, all of which the platform
keeps with every analysis ([9.8](ai-security.md#output-validation)).

## Regulatory notification

If personal data is compromised, the DPO assesses notification to the authority and to
the data subjects according to applicable law and contractual deadlines. The decision and
its rationale are documented.

## Communication

- **Internal:** steering committee and affected team.
- **Deploying organization:** according to agreement and severity.
- **Public:** only with approval of the sponsor and communications.
- **Template:** what happened, impact, actions taken, next update, contact.

## Post-mortem

Minimum content (template in [9.16](procedures-and-registers.md#incident-post-mortem)):

- Summary and severity.
- Timeline with times.
- Impact (users, data, business).
- Root cause.
- What worked and what did not.
- Corrective actions with owner, date and status.
- Whether the risk register or the threat model must be updated.

## Testing the plan

At least one tabletop exercise per year and one restore test per quarter. Results are
recorded and actions are taken to the security committee.
