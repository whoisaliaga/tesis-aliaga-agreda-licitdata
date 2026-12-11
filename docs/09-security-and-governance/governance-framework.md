# 9.9 Governance Framework

This page is the governance charter of LicitData. It defines how decisions about the
platform are made, who is accountable for each one, and how the platform demonstrates
that its technology is aligned with its purpose, controls its risks and meets applicable
requirements. It applies the **Evaluate–Direct–Monitor (EDM)** model of
ISO/IEC 38500:2015.

## Mode and scope

| Decision | Value |
|---|---|
| Mode | **Alignment**, not certification |
| Scope | The LicitData platform only |
| ISMS design owner | Manuel Aliaga |
| Approval | Formal approval by the sponsor at the close of the design, not at the start |
| Allocated hours | To be defined by the sponsor |

**In scope:**

- The LicitData application: backend, frontend, database and object storage.
- The stack infrastructure: containers, networks, observability and backups.
- Public procurement data, documents and user metadata.
- The AI component: prompts, provider integration, present analysis and automated
  vigilance.
- Operation and support of the platform.

**Out of scope (governed as suppliers or as the deploying organization's own systems):**

- Corporate systems of the organization that deploys LicitData (email, corporate
  identity, ERP).
- The network and infrastructure of that organization.
- External providers: hosting, AI providers, SECOP / `datos.gov.co`, container
  registries, external backup storage, the source-code hosting service and Telegram.

Certification is out of scope in this phase. The package leaves the platform **aligned
and ready** for a future audit should the sponsor decide to pursue one (see
[9.17](implementation-plan.md#future-certification)).

## Reference standards

| Standard | Role in this project | Certifiable |
|---|---|---|
| ISO/IEC 38500:2015 | IT governance principles and the Evaluate–Direct–Monitor cycle | No |
| ISO/IEC 27001:2022 | Information security management system (ISMS) | Yes |
| ISO/IEC 27002:2022 | Guidance for the 93 Annex A controls | No |
| ISO/IEC 42001:2023 | Artificial intelligence management system (AIMS) | Yes |
| ISO/IEC 20000-1:2018 | IT service management | Yes |
| ISO 22301:2019 | Business continuity management | Yes |
| ISO/IEC 27701:2019 | Privacy information management (extension of 27001) | Yes (as extension) |
| ISO/IEC 25010 | Software product quality model | No |
| ISO/IEC 29119 | Software testing | No |

The two management-system standards at the center of this section are ISO/IEC 27001
(security) and ISO/IEC 42001 (AI). The others are mapped where they add value: 20000-1 and
22301 in the [Statement of Applicability](statement-of-applicability.md), 27701 in
[data protection](data-protection.md), and 25010 / 29119 in the
[Quality](../08-quality/index.md) section.

## How the management system fits together

```mermaid
flowchart TB
    subgraph Plan
        CH[Charter and scope<br/>9.9]
        RR[Risk register<br/>9.10]
        SOA[Statement of Applicability<br/>9.11]
        POL[Policies P-01..P-12<br/>9.12]
    end
    subgraph Do
        PROC[Procedures<br/>9.16]
        IR[Incident response<br/>9.13]
        AIG[AI governance<br/>9.14]
        SUP[Suppliers and continuity<br/>9.15]
        CTRL[Technical controls<br/>9.1-9.8]
    end
    subgraph Check
        EV[Evidence index<br/>9.18]
        AUD[Internal audit<br/>9.18]
        KPI[KPIs<br/>9.17]
    end
    subgraph Act
        MR[Management review<br/>9.18]
        REG[Registers<br/>9.16]
    end
    CH --> RR --> SOA --> POL --> PROC
    POL --> IR & AIG & SUP
    PROC --> CTRL
    CTRL --> EV --> AUD --> MR
    KPI --> MR
    MR --> RR
    IR --> REG
```

The cycle is the classic Plan–Do–Check–Act of ISO management systems: the charter, risk
register and Statement of Applicability decide which controls apply; policies and
procedures put them into operation; the evidence index and internal audit check them;
and the management review closes the loop by updating risks and resources.

## Governance principles (ISO/IEC 38500)

| Principle | Commitment |
|---|---|
| Responsibility | Every asset, risk and decision has a named owner |
| Strategy | The platform answers defined, measurable objectives |
| Acquisition | Every supplier is evaluated, contracted and reviewed with due diligence |
| Performance | Availability, cost, quality and satisfaction are measured |
| Conformance | Laws, contracts and internal policies are met |
| Human behavior | People are trained, roles are defined and people are protected |

## Roles

| Role | Holder | Note |
|---|---|---|
| ISMS design owner | Manuel Aliaga | Designs and maintains the governance package |
| Sponsor (director) | To be defined | Approves the package at the close of the design |
| Product owner | To be defined | — |
| Security officer | To be defined | May be held by the ISMS owner if the sponsor decides |
| AI officer | To be defined | — |
| Data protection officer (DPO) | To be defined | — |
| Operations lead | To be defined | — |
| Development lead | To be defined | — |
| Internal auditor | To be defined | Must be independent of the activities audited |

In a small team one person holds several roles. The decision rights below still apply to
the role, not the person, so that conflicts of interest (for example approving one's own
high-risk change) remain visible.

## Responsibility matrix (RACI)

R = responsible for execution · A = accountable / approves · C = consulted · I = informed.

| Activity | Sponsor | Product owner | Security officer | DPO | AI officer | Operations lead | Development lead | Internal auditor |
|---|---|---|---|---|---|---|---|---|
| Approve charter and scope | **A** | C | C | C | C | I | I | I |
| Approve policies | **A** | C | R | C | C | C | I | I |
| Risk register and treatment | A | C | **R** | C | C | C | C | I |
| Approve high-risk releases | A | **R** | C | I | C | C | R | I |
| Access management and reviews | I | I | **A** | C | I | R | I | I |
| Security incidents | I | C | **A** | C | C | R | C | I |
| AI incidents | I | C | C | C | **A** | R | C | I |
| Continuity and backups | I | C | C | I | I | **A** | I | I |
| Privacy and personal data | A | C | C | **R** | C | C | I | I |
| Suppliers and contracts | A | C | C | C | C | R | I | I |
| Internal audit | A | I | C | C | C | C | C | **R** |
| Management review | **A** | R | R | C | C | R | C | C |

## Decision rights

| Decision | Who decides | Who must approve |
|---|---|---|
| Change of ISMS / AIMS scope | Sponsor | — |
| Acceptance of a high or critical risk | Sponsor | Security officer |
| Production release | Product owner | Security officer when the change is high-risk |
| Granting or removing a privileged account | Operations lead | Security officer |
| Onboarding a supplier | Product owner | Security officer and purchasing |
| Change of AI model or provider | AI officer | Security officer and product owner |
| Incident severity declaration | Incident commander | — |
| Exception to a policy | Risk owner | Security officer |
| Publication of a policy | Sponsor | — |

The decision "change of AI model or provider" maps directly to a technical control: the
model and provider allowlist lives in code
(`backend/src/licitdata/modules/configuracion_ia/domain/politica.py`), so the decision
cannot be bypassed from the user interface.

## Committees and cadence

| Body | Members | Frequency | Output |
|---|---|---|---|
| Steering committee (EDM) | Sponsor, product owner, security officer, operations lead | Quarterly | Minutes, decisions, risk acceptance, budget |
| Security and risk committee | Security officer, operations, development, DPO, AI officer | Monthly | Review of risks, incidents, vulnerabilities and access |
| Change advisory board (lightweight) | Product owner, development, operations, security by risk level | Weekly or per release | Change approval and rollback plan |
| AI committee | AI officer, security, product, DPO | Quarterly or per model change | Impact assessment, change approval, metrics |
| Incident committee | Incident commander, operations, security, product | Ad hoc | Containment, communication, post-mortem |

## Governance indicators

| Indicator | Target |
|---|---|
| Risks with an owner and current treatment | 100 % |
| Policies reviewed within their cycle | 100 % |
| Quarterly access reviews completed | 100 % |
| Releases with recorded approval | 100 % |
| Audit findings closed on time | ≥ 90 % |
| Annual training completed | 100 % |

Operational KPIs (availability, MTTR, backups, vulnerabilities, AI review rate) are
listed in the [implementation plan](implementation-plan.md#kpis).

## Review and approval

The charter is reviewed annually or when the scope, a critical supplier, the AI model or
a legal requirement changes. The review is recorded in the steering committee minutes.

Formal approval happens at the close of the design: the ISMS design owner presents the
complete package and the sponsor signs the charter and the scope.

| Role | Name | Signature | Date |
|---|---|---|---|
| Sponsor | | | |
| ISMS design owner | Manuel Aliaga | | |
| Product owner | | | |
| Security officer | | | |
