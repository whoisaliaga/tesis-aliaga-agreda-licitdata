# ADR-0011: Self-Hosted Metrics and Dashboards for Reporting

- **Status:** Accepted
- **Scope:** Observability

## Context

Operators need to answer questions such as "how long is the analysis queue?", "is the AI
provider degrading?", "when did the last synchronization succeed?" or "which routes are
slow?" without reading logs and querying the database by hand. The platform runs on a
small host with no budget for a hosted observability service.

## Decision

1. **Prometheus and Grafana run in the Compose stack**, with configuration and
   dashboards provisioned from `observability/`.
2. **Each process exposes its own metrics on an internal port**: API 9100, ingestion
   worker 9101, analysis worker 9102. These ports are not part of the public API or of
   the OpenAPI contract and are reachable only on the observability network.
3. **Metrics are written by the code**, not by automatic instrumentation. The HTTP
   middleware aggregates by route template.
4. **State that exists only in the database** (queue size, age of the oldest analysis,
   queued synchronizations, age of the last successful synchronization) is read from
   PostgreSQL at scrape time by a collector that degrades without failing the scrape.
5. **Recording rules** precompute rates and percentiles used by the dashboards. There are
   no alerting rules and no Alertmanager: the layer is for reporting.
6. **Dashboards are generated** by `scripts/generar_paneles.py`; the JSON is versioned
   and regeneration is deterministic, so a diff shows whether it is current.
7. **Cardinality rule:** no label depends on data values (no user, email, NIT or process
   code), and metrics exist only if a person uses them to decide something.
8. Logs are structured (JSON) and collected by Alloy into Loki; PostgreSQL exposes
   `pg_stat_statements` and logs statements slower than 500 ms.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| Hosted APM/observability service | Recurring cost and data leaving the host |
| Automatic instrumentation libraries | Higher cardinality and less control over what is measured |
| Logs only | Cannot answer rate, latency and queue questions efficiently |

## Consequences

**Positive**

- Queues, AI provider behaviour and ingestion health are visible on four dashboards.
- Database-derived gauges survive process restarts.

**Negative**

- Several additional containers with their own memory limits.
- Event counters reset when a process restarts.
- Scaling the API to several processes would require Prometheus multiprocess mode.
- Without alerting, someone has to look at the dashboards.

## Implementation references

- `backend/src/licitdata/shared/metrics.py`
- `observability/prometheus/prometheus.yml`, `observability/prometheus/rules.yml`
- `observability/grafana/dashboards/`
- `scripts/generar_paneles.py`
