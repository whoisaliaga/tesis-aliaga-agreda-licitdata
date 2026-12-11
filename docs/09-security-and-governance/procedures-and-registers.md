# Procedures and registers

## Operating procedures

| ID | Procedure | Trigger | Owner |
| --- | --- | --- | --- |
| PR-01 | Access provisioning and removal | A person joins, changes role or leaves | Platform administrator |
| PR-02 | Change management | Any change to code, configuration or data model | Development lead |
| PR-03 | Backup and restore | Daily schedule and before every migration | Operations |
| PR-04 | Incident handling | Any incident from low to critical | Incident owner |
| PR-05 | Vulnerability and dependency management | Weekly scan, or a published advisory | Development lead |
| PR-06 | AI provider change | A new provider, model or key | AI owner with the platform administrator |
| PR-07 | Evidence collection and management review | Quarterly, and before an audit | Governance owner |

Each procedure states its trigger, its steps, its records and how completion is verified. The
detailed steps live where the work happens: PR-01 and PR-06 in the administration screens, PR-03 in
[backup and restore](../10-operations/backup-and-restore.md), PR-04 in
[incident response](incident-response.md), PR-05 in the
[quality gates](../08-quality/quality-gates.md).

## PR-01 Access provisioning and removal

1. The requester states the role and the reason.
2. The administrator creates the account with the minimum role that allows the work.
3. The account is confirmed with MFA where the role can change data or configuration.
4. On leaving or on a role change, the account is deactivated and its sessions are revoked.
5. The activity log is the record of the change.

## PR-02 Change management

1. A change starts as an issue with its objective and its acceptance criteria.
2. The change is made on a branch, with tests and documentation alongside the behaviour.
3. The full check set runs before review: backend and frontend suites, static analysis, the contract
   check and the docs check.
4. The review covers behaviour, risk and the operational impact.
5. Deployment follows [the promotion procedure](../10-operations/deployment.md), and the release
   record captures the version and the smoke-test result.

## PR-05 Vulnerability and dependency management

1. Dependency versions are pinned; base images are pinned by digest.
2. The audit target scans backend and frontend dependencies.
3. A critical advisory is handled as a high-severity incident; the fix follows the change procedure.
4. The outcome is recorded with the advisory identifier and the version that resolves it.

## Registers

| Register | Contents | Updated |
| --- | --- | --- |
| Asset register | Services, data stores, repositories, external dependencies | On every architectural change |
| Risk register | Risks with owner, score, treatment and status | Quarterly, and on any material change |
| Supplier register | Suppliers, criticality and due diligence | On every supplier change |
| Incident register | Incidents with severity, timeline, cause and actions | On every incident |
| Evidence index | Control, evidence, location, owner | Before each audit |
| Access register | Accounts, roles and the reason for the access | On every access change |

## Records and retention

| Record | Retention | Where |
| --- | --- | --- |
| Activity log | 180 days (configurable) | Database, administration screen |
| Authentication events | 365 days (configurable) | Database, administration screen |
| Release records | Life of the project | Repository |
| Incident records | Three years | Governance repository |
| Risk and supplier registers | Life of the project, with history | Governance repository |

## Related sections

- [Policies](policies.md) for the rules these procedures implement.
- [Evidence and audit cycle](evidence-and-audit.md) for how the registers are audited.
