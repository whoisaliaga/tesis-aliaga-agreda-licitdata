# Design decisions

Each decision that shaped the system is recorded as an Architecture Decision Record: the context,
the options that were considered, the decision, and its consequences. They are written in the
present tense because each one describes a decision that is in force.

| ADR | Decision |
| --- | --- |
| [0001](adr-0001-modular-monolith.md) | A modular monolith instead of microservices |
| [0002](adr-0002-generated-openapi-contract.md) | The OpenAPI document is generated from the code and drives the client types |
| [0003](adr-0003-identity-sessions-and-roles.md) | Identity with short-lived access tokens, rotating refresh sessions and three roles |
| [0004](adr-0004-opportunity-read-model.md) | One read model for opportunities, built from the source datasets |
| [0005](adr-0005-idempotent-ingestion.md) | Idempotent ingestion with a dedup fingerprint and conditional upserts |
| [0006](adr-0006-open-opportunities-and-on-demand-documents.md) | "Open" is computed, and documents are indexed on demand |
| [0007](adr-0007-database-backed-work-queues.md) | Work queues in PostgreSQL instead of a broker |
| [0008](adr-0008-ai-integration-and-validation.md) | The AI output is validated and citation-checked before it is stored |
| [0009](adr-0009-ai-providers-and-hybrid-keys.md) | Several AI providers, with keys from the environment or encrypted in the database |
| [0010](adr-0010-administrator-managed-recovery.md) | Password recovery is administrator-managed |
| [0011](adr-0011-self-hosted-metrics.md) | Self-hosted Prometheus and Grafana instead of a SaaS |
| [0012](adr-0012-role-model-and-ai-cost-guard.md) | Three roles, plus a daily quota that bounds AI cost |
| [0013](adr-0013-rule-first-vigilance.md) | Vigilance scores with rules first and calls the AI only for the survivors |

## How to read them

| Field | Meaning |
| --- | --- |
| Context | The forces in play at the time: requirements, constraints, cost |
| Options | What else was on the table and why it lost |
| Decision | What the system does now |
| Consequences | What became easier, what became harder, and what would make us revisit it |

## Adding a decision

A decision earns an ADR when reversing it would be expensive: a boundary between modules, a storage
or transport choice, a security control, a contract with an external system. A local design choice
inside one module is documented in that module's page under
[implementation](../05-implementation/index.md).

## Related sections

- [Architecture](../03-architecture/index.md) for the system these decisions produced.
- [Quality attributes](../03-architecture/quality-attributes.md) for the trade-offs they optimise.
