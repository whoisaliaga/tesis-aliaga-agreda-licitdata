# ADR-0009: Multiple AI Providers and Hybrid API Keys

- **Status:** Accepted
- **Scope:** Choice of AI provider and management of provider credentials

## Context

Several commercial providers expose OpenAI-compatible chat-completion APIs with
different models, prices and quirks. The company wants to switch provider or model
without a deployment. API keys are credentials that spend company money, so who can
change them, where they live and how changes are traced must be explicit.

## Decision

1. **Provider policy in code.** `modules/configuracion_ia/domain/politica.py` declares
   each supported provider with its base URL, allowed models, key-test URL, environment
   variable and request parameters:

   | Provider key | Name | Environment variable | Request parameters |
   |---|---|---|---|
   | `minimax` (default) | MiniMax | `MINIMAX_API_KEY` | `reasoning_effort=low`, `reasoning_split=true` |
   | `llmapi` | LLMAPI | `LLMAPI_API_KEY` | `temperature=0.2` |
   | `openrouter` | OpenRouter | `OPENROUTER_API_KEY` | `temperature=0.2` |
   | `subq` | SubQ | `SUBQ_API_KEY` | `reasoning_effort=low`, no `response_format` |

2. **Active provider and model** are chosen by an administrator in the AI configuration
   screen and stored in the single-row table `system_ai_provider`. A model outside the
   provider's allow-list is rejected.
3. **Hybrid keys:**
   - a key set in the server environment always wins and locks that provider's key in
     the interface;
   - otherwise a **superadministrator** may load a key from the interface; it is first
     tested against the provider's test URL and stored only if the provider answers
     `200`, encrypted with a key derived from `SECRETS_KEY`, in `ia_claves`
     (one row per provider);
   - keys are never returned in full: the interface shows only a mask with the last four
     characters and the origin (`env` or `interfaz`);
   - loading or removing a key is audited (success or failure, provider only, never the
     key).
4. The same credentials serve the full analysis and the vigilance screening.

## Alternatives considered

| Alternative | Why it is not used |
|---|---|
| A single hard-wired provider | Switching provider would require a code change and deployment |
| Keys only in the environment | Requires server access for every rotation |
| Keys only in the database | Production could not pin keys outside the reach of web users |

## Consequences

**Positive**

- Production can pin keys in the environment so nobody changes them from the web.
- Switching provider or model is an administrative action, not a deployment.
- Adding a provider is a policy entry plus tests; the client stays the same.

**Negative**

- Rotating `SECRETS_KEY` makes interface-loaded keys unreadable; they must be loaded
  again.
- Provider-specific behaviour (reasoning output, unsupported parameters) must be encoded
  in the policy and covered by tests.

## Implementation references

- `backend/src/licitdata/modules/configuracion_ia/`
- `backend/src/licitdata/shared/secrets.py`
- Endpoints under `/api/v1/admin/configuracion-ia` ([API](../07-api/index.md))
