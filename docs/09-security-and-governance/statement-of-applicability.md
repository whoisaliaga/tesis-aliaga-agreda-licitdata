# 9.11 Statement of Applicability

The Statement of Applicability (SoA) is the central document of an ISO/IEC 27001 ISMS.
It lists every control of Annex A, states whether it applies, and justifies the decision
with evidence. This SoA covers the scope defined in the
[governance framework](governance-framework.md): design, development, operation and
support of the LicitData platform.

## Method

All 93 controls of ISO/IEC 27001:2022 Annex A are evaluated. The "Applies" column takes
one of three values:

| Value | Meaning |
|---|---|
| **Yes** | The control is implemented by the project itself |
| **Shared** | The control is executed by the hosting provider, the deploying organization or another third party and is verified contractually |
| **No** | The control is excluded, with a justification |

Evidence references point to files in this repository or to pages of this section. The
full evidence catalog, including living evidence kept outside the repository, is in
[9.18](evidence-and-audit.md).

## Summary

| Theme | Controls | Yes | Shared | No |
|---|---|---|---|---|
| A.5 Organizational | 37 | 36 | 1 | 0 |
| A.6 People | 8 | 4 | 4 | 0 |
| A.7 Physical | 14 | 3 | 11 | 0 |
| A.8 Technological | 34 | 30 | 1 | 3 |
| **Total** | **93** | **73** | **17** | **3** |

```mermaid
pie showData
    title Annex A applicability (93 controls)
    "Yes" : 73
    "Shared" : 17
    "No" : 3
```

## A.5 Organizational controls (37)

| ID | Control | Applies | Justification / evidence |
|---|---|---|---|
| 5.1 | Policies for information security | Yes | [Security overview](security-overview.md), [policy set](policies.md) |
| 5.2 | Information security roles and responsibilities | Yes | [Governance framework](governance-framework.md): roles, RACI |
| 5.3 | Segregation of duties | Yes | `analista` / `admin` / `superadmin` roles (`modules/identidad/domain/models.py`); separate database and object-storage accounts (`scripts/init_db_role.sql`, `scripts/minio_service_account.sh`) |
| 5.4 | Management responsibilities | Yes | Governance framework, steering committee |
| 5.5 | Contact with authorities | Yes | [Incident response](incident-response.md): regulatory notification |
| 5.6 | Contact with special interest groups | Yes | [Supplier register](suppliers-and-continuity.md), dependency advisories |
| 5.7 | Threat intelligence | Yes | `make audit`, dependency and image advisories |
| 5.8 | Information security in project management | Yes | Architecture decision records ([Design decisions](../04-design-decisions/index.md)), change review |
| 5.9 | Inventory of information and other associated assets | Yes | [Architecture](../03-architecture/index.md), [threat model assets](threat-model.md#assets), compose service list |
| 5.10 | Acceptable use of information and other associated assets | Yes | Policy P-01 |
| 5.11 | Return of assets | Yes | Access revocation at offboarding (procedure in [9.16](procedures-and-registers.md#access-review)) |
| 5.12 | Classification of information | Yes | [Data protection](data-protection.md#data-classification) |
| 5.13 | Labelling of information | Yes | Classification applied to data and documents; AI output labeled as AI-generated |
| 5.14 | Information transfer | Yes | TLS, CORS allowlist, document download allowlist ([9.5](hardening.md)) |
| 5.15 | Access control | Yes | Role-based access control, authorization matrix test, TOTP ([9.3](authorization-and-audit.md)) |
| 5.16 | Identity management | Yes | `identidad` module: users, sessions, administration |
| 5.17 | Authentication information | Yes | Argon2id, password policy, TOTP ([9.2](authentication-and-sessions.md)) |
| 5.18 | Access rights | Yes | Quarterly access review procedure |
| 5.19 | Information security in supplier relationships | Yes | [Suppliers and continuity](suppliers-and-continuity.md) |
| 5.20 | Addressing information security within supplier agreements | Yes | Contracts and DPAs (to be completed per supplier) |
| 5.21 | Managing information security in the ICT supply chain | Yes | Image digests, lock files, own registry for the object-storage image (R-10) |
| 5.22 | Monitoring, review and change management of supplier services | Yes | Supplier review cadence |
| 5.23 | Information security for use of cloud services | Shared | Hosting and external storage; contract |
| 5.24 | Information security incident management planning and preparation | Yes | [Incident response](incident-response.md) |
| 5.25 | Assessment and decision on information security events | Yes | Severities P1–P4 |
| 5.26 | Response to information security incidents | Yes | Response workflow |
| 5.27 | Learning from information security incidents | Yes | Mandatory blameless post-mortem for P1/P2 |
| 5.28 | Collection of evidence | Yes | Log and evidence preservation rules |
| 5.29 | Information security during disruption | Yes | Continuity strategies |
| 5.30 | ICT readiness for business continuity | Yes | BIA, RTO/RPO, DR plan |
| 5.31 | Legal, statutory, regulatory and contractual requirements | Yes | Legal and contractual register (to be maintained by the DPO) |
| 5.32 | Intellectual property rights | Yes | `LICENSE`, dependency licenses through lock files |
| 5.33 | Protection of records | Yes | Retention rules and backups |
| 5.34 | Privacy and protection of PII | Yes | [Data protection](data-protection.md), ISO/IEC 27701 alignment |
| 5.35 | Independent review of information security | Yes | Annual internal audit ([9.18](evidence-and-audit.md)) |
| 5.36 | Compliance with policies, rules and standards | Yes | Internal audit, KPIs |
| 5.37 | Documented operating procedures | Yes | [Operations](../10-operations/index.md) runbooks |

## A.6 People controls (8)

| ID | Control | Applies | Justification / evidence |
|---|---|---|---|
| 6.1 | Screening | Shared | Human resources of the deploying organization; confidentiality clauses |
| 6.2 | Terms and conditions of employment | Shared | Human resources of the deploying organization |
| 6.3 | Information security awareness, education and training | Yes | Policy P-12, training procedure |
| 6.4 | Disciplinary process | Shared | Human resources of the deploying organization |
| 6.5 | Responsibilities after termination or change of employment | Yes | Access revocation; deactivation revokes all sessions |
| 6.6 | Confidentiality or non-disclosure agreements | Shared | Human resources / contracts |
| 6.7 | Remote working | Yes | Administrative access through VPN/SSH with MFA |
| 6.8 | Information security event reporting | Yes | Reporting channel in the incident response plan; `SECURITY.md` |

## A.7 Physical controls (14)

| ID | Control | Applies | Justification / evidence |
|---|---|---|---|
| 7.1 | Physical security perimeters | Shared | Hosting / cloud; contract and certifications |
| 7.2 | Physical entry | Shared | Hosting |
| 7.3 | Securing offices, rooms and facilities | Shared | Hosting |
| 7.4 | Physical security monitoring | Shared | Hosting |
| 7.5 | Protecting against physical and environmental threats | Shared | Hosting |
| 7.6 | Working in secure areas | Shared | Hosting |
| 7.7 | Clear desk and clear screen | Yes | Policy P-01 |
| 7.8 | Equipment siting and protection | Shared | Hosting / workstations |
| 7.9 | Security of assets off-premises | Yes | Disk encryption, VPN, MFA on workstations |
| 7.10 | Storage media | Yes | Backup encryption with `age` (`scripts/backup.sh`) |
| 7.11 | Supporting utilities | Shared | Hosting |
| 7.12 | Cabling security | Shared | Hosting |
| 7.13 | Equipment maintenance | Shared | Hosting |
| 7.14 | Secure disposal or re-use of equipment | Shared | Hosting / human resources |

## A.8 Technological controls (34)

| ID | Control | Applies | Justification / evidence |
|---|---|---|---|
| 8.1 | User endpoint devices | Yes | MFA, VPN access, session management and revocation |
| 8.2 | Privileged access rights | Yes | `superadmin` restrictions, MFA, access review |
| 8.3 | Information access restriction | Yes | Role-based access control, `test_matriz_autorizacion.py` |
| 8.4 | Access to source code | Yes | Repository permissions with MFA |
| 8.5 | Secure authentication | Yes | Argon2id, JWT, rotating refresh tokens, TOTP (`shared/security.py`, `shared/totp.py`) |
| 8.6 | Capacity management | Yes | Container memory/CPU/PID limits, metrics, performance budgets |
| 8.7 | Protection against malware | Shared | Hosting; upload type and size validation, parser limits |
| 8.8 | Management of technical vulnerabilities | Yes | `make audit`, patch deadlines in P-09 |
| 8.9 | Configuration management | Yes | Compose files, `.env` validation (`shared/config.py`, `scripts/check_env_produccion.py`) |
| 8.10 | Information deletion | Yes | Retention jobs; personal-data erasure to be defined (R-13) |
| 8.11 | Data masking | Yes | AI key mask; log redaction (`shared/logging.py`) |
| 8.12 | Data leakage prevention | Yes | CORS, download allowlist, log redaction, context minimization |
| 8.13 | Information backup | Yes | `scripts/backup.sh`, `scripts/restore_test.sh` |
| 8.14 | Redundancy of information processing facilities | No | Single host; accepted as R-06 |
| 8.15 | Logging | Yes | JSON logs, identity events, activity log, retention |
| 8.16 | Monitoring activities | Yes | Prometheus, Grafana, Loki; queue and AI metrics |
| 8.17 | Clock synchronization | Yes | Host NTP inherited by containers |
| 8.18 | Use of privileged utility programs | Yes | Least privilege; no shell in the backend image; dropped capabilities |
| 8.19 | Installation of software on operational systems | Yes | Images pinned by digest; read-only root filesystems |
| 8.20 | Networks security | Yes | `front` / `back` / `obs` segmentation |
| 8.21 | Security of network services | Yes | TLS, nginx hardening, download allowlist |
| 8.22 | Segregation of networks | Yes | `back` network internal in production |
| 8.23 | Web filtering | No | The server does not browse the web; outbound requests are limited to known APIs and allowlisted hosts |
| 8.24 | Use of cryptography | Yes | TLS 1.2/1.3, HKDF + Fernet, Argon2id ([9.4](secrets-and-cryptography.md)) |
| 8.25 | Secure development life cycle | Yes | Decision records, review, tests, static analysis |
| 8.26 | Application security requirements | Yes | [Threat model](threat-model.md), authorization matrix |
| 8.27 | Secure system architecture and engineering principles | Yes | Modular monolith with layered modules, least privilege ([Architecture](../03-architecture/index.md)) |
| 8.28 | Secure coding | Yes | `ruff`, `mypy`, review, SQL injection regression tests |
| 8.29 | Security testing in development and acceptance | Yes | `test_matriz_autorizacion.py`, `test_endurecimiento_http.py`, `test_documentos_descarga_segura.py`; external penetration test pending |
| 8.30 | Outsourced development | No | Development is carried out by the project team |
| 8.31 | Separation of development, test and production environments | Yes | Development, test and production compose files and overlays |
| 8.32 | Change management | Yes | Change and release procedure, change register, CAB |
| 8.33 | Test information | Yes | Synthetic test data (`backend/tests/fakes/`, `backend/scripts/qa_seed.py`); no production data in tests |
| 8.34 | Protection of information systems during audit testing | Yes | Isolated environment for audit tests (`scripts/restore_test.sh` uses an ephemeral database) |

## ISO/IEC 42001:2023 (AIMS) — mapping by Annex A area

| Annex A area | Status | Evidence / action |
|---|---|---|
| A.2 Policies related to AI | Partial | [AI security](ai-security.md), [AI governance](ai-governance.md), policy P-06; formal approval pending |
| A.3 Internal organization | Partial | AI officer role defined in the charter; holder to be named |
| A.4 Resources for AI systems | Yes | Model allowlist, encrypted keys, infrastructure, metrics |
| A.5 Assessing impacts of AI systems | Partial | Threat model; impact assessment template exists, first assessment pending |
| A.6 AI system life cycle | Partial | Versioned prompts (`VERSION_PROMPT`, `VERSION_SCREENING`), allowlist in code; change procedure applies |
| A.7 Data for AI systems | Yes | Context minimization and caps, data classification |
| A.8 Information for interested parties | Partial | AI output labeled with confidence; human review panel; formal user notice pending |
| A.9 Use of AI systems | Yes | Human review records, schema validation, cost quotas |
| A.10 Third-party and customer relationships | Partial | AI providers in the supplier register; DPAs pending |

## ISO/IEC 20000-1:2018 — mapping by clause

| Clause | Status | Evidence / action |
|---|---|---|
| 4 Context of the service management system | Partial | Charter and scope |
| 5 Leadership | Partial | Sponsor and product owner roles |
| 6 Planning | Partial | [Implementation plan](implementation-plan.md) |
| 7 Support of the SMS | Yes | Budget, competence, communication, documentation |
| 8 Operation of the SMS | Yes | Runbooks, observability, backups |
| 9 Performance evaluation | Partial | KPIs defined; formal SLA missing |
| 10 Improvement | Partial | Defect handling, management review |

## ISO 22301:2019 — mapping by clause

| Clause | Status | Evidence / action |
|---|---|---|
| 4 Context of the organization | Partial | Business impact analysis proposed ([9.15](suppliers-and-continuity.md)), approval pending |
| 5 Leadership | Partial | Charter |
| 6 Planning | Partial | Risk register |
| 7 Support | Partial | Documentation and communication |
| 8 Operation | Partial | Backup and restore; formal continuity plan pending |
| 9 Performance evaluation | No | Continuity exercises pending |
| 10 Improvement | No | Post-mortems and actions pending |

## Exclusions and justification

- **8.14 Redundancy.** The deployment is a single host; the risk is accepted as R-06 with
  RTO/RPO defined in [9.15](suppliers-and-continuity.md).
- **8.23 Web filtering.** The server does not browse the web; it calls a fixed set of APIs
  and allowlisted document hosts.
- **8.30 Outsourced development.** Development is carried out by the project team.
- **Physical controls (A.7).** Executed by the hosting provider; verified through
  contracts and certifications and reviewed during supplier due diligence.

## Status

This SoA is an alignment draft that requires the sponsor's approval at the close of the
design. It is not used as certification evidence because this phase does not pursue
certification.
