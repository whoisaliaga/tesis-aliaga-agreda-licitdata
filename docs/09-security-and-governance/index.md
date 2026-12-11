# 9. Security and Governance

This section describes how LicitData protects its users, its data and its AI component,
and how the platform is governed against the ISO/IEC management-system standards for
information security (ISO/IEC 27001:2022) and artificial intelligence (ISO/IEC 42001:2023).

LicitData is a thesis project developed by Manuel Aliaga and Oscar Agreda at the
Pontificia Universidad Católica del Perú (PUCP), Peru.

The section has two halves:

- **Security** (pages 9.1 to 9.8) explains the technical controls that exist in the
  code and the deployment configuration of this repository. Every control cites the
  file that implements it, so that a reader can verify it.
- **Governance** (pages 9.9 to 9.18) is the management system built around those
  controls: scope, roles, risks, the Statement of Applicability for the 93 Annex A
  controls of ISO/IEC 27001:2022, policies, procedures, incident response, AI
  governance, supplier management, continuity and the audit cycle.

## Why this section matters for the thesis

LicitData processes public procurement data from the Colombian SECOP II system,
enriches it with documents downloaded from official portals and asks an external
large language model (LLM) for a commercial recommendation. That combination creates
three distinct security problems that the thesis can study:

1. **A classic web application problem.** Accounts, sessions, roles, secrets, file
   uploads and exports must be protected as in any multi-user business application.
2. **An untrusted-content problem.** Procurement documents are written by third
   parties and are fed both to parsers (PDF, ZIP, XLSX, OCR) and to an LLM. They must be
   treated as hostile input in both paths.
3. **An AI accountability problem.** A model output can influence a commercial decision.
   The platform must make that output traceable, bounded in cost, reviewable by a human
   and clearly labeled as machine-generated.

The design answers each problem with layered, verifiable controls, and the governance
package frames those controls in the vocabulary that auditors and standards use.

## Design principles

| Principle | How it shows up in the code |
|---|---|
| Fail closed | Unknown `ENVIRONMENT` values enable production checks (`backend/src/licitdata/shared/config.py`); login, MFA and reset rate limiters block when Redis is configured but unreachable (`shared/ratelimit.py`); the AI cost quota rejects requests it cannot enforce. |
| Defense in depth | Authorization is enforced in the API and verified by an endpoint × role matrix test; nginx, the API and the container runtime each add their own restrictions. |
| Least privilege | Three application roles; a non-superuser database role; a bucket-scoped object-storage account; containers with dropped capabilities and read-only root filesystems. |
| Untrusted input by default | Documents are delimited as untrusted data in prompts; downloads are restricted by scheme, host allowlist, redirect count and size; ZIP extraction has entry, size and depth limits. |
| Human in the loop | AI recommendations are stored with model, prompt version and warnings and carry an explicit human review record. |
| Evidence over assertion | Each governance control points to a file, a test or a script in this repository. |

## Contents

### Security

| Page | Content |
|---|---|
| [9.1 Security overview](security-overview.md) | Security architecture, control layers, trust boundaries and known limitations |
| [9.2 Authentication and sessions](authentication-and-sessions.md) | Passwords, JWT access tokens, rotating refresh tokens, TOTP second factor, recovery and rate limiting |
| [9.3 Authorization and audit trail](authorization-and-audit.md) | Roles, management rules, the authorization matrix test, authentication events and activity log |
| [9.4 Secrets and cryptography](secrets-and-cryptography.md) | Key derivation, encryption at rest, configuration validation, TLS and secret handling |
| [9.5 Application and infrastructure hardening](hardening.md) | Input and output protections, HTTP headers, container and network hardening, supply chain |
| [9.6 Threat model](threat-model.md) | Assets, actors, trust boundaries, STRIDE analysis, AI-specific threats and residual risks |
| [9.7 Data protection and privacy](data-protection.md) | Data sources, personal data, classification, retention, deletion and logging rules |
| [9.8 AI security](ai-security.md) | Provider allowlist, API key model, prompt-injection defenses, output validation and cost controls |

### Governance (ISO/IEC 27001 and ISO/IEC 42001 alignment)

| Page | Content |
|---|---|
| [9.9 Governance framework](governance-framework.md) | Alignment mode, scope, reference standards, ISO/IEC 38500 principles, roles, RACI, decision rights and committees |
| [9.10 Risk register](risk-register.md) | Methodology, scoring, the current risk register and supplier risks |
| [9.11 Statement of Applicability](statement-of-applicability.md) | All 93 ISO/IEC 27001:2022 Annex A controls and mappings to ISO/IEC 42001, 20000-1 and 22301 |
| [9.12 Policy set](policies.md) | The twelve policies P-01 to P-12 and the exception process |
| [9.13 Incident response](incident-response.md) | Severities, roles, workflow, evidence, AI incidents and post-mortems |
| [9.14 AI governance (ISO/IEC 42001)](ai-governance.md) | Intended use, prohibited uses, principles, impact assessment, life cycle and monitoring |
| [9.15 Suppliers and continuity](suppliers-and-continuity.md) | Supplier register, due diligence, business impact analysis, RTO/RPO and disaster recovery |
| [9.16 Procedures and registers](procedures-and-registers.md) | Seven operating procedures and five living registers |
| [9.17 Implementation plan](implementation-plan.md) | Twelve-week rollout, tasks, KPIs, effort and the path to a future certification |
| [9.18 Evidence and audit cycle](evidence-and-audit.md) | Evidence index, internal audit checklist and management review template |

## Related sections

- [Architecture](../03-architecture/index.md) describes the containers and modules that
  these controls protect.
- [Design decisions](../04-design-decisions/index.md) records the architectural decisions
  behind the AI integration, the key model and the deployment topology.
- [Data](../06-data/index.md) documents the database schema, including the identity,
  audit and AI configuration tables referenced here.
- [Quality](../08-quality/index.md) describes the test suite, including the security
  regression tests cited on these pages.
- [Operations](../10-operations/index.md) contains the deployment, backup, restore and
  observability procedures that the continuity controls rely on.

## Status of the governance package

The governance documents are an **alignment design**, not a certification. They define
the management system, the policies and the evidence an auditor would review, and they
leave the platform ready for a future audit. Formal approvals, named holders for most
roles, signed records and the living evidence (minutes, tickets, restore reports) are
produced when the system is operated; they are not part of the repository.
