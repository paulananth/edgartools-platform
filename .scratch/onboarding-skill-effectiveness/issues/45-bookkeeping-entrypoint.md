# bookkeeping: Make the entrypoint executable

Type: task
Status: resolved
Priority: P1
Blocked by: 03, 21, 44
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [bookkeeping](../../../skills/bookkeeping/SKILL.md)
Step: 3 of 6
Skill dependencies: data-onboarding
Applicability: Every source's declared execution targets; honor the target's configured grain.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: declared source targets, verified worker profiles, immutable run facts and captured-file references. Outputs: an executable run plan, verified step outcomes and recoverable execution state. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/bookkeeping/SKILL.md: Required independence, Source registration, Grain, Validate, Recover. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-onboarding: Make the entrypoint executable](./21-data-onboarding-entrypoint.md); [bookkeeping: Reconcile shared rules](./44-bookkeeping-consistent-rules.md)

Priority rationale: Configured targets must execute with verified recovery.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce an entrypoint from declared target/grain, verified profiles and immutable inputs to run evidence and recovery handoff: [Start here](../../../skills/bookkeeping/SKILL.md#start-here-plan-verify-or-continue-a-declared-target), checked against the existing run and recovery procedures. (2026-12-10 06:49 ET)
- [x] Verify commands against their CLI registrations and handoff links against the existing skill sections; retain the shared stops, mode headings and the run/recovery split. (2026-12-10 06:49 ET)
- [x] Walk the retained configured Ownership example to its handoff; see [Answer](#answer). (2026-12-10 06:49 ET)
- [x] Publish the entrypoint in [PR #2548](https://github.com/paulananth/edgartools-platform/pull/2548). Link validation, 282 focused checks and the scoped Ownership Rules check passed. (2026-12-10 07:05 ET)
- [x] Learning → skill: [Use the configured grain](../../../skills/bookkeeping/SKILL.md#start-here-plan-verify-or-continue-a-declared-target) routes execution, continuation and completion evidence by the same declared grain; run-grain proof cannot stand in for admitted unit reports. (2026-12-10 06:49 ET)

## Answer

The installed Bookkeeping `SKILL.md` alias differs byte-for-byte from `origin/main`
at `ddff2dea6`; the repository copy is the baseline. The entrypoint points to
the shared rules and detailed procedures established in PR #2540.

**Retained walkthrough — run grain only.** `sec.ownership` declares `mastering`
and `silver` at `grain: run`. The [configured proof from ticket 23](23-data-onboarding-generic-verification.md#answer)
used the two invented capture receipts with the configured loader, no acquisition
feed, and disposable PostgreSQL 16. It records one complete run per target:
mastering bound two owner records to one Person with the director relationship
to the seeded Company; Silver readback matched the expected owner rows,
transactions, holdings and link endpoints. Unchanged replay selected no new
work; the Journal skipped both documents per target and exact stored outcomes
were unchanged.

The next owner is Data Operations: retain the two completed outcomes and
replay evidence, with no open run to resume. This is a documentary walkthrough
of retained evidence, not a new live or disposable load. It proves neither
unit-grain leases/report admission nor interrupted-run recovery, provider
access, catalog publication or hosted readiness.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
