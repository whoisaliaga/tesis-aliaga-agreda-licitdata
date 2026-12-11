# Quality assurance

This section documents how the quality of LicitData is defined, built in and verified. It
describes the test strategy and its rationale, the quality gates that a release must pass,
the catalogue of test cases with their traceability to automated tests, the security and
performance verification, the acceptance-testing procedure, and the known limitations of
the verification.

LicitData combines several kinds of risk that a quality strategy has to address together:
correctness of data ingested from an external public source, safe handling of documents
downloaded from the internet, an authorisation boundary between roles, non-deterministic
output from large language models, and a rich web interface used daily by analysts. The
strategy therefore mixes fast unit tests over pure rules, integration tests against a real
PostgreSQL, browser-level end-to-end tests, static analysis and supply-chain checks, and a
small number of deliberately manual procedures.

## Contents

| Page | What it covers |
| --- | --- |
| [Test strategy](test-strategy.md) | Objectives, test levels and tools, environments, test data, the design choices behind the suites, and the trade-offs they imply |
| [Quality gates](quality-gates.md) | Entry and exit criteria, thresholds (coverage, payload budgets, audits), how to run the full gate locally, and the rationale for local verification without a hosted CI |
| [Test catalogue](test-catalogue.md) | Test cases grouped by functional area, each traced to the automated test that executes it, plus the manual cases and an inventory of the suites |
| [Security testing](security-testing.md) | Security controls pinned by automated tests, static and dependency analysis, secret scanning, smoke and rehearsal scripts, and what is out of scope |
| [Performance](performance.md) | Frontend payload budgets, the load-baseline tool, the cost structure of the search endpoint, performance-oriented tests and open questions |
| [Acceptance testing](acceptance-testing.md) | The acceptance walkthrough, the evidence-collection script and the acceptance record |
| [Limitations](limitations.md) | Known gaps in the verification and accepted risks, with the reason for each |

## Quality model at a glance

```mermaid
flowchart TB
    subgraph Static["Static checks (every commit)"]
        ruff["ruff (style, bugs, Bandit S rules, complexity)"]
        mypy["mypy"]
        tsc["tsc --noEmit"]
        eslint["eslint"]
        secrets["secret scan"]
    end
    subgraph Dynamic["Dynamic tests"]
        unit["Backend unit and API<br/>pytest + fakes"]
        integ["Backend integration<br/>PostgreSQL + Redis"]
        funit["Frontend unit<br/>Vitest"]
        e2e["End to end<br/>Playwright"]
        a11y["Accessibility<br/>axe-core"]
        visual["Visual regression"]
    end
    subgraph Release["Release checks"]
        contract["Contract drift"]
        audit["Dependency audit"]
        budget["Payload budgets"]
        docs["Docs build"]
        smoke["Stack smoke test"]
    end
    Static --> Dynamic --> Release
```

## Key properties of the verification

- **Reproducible from one workstation.** Every check is a `make` target. The commands are
  listed in [Quality gates](quality-gates.md) and their implementation in
  [Development](../12-development/index.md).
- **Behaviour-oriented tests.** Backend tests run the real application services over
  in-memory fakes of their ports and assert observable outcomes, so they survive
  refactoring.
- **Security as tests, not only as documents.** The authorisation matrix, safe document
  download, CSV formula neutralisation, refusal to start with unsafe configuration and
  the hidden API surface in production are all pinned by automated tests.
- **Honest coverage numbers.** Coverage thresholds are ratchets against regression, not
  targets. The frontend unit coverage is intentionally modest because the screens are
  verified by the end-to-end suite.
- **Deterministic data.** End-to-end and acceptance runs use a seeded data set with the
  `QA-` prefix, recreated before every run.

## Related sections

- [Requirements](../02-requirements/index.md): the functional and non-functional requirements
  that the test catalogue verifies.
- [Architecture](../03-architecture/index.md): the module structure that makes the backend
  testable with fakes.
- [Security and governance](../09-security-and-governance/index.md): the threat model and the
  controls whose verification is summarised in [Security testing](security-testing.md).
- [Operations](../10-operations/index.md): backup, restore, observability and the operational
  procedures referenced by the manual cases.
- [Development](../12-development/index.md): the practical guide to writing and running the
  tests.
