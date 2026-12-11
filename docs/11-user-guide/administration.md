# Administration

Administration is visible to the `admin` and `superadmin` roles. It is where accounts, the audit
trail, the synchronization, the AI configuration and the vigilance criteria live.

## Users

| Task | How |
| --- | --- |
| Create an account | Administration -> Users -> New. Choose the minimum role that allows the work |
| Change a role | The role field on the account; the change is audited |
| Deactivate | The state switch. A deactivated account cannot log in, and its sessions are revoked |
| Set a password | Only when the person cannot use the recovery flow |
| Generate a recovery link | Produces a single-use link with an expiry; hand it over privately |
| See sessions | The account's active sessions, with device, IP and last activity |

The platform never shows a stored password, because it stores only a hash. If a password is lost,
it is reset, not recovered.

## Audit

| Screen | Answers |
| --- | --- |
| Activity log | Who did what, on which tender, and when. Filterable by action, user and date |
| Action catalogue | The action codes grouped by category, so a filter is discoverable |
| Authentication log | Logins, failures, MFA events, refreshes and revocations, with IP and user agent |

Both logs are pruned by the configured retention window. An investigation that may need older
records must export them before the window closes.

## Synchronization

| Action | Effect |
| --- | --- |
| Run a synchronization | Queues the ingestion window now instead of waiting for the interval |
| Read the history | Each run with its window, counters, duration and error |
| Read the last run | The summary shown in the interface banner |

A failed run leaves the previous data intact; ingestion is idempotent, so a re-run corrects.

## AI configuration

| Field | Meaning |
| --- | --- |
| Provider | One of the supported providers. A provider outside the list cannot be selected |
| Model | The model identifier for that provider |
| Parameters | Temperature and output limits, bounded by the provider's rules |
| API key | One per provider, encrypted at rest, never returned by the API |
| Key source | A key set in the environment wins over the stored key and locks that provider |
| Connection test | Sends a minimal request and reports the provider's answer or its error |

Changing the provider or the model affects new analyses only; stored analyses keep the model and
prompt version they were produced with.

## Vigilance criteria

| Field | Meaning |
| --- | --- |
| Keywords with weights | How much each term adds to the deterministic score |
| Exclusions | Terms that disqualify a candidate |
| Priority entities | Entities that add weight |
| Amount range | The band that is worth pursuing |
| Score bands | The thresholds that map a score to a decision |

The criteria are validated on save: weights must be numbers, bands must be ordered, and an empty
criterion set is rejected, because a pass with no criteria would score everything at zero.

## Related sections

- [Security: authorization and audit](../09-security-and-governance/authorization-and-audit.md) for
  what each role may do.
- [Operations](../10-operations/index.md) for the operational half of these screens.
