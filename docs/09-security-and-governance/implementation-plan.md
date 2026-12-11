# Implementation plan

The management system described in this section is implemented in twelve weeks, in four phases. The
plan is written for a small team, because that is the constraint that shaped the platform itself.

## Phases

| Phase | Weeks | Output | Exit criterion |
| --- | --- | --- | --- |
| 1. Foundations | 1-3 | Scope, roles, asset register, risk register v1, policy set | The scope is approved and the twelve controls with the highest risk have an owner |
| 2. Controls | 4-6 | Statement of Applicability, procedures PR-01 to PR-05, evidence index v1 | Every applicable control has a mapped evidence source |
| 3. Operation | 7-9 | Incident drills, restore rehearsal recorded, AI governance approved | One incident drill and one restore rehearsal are complete with records |
| 4. Review | 10-12 | Internal audit, management review, improvement plan | The audit is closed and the improvement plan has owners and dates |

## Tasks by phase

| Phase | Task | Owner | Effort (days) |
| --- | --- | --- | --- |
| 1 | Define the management-system scope and boundaries | Governance owner | 2 |
| 1 | Build the asset and supplier registers | Operations | 2 |
| 1 | Risk assessment workshop and register v1 | All owners | 3 |
| 1 | Approve policies P-01 to P-12 | Governance owner | 2 |
| 2 | Complete the Statement of Applicability for the 93 controls | Governance owner | 5 |
| 2 | Write procedures PR-01 to PR-07 | Each owner | 5 |
| 2 | Map evidence to controls | Quality owner | 3 |
| 3 | Run an incident drill and record it | Incident owner | 1 |
| 3 | Rehearse a restore and record the result | Operations | 1 |
| 3 | Approve the AI use policy and impact assessment | AI owner | 2 |
| 4 | Internal audit against the SoA | Auditor role | 5 |
| 4 | Management review and improvement plan | Governance owner | 2 |

## Key performance indicators

| KPI | Target |
| --- | --- |
| Applicable controls with mapped evidence | 100% |
| Procedures with a recorded execution in the period | 100% |
| Critical vulnerabilities open beyond their window | 0 |
| Restore rehearsal completed per release cycle | 1 |
| Incidents with a recorded post-mortem | 100% |
| Access reviews completed on schedule | 100% |
| AI provider changes approved before use | 100% |

## Effort and cost

The plan needs roughly 35 person-days across the twelve weeks, distributed over the governance,
operations, quality and AI owners. There is no licence cost: the monitoring, the audit trail and the
documentation all run on the same self-hosted stack as the platform.

## Path to certification

| Step | Precondition |
| --- | --- |
| Internal audit closed with no open major finding | Phase 4 complete |
| Management review with an approved improvement plan | Internal audit closed |
| Certification audit, stage 1 | Evidence for three months of operation |
| Certification audit, stage 2 | Stage 1 closed, corrective actions applied |

The decision to certify is out of scope for the thesis; the plan exists so that the organisation can
take it with the evidence already collected instead of starting from zero.

## Related sections

- [Governance framework](governance-framework.md) for the roles the plan assigns.
- [Evidence and audit cycle](evidence-and-audit.md) for how the exit criteria are verified.
- [Procedures and registers](procedures-and-registers.md) for the documents the plan produces.
