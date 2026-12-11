# 9.12 Policy Set

LicitData's management system rests on twelve policies. Each one states its purpose,
owner, minimum requirements, the technical controls that enforce it in this repository,
the evidence an auditor would ask for, and how exceptions are handled.

All policies share the same status: **alignment draft**, designed by Manuel Aliaga and
approved by the sponsor at the close of the design ([9.9](governance-framework.md)).
They are reviewed on the cycle shown below, or earlier when the scope, a critical
supplier or a legal requirement changes.

## Policy framework

| ID | Policy | Owner | Review | Technical support in the platform |
|---|---|---|---|---|
| P-01 | Acceptable use of assets | Operations | Annual | Organizational (no technical control) |
| P-02 | Access control and identity | Security | Annual | Implemented: roles, MFA, sessions, audit |
| P-03 | Change and release management | Development | Semiannual | Partial: Git hooks, `make` gates |
| P-04 | Incident response | Security | Annual | Organizational, supported by logs and audit |
| P-05 | Supplier management | Product | Annual | Organizational, supported by the provider allowlist |
| P-06 | AI governance | AI officer | Semiannual | Implemented: allowlist, prompt rules, validation, review |
| P-07 | Data classification and handling | DPO | Annual | Partial: retention jobs, minimization |
| P-08 | Cryptography | Security | Annual | Implemented: TLS, HKDF + Fernet, Argon2id |
| P-09 | Vulnerability and patch management | Security | Semiannual | Partial: `make audit` on demand |
| P-10 | Backup and continuity | Operations | Annual | Partial: backup and restore scripts |
| P-11 | Secure development | Development | Semiannual | Implemented: tests, static analysis, threat model |
| P-12 | Training and awareness | Security / human resources | Annual | Organizational |

## P-01 — Acceptable use of assets

**Purpose.** Define the correct use of LicitData's information assets.

**Scope.** Everyone with access to the platform, the server, the source repository or
the data.

**Requirements.**

- Assets are used only for the purposes of the service.
- Sharing credentials or using shared accounts is forbidden.
- Installing unauthorized software on the server is forbidden.
- Clear desk and clear screen; automatic workstation lock.
- Personal devices are not connected to the production network.

**Evidence.** Signed acknowledgment from each person with access; access inventory.

**Exceptions.** Approved by the security officer, with a compensating control and an
expiry date.

## P-02 — Access control and identity

**Purpose.** Ensure that each person accesses only what they need, with strong identity.

**Requirements.**

- Least privilege and segregation of duties (`analista`, `admin`, `superadmin`).
- TOTP second factor mandatory for `admin` and `superadmin`.
- Granting and removing access requires approval and a record.
- Quarterly access review with evidence.
- Immediate revocation at the end of a contract or on role change.
- Sessions use rotating refresh tokens and per-session revocation.

**Technical enforcement.** `Rol` and its management rules
(`modules/identidad/domain/models.py`); TOTP (`shared/totp.py`); session endpoints under
`/api/v1/auth/sesiones`; deactivation and role change revoke all sessions; authorization
matrix test. See [9.2](authentication-and-sessions.md) and [9.3](authorization-and-audit.md).

**Evidence.** Access matrix, identity events (`auth_eventos`), access review minutes.

**Exceptions.** Only with the security officer's approval and an expiry date.

## P-03 — Change and release management

**Purpose.** Prevent a change from reaching production without verification and approval.

**Requirements.**

- Mandatory manual gate: lint, tests, bundle budgets, dependency audit and validation of
  the production compose file.
- High-risk changes require security approval and a rollback plan.
- Every release has a version tag, release notes, a prior backup and a release record.
- There is no CI/CD by project decision: the manual gate is audited.

**Technical enforcement.** `make lint`, `make test`, `make budget`, `make audit`,
`make check-prod-compose`; `.githooks/pre-commit` (blocks key files, runs `ruff` and the
secret scanner) and `.githooks/pre-push` (runs the backend tests).

**Evidence.** Change register, commit and tag, approval record. Procedure in
[9.16](procedures-and-registers.md#change-and-release).

**Exceptions.** Emergency changes are documented afterwards, within 24 hours, with a
post-mortem.

## P-04 — Incident response

**Purpose.** Respond in an orderly way and preserve evidence.

**Requirements.**

- Severities P1–P4, roles and deadlines as defined in [9.13](incident-response.md).
- Every P1/P2 incident has a blameless post-mortem and actions with owners.
- Evidence is preserved before restarting or deleting anything.
- The DPO is notified when personal data is involved.

**Evidence.** Ticket, timeline, post-mortem, closed actions.

**Exceptions.** None.

## P-05 — Supplier management

**Purpose.** Control the risk of third parties that see or process data.

**Requirements.**

- Register and due diligence before contracting ([9.15](suppliers-and-continuity.md)).
- Clauses on security, confidentiality, availability and exit.
- Annual review of critical suppliers and their certifications.
- AI providers, hosting, external backup storage and container registries are critical.

**Technical enforcement.** AI providers are restricted to an allowlist in code
(`modules/configuracion_ia/domain/politica.py`); document downloads are restricted to
allowlisted hosts.

**Evidence.** Supplier register, contract / DPA, review record.

**Exceptions.** None for critical suppliers.

## P-06 — AI governance

**Purpose.** Use AI responsibly, under supervision and with traceability.

**Requirements.**

- Intended use and limits as defined in [9.14](ai-governance.md).
- Only allowlisted models and approved providers.
- Mandatory human review of every report before a commercial decision.
- Minimize the context sent to the provider.
- Untrusted data delimited; no tools and no execution.

**Technical enforcement.** Provider and model allowlist; untrusted-data system prompts
(`modules/ia/application/prompts.py`); schema and citation validation
(`modules/ia/application/validacion.py`); context caps; review records in
`analisis_revisiones`; per-user quota. See [9.8](ai-security.md).

**Evidence.** AI integration decision record, prompt version per analysis, impact
assessments, AI metrics.

**Exceptions.** Only with an impact assessment and the AI officer's approval.

## P-07 — Data classification and handling

**Purpose.** Protect data according to its sensitivity and meet privacy requirements.

**Requirements.**

- Classification: public, internal, confidential, personal.
- Personal data has a defined legal basis, retention and erasure.
- Copying production data into test environments is forbidden.
- Documents and extracted text are treated as untrusted.

**Technical enforcement.** Retention jobs for identity events, activity log and tokens;
process retention; synthetic test data. See [9.7](data-protection.md).

**Evidence.** Data classification, data inventory, record of processing activities.

**Exceptions.** Approved by the DPO.

## P-08 — Cryptography

**Purpose.** Protect information in transit and at rest.

**Requirements.**

- TLS 1.2 or 1.3 in transit; no obsolete protocols.
- Secrets encrypted at rest (HKDF + Fernet).
- Passwords hashed with Argon2id.
- Documented secret rotation.

**Technical enforcement.** nginx TLS configuration in `docker-compose.prod.yml`;
`shared/secrets.py`; `modules/identidad/infrastructure/hasher.py`; startup validation of
secret length and defaults. See [9.4](secrets-and-cryptography.md).

**Evidence.** nginx configuration, source files above, credential inventory.

**Exceptions.** None.

## P-09 — Vulnerability and patch management

**Purpose.** Reduce exposure to known vulnerabilities.

**Requirements.**

- Dependency audit on every release (`make audit`).
- Remediation deadlines: critical 7 days, high 30 days, medium 90 days.
- Review advisories of the AI providers and of base images.
- Record each patch and its verification.

**Evidence.** Audit report, patch tickets.

**Exceptions.** Approved by the security officer with an accepted risk and a date.

## P-10 — Backup and continuity

**Purpose.** Recover the service and the data after a loss.

**Requirements.**

- Daily backup of PostgreSQL and MinIO, encrypted and with an off-host copy.
- Restore tested at least quarterly in an isolated environment.
- RTO and RPO defined and approved ([9.15](suppliers-and-continuity.md)).
- Every backup and every restore test is recorded.

**Technical enforcement.** `scripts/backup.sh` (`BACKUP_CIFRADO`, `BACKUP_AGE_RECIPIENT`,
`BACKUP_REMOTE`), `scripts/restore_test.sh`, `scripts/instalar_cron_backup.sh`.

**Evidence.** Backup logs, restore test records.

**Exceptions.** None for the off-host backup once the service is in production.

## P-11 — Secure development

**Purpose.** Build security into the software life cycle.

**Requirements.**

- Code review and a decision record for architectural decisions.
- Static analysis, unit and integration tests.
- Authorization matrix and HTTP hardening tests.
- Threat model updated for every new provider, role or attack surface.

**Technical enforcement.** `make lint` (`ruff`, `mypy`, TypeScript, ESLint), `make test`,
security regression tests listed in [9.1](security-overview.md#security-verification-in-the-test-suite),
[threat model](threat-model.md) review triggers.

**Evidence.** Lint and test output, decision records, threat model.

**Exceptions.** None.

## P-12 — Training and awareness

**Purpose.** Ensure that the team recognizes risks and acts correctly.

**Requirements.**

- Security and privacy induction for every team member before production access.
- Annual training on phishing, secret handling and responsible use of AI.
- Attendance and assessment records.

**Evidence.** Training plan, attendance list, results. Procedure in
[9.16](procedures-and-registers.md#training).

**Exceptions.** None.

## Exceptions process

Every exception to a policy is recorded with an owner, a justification, a compensating
control and an expiry date. The security officer approves it and the security committee
reports on it. An expired exception is either renewed through the same process or
closed.
