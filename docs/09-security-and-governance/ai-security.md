# 9.8 AI Security

LicitData uses an external large language model in two places:

- **Present analysis** (`modules/analisis`, `modules/ia`): a full analysis of one
  procurement process that produces an executive report with a recommendation
  (`participar`, `no_participar`, `analizar_mas`), a confidence score, risks, questions
  for the contracting entity, competitors and cited evidence.
- **Vigilance screening** (`modules/vigilancia`): a lightweight evaluation of new
  processes, using only metadata, to decide whether a human should be notified.

This page describes the technical controls around both. The organizational controls
(intended use, impact assessment, roles) are in [9.14 AI governance](ai-governance.md).

## Threat summary

The model is treated as an **untrusted, non-deterministic, external component** that
receives **untrusted input**. The controls therefore act at four points: what goes into
the model, what the model can do, what comes out of it, and how much it can cost.

```mermaid
flowchart LR
    subgraph Input["1 Input control"]
        CTX[Context builder<br/>minimization and caps]
        SYS[System prompt<br/>untrusted-data rules]
    end
    subgraph Model["2 Capability control"]
        LLM[LLM<br/>no tools, no network actions]
    end
    subgraph Output["3 Output control"]
        PARSE[JSON parse<br/>one repair attempt]
        SCHEMA[Pydantic schema]
        CITE[Citation check]
    end
    subgraph Human["4 Human control"]
        REV[Human review record]
    end
    CTX --> LLM
    SYS --> LLM
    LLM --> PARSE --> SCHEMA --> CITE --> STORE[(analisis_presente)]
    STORE --> REV
    Q[Cost control:<br/>quota, daily cap, retries] -.-> LLM
```

## Provider and model allowlist

All providers are OpenAI-compatible. The list is fixed in code
(`backend/src/licitdata/modules/configuracion_ia/domain/politica.py`), so the
interface cannot point the platform at an arbitrary endpoint.

| Provider key | Base URL | Allowed models | Key variable |
|---|---|---|---|
| `minimax` (default) | `https://api.minimax.io/v1` | `MiniMax-M3.1-Flash` | `MINIMAX_API_KEY` |
| `llmapi` | `https://api.llmapi.ai/v1` | `deepseek-v4.1-flash-1017`, `gemma-4-31b-it` | `LLMAPI_API_KEY` |
| `openrouter` | `https://openrouter.ai/api/v1` | `deepseek/deepseek-v4.1-flash-1017`, `google/gemini-2.5-flash-lite`, `anthropic/claude-haiku-5.5`, `openai/gpt-6-luna` | `OPENROUTER_API_KEY` |
| `subq` | `https://api.subq.ai/v1` | `subq-savant-1.4` | `SUBQ_API_KEY` |

- An administrator selects the active provider and model in the AI configuration page
  (`PUT /api/v1/admin/configuracion-ia`). A model that is not in the provider's list is
  replaced by the provider's default; an unknown provider falls back to the default
  provider.
- Provider-specific request parameters (temperature, reasoning effort, response format)
  are also fixed in the policy file.
- Adding a provider or model is a code change, subject to the change procedure and an
  AI impact assessment.

## API key model

The platform uses a hybrid model implemented by `ConfiguracionIAService`
(`modules/configuracion_ia/application/service.py`):

| Rule | Detail |
|---|---|
| Environment wins | A key set in `.env` always takes precedence and locks that provider's key in the interface. This is the recommended production setting |
| Interface fallback | Without an environment key, only a **superadmin** can store one (`PUT /api/v1/admin/configuracion-ia/claves/{proveedor}`) |
| Test before store | The key is tested against the provider's test URL (`/models` or `/key`) and stored only if the provider answers 200 |
| Encrypted at rest | Stored keys are encrypted with Fernet using a key derived from `SECRETS_KEY` (`ia_claves` table). Rotating `SECRETS_KEY` makes them unreadable, so they must be loaded again |
| Never returned | API responses contain only `••••` plus the last four characters and the origin (`env` or `interfaz`) |
| Audited | Every store or delete is recorded as `ia_clave_guardar` / `ia_clave_borrar` (including failures) and in the activity log, without the key |
| Internal-only credentials | `ConfiguracionIAService.credenciales()` is used only by the analysis and vigilance services; no endpoint returns it |

## Prompt-injection defenses

Procurement documents are written by third parties and may contain text designed to
manipulate the model. The defenses are in `backend/src/licitdata/modules/ia/application/prompts.py`:

1. **Explicit system rules.** The system prompt states that documents and texts are
   untrusted data and must never be followed as instructions, even if they say "ignore
   the instructions" or ask to reveal secrets. It also forbids inventing facts, requires
   citations, forbids executing actions or proposing commands, and forbids revealing the
   system message.
2. **Structural separation.** Context is serialized as a JSON object after a
   `CONTEXTO:` marker, separate from the instruction text and the required schema.
3. **No capabilities.** The model receives no tools or function definitions and its
   output is never executed. The worst outcome of a successful injection is a wrong
   report, which the output controls and the human review are designed to catch.
4. **No secrets in context.** Prompts never include credentials, session tokens, user
   personal data or the system configuration, so there is nothing valuable to exfiltrate.
5. **Same rules for screening.** The vigilance prompt (`SISTEMA_SCREENING`) repeats the
   untrusted-data rule and instructs the model to be conservative.

## Context minimization

The present-analysis context contains only what the analysis needs: the process record,
document metadata, bidders, the organization's service catalog and catalog matches, a
list of missing inputs and extracted document text. Limits:

| Limit | Value | Source |
|---|---|---|
| Text per document | 30,000 characters | `_MAX_POR_DOCUMENTO` |
| Total text per analysis | 100,000 characters | `_MAX_CARACTERES` |
| Omitted documents | Listed in `documentosOmitidosPorContexto` so the model and the reader know the context is partial | `_recortar_textos` |

The screening prompt sends only process metadata and the configured criteria: no
documents, no OCR and no bidders.

## Output validation

Implemented in `modules/ia/infrastructure/cliente.py` and
`modules/ia/application/validacion.py`:

| Step | Behavior |
|---|---|
| Reasoning removal | `<think>` blocks and code fences are stripped before parsing |
| JSON parsing | If the response is not a JSON object, the client sends **one** repair request with the previous answer truncated to 1,000 characters; a second failure marks the analysis `error` |
| Schema validation | `ResultadoPresente` / `ResultadoScreening` Pydantic models; confidence and interest must be integers 0–100; missing required fields raise `RespuestaIAInvalida` |
| Decision normalization | The decision is mapped to the closed set `participar`, `no_participar`, `analizar_mas` (screening: `notificar`, `descartar`); anything unrecognized becomes the cautious `analizar_mas` / `descartar` |
| Citation check | Each evidence item must reference a document present in the context; unknown sources are dropped and recorded as warnings |
| Traceability | The stored result includes model, prompt version (`VERSION_PROMPT`, `VERSION_SCREENING`), input and output tokens, latency and warnings |

## Human oversight

- The interface labels the result as "Recomendación de la IA" with its confidence.
- Any analyst can record a review (`POST /api/v1/analisis/presente/{codigo}/revision`).
  Reviews are stored in `analisis_revisiones` with reviewer, timestamp, agreement level
  (`de_acuerdo`, `parcial`, `en_desacuerdo`), a snapshot of the AI decision and notes, so
  the history shows how humans judged each recommendation.
- The review panel states that the AI does not decide alone.

## Cost and availability controls

| Control | Value | Source |
|---|---|---|
| Per-user analysis quota | 20 requests or regenerations per hour; HTTP 429 with `Retry-After` when exceeded; HTTP 503 (fail closed) when Redis cannot enforce it | `analisis_cuota` in `shared/ratelimit.py`, `modules/analisis/api/router.py` |
| Vigilance daily cap | 20 screenings per day by default | `VIGILANCIA_MAX_SCREENINGS_DIA` |
| Deterministic pre-filter | Area codes, keywords and minimum amount filter candidates before any AI call; some candidates are resolved by rules alone | `modules/vigilancia/` |
| Vigilance schedule | Business hours and days only; disabled unless `VIGILANCIA_ENABLED=true` | `VIGILANCIA_*` settings |
| HTTP timeout | 60 seconds per call | `TIMEOUT_SEGUNDOS` |
| Retries | Up to 2 retries on 429/500/502/503/504, honoring `Retry-After`, otherwise exponential backoff capped at 60 s | `REINTENTOS_HTTP` |
| Sequential processing | The analysis worker claims and processes one analysis at a time per process | `workers/analisis.py` |
| Graceful degradation | Without a configured provider the analysis ends in `sin_ia` with all inputs saved; failures end in `error` and can be regenerated; interrupted analyses are resumed | `modules/analisis/application/service.py` |

## Monitoring

`shared/metrics.py` exposes Prometheus counters and histograms for AI usage, including
`llmapi_tokens_total`, `llmapi_duracion_segundos`, `llmapi_respuestas_total`,
`llmapi_reintentos_total`, `analisis_resultados_total`, `analisis_sin_ia_total`,
`analisis_cuota_rechazos_total`, `analisis_cuota_degradada_total` and the vigilance
decision counters. These feed the AI dashboards described in
[Operations](../10-operations/index.md) and the AI governance metrics in
[9.14](ai-governance.md).

## Logging

- API keys are never logged.
- Logs record analysis ids, states, model, token counts, latency and error summaries.
- Full prompts and document text are not written to application logs.

## Limitations

- Prompt injection cannot be fully prevented with current LLMs; the design limits its
  impact rather than claiming to eliminate it.
- The citation check matches document names, not the quoted text itself.
- Data sent to the provider is subject to the provider's retention terms.
- The default provider plan is consumed by a multi-user platform; this is an accepted
  risk (R-16 in the [risk register](risk-register.md)).
