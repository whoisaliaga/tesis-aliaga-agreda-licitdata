# Analysis persistence

A present analysis is stored in `analisis_presente`: one row per tender and profile. The row
holds both the inputs of the analysis and its outputs, which is what makes the result auditable
and reproducible.

## Columns by purpose

| Purpose | Columns | Notes |
| --- | --- | --- |
| Identity and state | `id`, `licitacion_id`, `perfil`, `estado` | Unique on `(licitacion_id, perfil)`; `estado` is constrained to a closed set |
| Inputs | `input_hash`, `contexto` | The hash of the inputs that were sent to the model |
| Output | `resultado`, `resumen`, `recomendacion`, `confianza`, `advertencias` | `resultado` is the validated JSON; the scalar columns are denormalised for listing |
| Provenance | `modelo`, `prompt_version`, `solicitado_por` | Which model and prompt produced the analysis, and who asked for it |
| Cost | `tokens_entrada`, `tokens_salida`, `latencia_ms` | Per-analysis cost accounting |
| Review | `revisado_por`, `revisado_en`, `notas_revision`, `estado` | The analyst's review is part of the row, and `analisis_revisiones` keeps the trail |
| Timing | `created_at`, `updated_at`, `completed_at` | `completed_at` drives the stale-job recovery |
| Failure | `error` | The message shown to the analyst when the analysis failed |

## The `contexto` and `resultado` contract

`contexto` stores what the analyst sees in the context panel: the totals, the document metadata,
the bidders, the service-catalog matches and the list of missing inputs. `resultado` stores the
validated model output: the executive summary, the risks, the questions for the entity, the
relation between the company and the requirements, the evidence and the recommendation.

Both are JSONB with a versioned key set. The keys are the API contract consumed by the frontend,
so a rename is a breaking change and is handled by a migration that rewrites stored rows.

## Derived and external data

| Table | Meaning |
| --- | --- |
| `analisis_respuestas` | The question/answer pairs for one tender, keyed by a hash of the question text |
| `analisis_respuestas_historial` | Each previous answer with its author and timestamp |
| `analisis_revisiones` | One row per review decision, with the note |
| `ia_claves` | The encrypted API key per provider, with provenance |
| `system_ai_provider` | The active provider and model |

## Why the input hash matters

`input_hash` is a digest of the inputs that matter to the analysis: the tender's relevant fields,
its document metadata and the size of the service catalog. When the tender changes, the hash
changes and the stored analysis is marked out of date in the UI, so the analyst knows the result
was produced from older evidence. When nothing changed, neither the model call nor the quota
consumption is repeated.

The hash is deliberately insensitive to unrelated changes, such as a document being re-downloaded
with identical content or an unrelated catalog row being edited.

## Cost accounting and idempotency

- The tokens and latency of every call are stored on the row, so the cost of a deployment can be
  reconstructed per tender, per model and per day.
- The job is claimed with a conditional update, so two workers never analyse the same tender.
- A heartbeat on `updated_at` plus a stale threshold lets the worker recover analyses abandoned by
  a crashed process without re-running the ones that are still alive.
- A failed analysis keeps its error message and, where the failure happened before the model call,
  the quota reservation is released.

## Related sections

- [Relational model](relational-model.md) for the full table list.
- [Implementation: AI analysis](../05-implementation/ai-analysis.md) for the state machine and the
  validation of the model output.
- [Security: AI security](../09-security-and-governance/ai-security.md) for what may leave the
  platform.
