# Frequently asked questions

## Access and sessions

**I was logged out without doing anything.**
The access token is short-lived by design; the client renews it silently. If the renewal also fails,
either the session was revoked (by an administrator or from another device) or it expired. Sign in
again.

**Why do I have to sign in again after a deployment?**
If the token issuer or the session cookie changed with the release, previous sessions are invalid.
That is intentional: a session issued by a different configuration is not trusted.

**Can I see where I am signed in?**
Yes, in your profile: the active sessions with device, IP and last activity. You can close any of
them, or close all but the current one.

## Opportunities

**A tender I need is not in the list.**
Check the filters first, including "open only". If it is still missing, it may not have been synced
yet: the list reflects the last successful synchronization, and the banner shows its date.

**The amount is empty.**
The source does not publish an amount for every process. The platform shows the gap instead of a
zero, and the analysis reports it as missing evidence.

**The state says one thing and the source another.**
The state comes from the source catalogue. The "open" flag is computed from the close date and the
state, so it can disagree with a stale label.

**Can I export what I filtered?**
Yes, the list exports to CSV with the current filter applied, including the columns that are not
visible in the table.

## Documents

**A document stays pending.**
Downloading depends on the source: it may be slow, unavailable or behind a host the allowlist
rejects. Retry the indexing for that process; the error on the document row names the cause.

**Can I analyse a document that is not on the portal?**
Yes, an administrator can upload it to the tender. The upload records who did it and when.

**A scanned PDF has no text.**
The extractor falls back to OCR. An OCR result is marked as such, and the analysis treats it as
lower-confidence evidence.

## Analysis

**How long does an analysis take?**
It queues, collects the context and calls the model; the interface shows the state and lets you keep
working. Large documents take longer because of the text extraction.

**The analysis says the tender changed.**
The stored result was produced from older evidence. Regenerate it to use the current data.

**Can I disagree with the recommendation?**
Yes, and it is expected: the recommendation is advisory. The review decision is recorded with your
note, and the evidence is there for you to check.

**Which model produced this analysis?**
The analysis shows its model and prompt version. A change of provider affects new analyses only.

## Vigilance

**No notifications arrive.**
Check three things in order: the feature is enabled, the current time is inside the working-hours
window, and the daily screening cap has not been reached. Then check the Telegram channel itself.

**A tender I expected was not notified.**
Vigilance uses metadata only, and it notifies once per channel and type. A tender that scored below
the threshold, or that was already sent, is not repeated.

## Data and privacy

**Where does the data come from?**
From the SECOP II open datasets and the documents the processes publish. The platform reads public
data; it does not access the transactional system.

**Is my activity logged?**
Yes: who did what, with dates. The activity log is visible to administrators and retained for a
configured window.

**Is my data sent to an AI provider?**
The analysis context is: the tender, its metadata and its document text. Your identity and your
session are not part of it.

## Related sections

- [Getting started](getting-started.md) for the entry flows.
- [Analysis](analysis.md) for the full analysis workflow.
- [Security and governance](../09-security-and-governance/index.md) for how data is protected.
