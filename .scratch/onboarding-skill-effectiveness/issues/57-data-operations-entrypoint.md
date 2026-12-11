# data-operations: Make the entrypoint executable

Type: task
Status: resolved
Priority: P1
Blocked by: 03, 21, 45, 51, 56
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-operations](../../../skills/data-operations/SKILL.md)
Step: 3 of 6
Skill dependencies: data-onboarding, bookkeeping, change-journal
Applicability: Every local source qualification and operational load; hosted actions require applicable authorization.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: checked source configuration, captured delivery evidence, configured store connections and runnable targets. Outputs: run accounting, independent MDM and Silver readback, journal status and operational blockers. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/data-operations/SKILL.md: Start with live state, Install and enable one source, Load a capture, Operate the recurring loop. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-onboarding: Make the entrypoint executable](./21-data-onboarding-entrypoint.md); [bookkeeping: Make the entrypoint executable](./45-bookkeeping-entrypoint.md); [change-journal: Make the entrypoint executable](./51-change-journal-entrypoint.md); [data-operations: Reconcile shared rules](./56-data-operations-consistent-rules.md)

Priority rationale: Local load reconciliation completes operational qualification.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce a short [operating entrypoint](../../../skills/data-operations/SKILL.md#start-with-live-state) from checked configuration, exact capture scope and the selected duty through live readiness, run accounting and stored-result handoff. (2026-12-11 16:20 ET)
- [x] Verify command registrations and linked paths; retain shared hard stops and distinguish disposable proof, operational image loads, promotion and reset. (2026-12-11 16:20 ET)
- [x] Walk the retained local Ownership proof to its handoff under [Answer](#answer), without opening hosted procedures or repeating the load. (2026-12-11 16:20 ET)
- [x] Publish the entrypoint in [Give Data Operations an executable readiness and load entrypoint](https://github.com/paulananth/edgartools-platform/pull/2598). Local Hatchet passed 56 checks and `rules sequence check --source sec.ownership` reported `configured`, with `runtime_readiness: not_checked`. All 199 documentation checks and 15 affected link checks passed. (2026-12-11 16:22 ET)
- [x] Learning → skill: the [entrypoint](../../../skills/data-operations/SKILL.md#start-with-live-state) separates a configured target, live prerequisites and independently verified outputs. The retained first-load and replay evidence support the distinction. (2026-12-11 16:20 ET)

## Answer

The [entrypoint](../../../skills/data-operations/SKILL.md#start-with-live-state)
follows the shared hard stops and selects only the required operating path.
It keeps the existing installation, disposable proof, hosted, recovery
and timing references. Repository baseline `350ffa0fb` contains the five
resolved prerequisites; the installed entrypoint differs and was not updated.

### Retained walkthrough

Start with the two invented [Ownership filings and checked targets](23-data-onboarding-generic-verification.md#answer).
The authorized proof used disposable PostgreSQL 16, the existing transaction
code pin and registered Silver specs. `rules sequence check --source sec.ownership`
establishes wiring, not store or delivery readiness. For this bounded local
case the supported route is `edgar-warehouse load` with the declared
`mastering` and `silver` targets, the receipted capture and its run ID, and
the original stores folder. The retained proof, not this walkthrough, ran
the loader and read the destination.

One run per target completed at run grain. Independently read MDM evidence
linked both owner records to one Person and the seeded issuer; Silver held
two owner rows, two transactions and two holdings with eight resolved link
endpoints. On unchanged replay the Journal skipped both files per target and
no new run started; stored rows were unchanged. Hand Data Operations both
run references, exact readback and the zero-work replay. There is no open run
or pending Journal delivery to replay in this example. No hosted, acquisition,
promotion, reset or catalog procedure is required for that handoff.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
