# AI governance (ISO/IEC 42001)

LicitData uses a large language model to produce a commercial recommendation. That use is the most
sensitive thing the platform does, so it is governed explicitly: what the system may use the model
for, what it may never use it for, how a change to the prompt or the provider is approved, and how
the behaviour is watched.

## Intended use

| Allowed | Description |
| --- | --- |
| Analysis of a tender | Summarise the requirements, list risks and open questions, relate the requirements to the company's service catalog, and recommend participate or not, with evidence |
| Screening a new opportunity | Score interest and decide whether to notify, using tender metadata only |
| Answering an analyst's question | Answer using the stored context of that single analysis |
| Drafting nothing externally | Every output is internal text for an analyst; nothing is sent to a third party automatically |

## Prohibited use

| Prohibited | Why |
| --- | --- |
| Making a bidding decision without human review | The platform recommends; the analyst decides, and the review is recorded |
| Processing personal data of natural persons beyond what the tender publishes | Minimisation: the context carries the tender, not the analyst |
| Sending credentials, secrets or session data to the model | The context builder is the only path to the model and it carries tender data only |
| Autonomous external action | The only outbound action is a Telegram notification about a public opportunity |
| Training or fine-tuning on client data | The platform calls the provider's inference API; it stores no training corpus |
| Using a provider outside the allowlist | The client validates the provider, its base URL and its model family |

## Principles

1. **Human accountability.** A person reviews every analysis before it is used; the review, the
   reviewer and the note are stored.
2. **Grounded output.** The model must cite evidence that exists in the stored context; citations to
   anything else are dropped during validation.
3. **Bounded cost.** A daily quota, a per-analysis token budget and the vigilance screening cap bound
   what the model can consume.
4. **Transparency.** The model, the prompt version and the token counts of every analysis are stored
   and visible in the interface.
5. **Least data.** The context is built from the tender and its documents, never from other users or
   from the platform's own operational data.
6. **Reversibility.** A stored analysis can be regenerated; the previous answers are kept in the
   history table.

## Risk assessment of the AI component

| Risk | Impact | Control |
| --- | --- | --- |
| Hallucinated requirement or evidence | A wrong commercial decision | Schema validation, citation filtering, human review |
| Prompt injection inside a document | Disclosed data or manipulated recommendation | Documents are treated as data, the instruction is server-side, the output schema is fixed |
| Provider outage or pricing change | Analyses block or cost rises | Provider abstraction, configurable provider, cost quota, degraded mode without AI |
| Key leakage | Unauthorised spend | Envelope encryption, key never logged, key never returned by the API, rotation |
| Model drift after a provider update | Quality changes silently | The prompt version and the model are stored with each analysis |
| Over-reliance by the analyst | Rubber-stamping | The interface shows the evidence and the gaps, and requires a review decision |

## Life cycle

| Stage | Practice |
| --- | --- |
| Design | The prompt and the output schema are code, reviewed like code |
| Change | A prompt change bumps `prompt_version`; a provider change is an administrative action that is audited |
| Operation | Cost, latency, failure rate and validation rejects are measured |
| Monitoring | The queue, the rejects and the quota exhaustion are alerts |
| Retirement | A provider is removed from the allowlist; stored analyses keep their provenance |

## Impact assessment

| Dimension | Assessment |
| --- | --- |
| People affected | Commercial analysts inside the organisation; no end user of the contracting entity |
| Data involved | Public procurement data and public documents; personal data limited to what the tender publishes |
| Reversibility | Every recommendation is advisory and reviewed; no automated decision has legal effect |
| Fairness | The model scores fit against a service catalog; it does not score people or suppliers |
| Transparency to the final decision | The analyst sees the summary, the risks, the questions and the evidence, not only a verdict |

## Monitoring

| Metric | Why |
| --- | --- |
| Analyses by state | Detects a stuck queue or a broken provider |
| Validation rejects | Detects a prompt or model regression before users see it |
| Tokens and cost per day | Detects anomalous spend |
| Review turnaround | Detects analyses left unreviewed |

## Related sections

- [AI security](ai-security.md) for the technical controls.
- [Policies](policies.md) for the policy that governs AI use.
- [Evidence and audit cycle](evidence-and-audit.md) for how compliance is evidenced.
