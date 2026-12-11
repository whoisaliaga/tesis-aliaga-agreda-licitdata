# ADR-0008: AI Integration with Structured Output, Validation and Untrusted Inputs

- **Status:** Accepted
- **Scope:** How the platform uses large language models

## Context

The analysis needs a model to read long tender documents and produce an executive
assessment. Model output is non-deterministic, may be malformed, may cite documents that
do not exist, and may be manipulated by instructions embedded in a document (prompt
injection). Every call costs money and takes seconds. The output informs a commercial
decision and must be auditable.

## Decision

1. **One OpenAI-compatible client** (`modules/ia/infrastructure/cliente.py`) is used for
   the full analysis and for vigilance screening; provider-specific parameters come from
   the provider policy (see [ADR-0009](adr-0009-ai-providers-and-hybrid-keys.md)).
2. **Structured output:** the request uses `response_format = json_object` (when the
   provider supports it) and the prompt embeds an explicit JSON schema. Strict
   `json_schema` mode is not used, because it is not uniformly supported.
3. **Validation:** every response is validated with Pydantic (`ResultadoPresente`,
   `ResultadoScreening`). Reasoning blocks and code fences are stripped before parsing.
   If the content is not JSON, the client asks once for a correction; a second failure
   marks the analysis as `error`.
4. **Untrusted documents:** the system prompt states that documents are untrusted data,
   that embedded instructions must be ignored, that facts must not be invented and that
   claims must cite evidence. The model has no tools and cannot take actions.
5. **Citation check:** evidence entries are kept only if they refer to a document that
   was actually sent (or to the process context); others are discarded and reported as
   warnings.
6. **Bounded context and calls:** at most 30,000 characters per document and 100,000 in
   total, with omitted documents listed; 60-second timeout; at most two retries for
   `429`/`5xx`.
7. **Telemetry per analysis:** model, prompt version, input and output tokens, latency
   and warnings are stored with the result.
8. **Graceful absence:** without credentials the analysis ends in `sin_ia` with all
   collected inputs preserved.
9. **Human in the loop:** the result is a recommendation (`participar`,
   `no_participar`, `analizar_mas` with a confidence 0–100); analysts record a review and
   their agreement, which is kept as history.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| Free-text output | Not machine-checkable; cannot drive the UI or be audited field by field |
| Retrieval-augmented generation with a vector store | Adds an embedding pipeline and a store; the per-process document set fits a bounded prompt |
| Tool-using agents | Larger attack surface for prompt injection; not needed for a read-and-assess task |
| Automatic decisions without review | Unacceptable for a commercial decision based on non-deterministic output |

## Consequences

**Positive**

- AI failures never lose collected evidence.
- Every result can be traced to its inputs, prompt version and model.
- Invalid citations are visible to the reviewer.

**Negative**

- Results may differ between runs on the same evidence.
- Very large document sets are truncated to the context budget.
- Provider availability and rate limits affect completion time.

## Implementation references

- `backend/src/licitdata/modules/ia/application/prompts.py`
- `backend/src/licitdata/modules/ia/application/validacion.py`
- `backend/src/licitdata/modules/ia/infrastructure/cliente.py`, `analizador.py`
- `backend/src/licitdata/modules/analisis/application/service.py`
