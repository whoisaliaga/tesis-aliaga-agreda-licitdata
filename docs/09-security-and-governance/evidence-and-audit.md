# Evidence and audit cycle

## Evidence index

| Control area | Evidence | Where it lives |
| --- | --- | --- |
| Access control | Role matrix test, activity log, authentication events | `backend/tests/test_autorizacion_matriz.py`, the database tables |
| Cryptography | Envelope encryption of secrets, key derivation | `backend/src/licitdata/shared/secrets.py` |
| Logging and monitoring | Structured logs, Prometheus metrics, alert rules | `observability/` |
| Secure development | Test suites, static analysis, dependency scan, secret scan | `backend/tests`, `frontend/src/**/*.test.tsx`, the quality gates |
| Supplier management | Supplier register and due diligence records | This section, [suppliers and continuity](suppliers-and-continuity.md) |
| Incident management | Incident procedure, drills and post-mortems | [Incident response](incident-response.md), the incident register |
| Continuity | Backup schedule, restore rehearsal record | [Backup and restore](../10-operations/backup-and-restore.md) |
| AI governance | Prompt and output schema under version control, AI policy, impact assessment | [AI governance](ai-governance.md), the prompts module |
| Compliance | Statement of Applicability | [Statement of Applicability](statement-of-applicability.md) |

The index exists so that the answer to "show me the evidence" is a path, not a search.

## Internal audit checklist

| # | Question | Evidence expected | Result |
| --- | --- | --- | --- |
| 1 | Is the management-system scope defined and approved? | Scope statement with boundaries | |
| 2 | Do the registers exist and are they current? | Asset, risk, supplier and access registers | |
| 3 | Is every applicable control mapped to evidence? | Completed Statement of Applicability | |
| 4 | Were the procedures executed in the period? | Records per procedure | |
| 5 | Are risks treated, with an owner and a date? | Risk register with treatments | |
| 6 | Were incidents handled and reviewed? | Incident records and post-mortems | |
| 7 | Was the restore rehearsed? | Rehearsal record with its outcome | |
| 8 | Are access rights reviewed and minimal? | Access register and review minutes | |
| 9 | Are AI provider changes approved? | Approval records and the allowlist | |
| 10 | Are the improvement actions from the last review closed? | Improvement plan with status | |

## Audit cycle

| Activity | Frequency | Output |
| --- | --- | --- |
| Evidence refresh | Quarterly | Updated index |
| Internal audit | Twice a year | Findings list with severity |
| Management review | Twice a year | Decisions, resources and improvement plan |
| Corrective actions | Continuous | Closed findings with their evidence |
| Risk reassessment | Quarterly, and on any material change | Updated risk register |

## Management review template

| Item | Content |
| --- | --- |
| Changes since the last review | Scope, architecture, suppliers, incidents, risks |
| Performance against the KPIs | Each KPI with its value and trend |
| Findings | Audit and incident findings, with their status |
| Decisions | Accepted risks, resources, priorities |
| Actions | Owner and date per action |
| Next review | Date and the inputs expected |

## What makes an audit succeed

1. **Evidence is produced by operating, not by preparing.** The activity log, the metrics and the
   test reports exist because the platform runs that way.
2. **Controls point at paths.** Every claim names a file or a table, so a reviewer can verify it
   without interviewing anyone.
3. **Findings are dated and owned.** A finding without an owner does not close.

## Related sections

- [Statement of Applicability](statement-of-applicability.md) for the control-by-control mapping.
- [Governance framework](governance-framework.md) for the roles that run this cycle.
- [Quality](../08-quality/index.md) for the automated evidence the audit relies on.
