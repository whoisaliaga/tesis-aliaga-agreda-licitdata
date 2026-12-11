# 2. Requirements

This section states what LicitData must do and the qualities it must have. Every
requirement is traced to the code that implements it, so the section can be used
both as a specification chapter for the thesis and as a map of the repository.

Requirements are written in the present tense and describe the system as it is
implemented. Work that is not implemented is collected separately in
[limitations and future work](limitations-and-future-work.md).

## Contents

| Page | What it covers |
| --- | --- |
| [Stakeholders and roles](stakeholders-and-roles.md) | Actors, external systems, the role model and the permission matrix |
| [Functional requirements](functional-requirements.md) | Numbered requirements (FR) grouped by module, with their implementation location |
| [Non-functional requirements](non-functional-requirements.md) | Security, privacy, performance, reliability, cost control, observability, usability, maintainability and portability requirements (NFR) with their concrete values |
| [User stories](user-stories.md) | Stories with acceptance criteria and the evidence that verifies them |
| [Use cases](use-cases.md) | Detailed flows for the main use cases, with sequence diagrams and alternative flows |
| [Limitations and future work](limitations-and-future-work.md) | Known limitations of the current system and the open work items, organized by area |

## Requirement identifiers

| Prefix | Meaning | Example |
| --- | --- | --- |
| `FR-<AREA>-<n>` | Functional requirement | `FR-ANA-03` |
| `NFR-<AREA>-<n>` | Non-functional requirement | `NFR-SEC-04` |
| `US-<AREA>-<n>` | User story | `US-OPP-02` |
| `UC-<n>` | Use case | `UC-3` |
| `LIM-<n>` / `FW-<n>` | Limitation / future work item | `FW-05` |

Area codes: `AUTH` identity and access, `ADM` administration, `CAT` catalogs,
`OPP` opportunities, `ING` ingestion, `DOC` documents, `BID` bidders, `ANA`
analysis, `AI` AI configuration, `NOT` notifications, `VIG` vigilance, `AUD`
audit, `PRO` profile.

## Traceability

```mermaid
flowchart LR
    obj[Objectives<br/>01-introduction] --> fr[Functional<br/>requirements]
    obj --> nfr[Non-functional<br/>requirements]
    fr --> us[User stories]
    us --> uc[Use cases]
    fr --> code[Modules in<br/>backend/src/licitdata/modules]
    nfr --> code
    us --> tests[Tests<br/>backend/tests, frontend tests, frontend/e2e]
```

The objectives are defined in the [introduction](../01-introduction/index.md).
The verification strategy and the test suites are described in
[quality](../08-quality/index.md).
