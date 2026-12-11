# Observability

The platform is instrumented so that a problem can be located without reading source code: metrics
for the shape of the traffic, structured logs for the details of one request, and health checks for
the state of each container.

## Signals

| Signal | Where it comes from | Where it goes |
| --- | --- | --- |
| Metrics | The API and workers expose Prometheus metrics; PostgreSQL is scraped through a read-only exporter | Prometheus, visualised in Grafana |
| Logs | Structured JSON to stdout, one line per event, with a correlation id | The container log, optionally shipped by Alloy to Loki |
| Health | `/health` and `/health/ready`, plus the container health checks | Docker, the orchestrator, the smoke test |
| Audit trail | The activity and authentication tables | Administration screens, long-term review |

## Metric groups

| Group | Examples |
| --- | --- |
| HTTP | Requests by route and status, latency histogram |
| Ingestion | Rows read, inserted and updated, sync duration, sync failures |
| Analysis | Analyses by state, queue depth, model latency, tokens consumed |
| Vigilance | Candidates, decisions by origin, deferred screenings, Telegram deliveries by result |
| Dependencies | Database and Redis availability, pool saturation |
| Process | CPU, memory and threads of each container |

Metric names carry the deployment as a `stack` label, so a shared Prometheus can hold more than one
environment without a naming convention.

## Dashboards

| Dashboard | Answers |
| --- | --- |
| API | Is it up, how fast, what is failing |
| Ingestion | Did the last sync work, what did it change |
| AI analysis | How many analyses, how long, how much they cost |
| Vigilance | How many candidates, what was screened, what was delivered |
| Database | Connections, locks, slow statements |

The dashboards are provisioned from `observability/grafana/`, so they are versioned with the code
and identical in every environment.

## Alerts

| Alert | Condition | Meaning |
| --- | --- | --- |
| API down | `/health/ready` fails for longer than the threshold | The service or a dependency is not answering |
| Error rate | The 5xx share crosses the threshold | A regression or a broken dependency |
| Ingesta atrasada | No successful sync inside two intervals | The data is getting stale |
| Cola de análisis | Queued analyses above the threshold for too long | The worker is saturated or stuck |
| Disco | The data volume crosses the threshold | Backups or documents are filling the disk |
| Backup fallido | The backup job reports failure | The recovery objective is at risk |

Each alert has a matching runbook entry, so the person who receives it knows the first three steps.

## Health checks

| Endpoint | What it proves |
| --- | --- |
| `/health` | The process is alive and serving |
| `/health/ready` | The database and the required dependencies answer |

Readiness is what the deploy and the load balancer use: a process that cannot reach the database is
removed from rotation instead of returning errors.

## Reading a log line

Every request logs one line with the method, the route, the status, the duration and a correlation
id. The same id appears in error responses, so a user report maps to exactly one line. Sensitive
values — tokens, keys, passwords — are redacted before the line is written.

## Related sections

- [Configuration reference](configuration-reference.md) for the retention and port settings.
- [Runbooks](runbooks.md) for the procedures behind each alert.
