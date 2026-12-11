# data-operations: Reconcile shared rules

Type: task
Status: resolved
Priority: P1
Blocked by: 02, 20, 44, 50, 55
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-operations](../../../skills/data-operations/SKILL.md)
Step: 2 of 6
Skill dependencies: data-onboarding, bookkeeping, change-journal
Applicability: Every local source qualification and operational load; hosted actions require applicable authorization.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: run accounting, independent MDM and Silver readback, journal status and operational blockers.

Start from skills/data-operations/SKILL.md: Start with live state, Install and enable one source, Load a capture, Operate the recurring loop. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-onboarding: Reconcile shared rules](./20-data-onboarding-consistent-rules.md); [bookkeeping: Reconcile shared rules](./44-bookkeeping-consistent-rules.md); [change-journal: Reconcile shared rules](./50-change-journal-consistent-rules.md); [data-operations: Define one responsibility](./55-data-operations-responsibility.md)

Priority rationale: Local load reconciliation completes operational qualification.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory conflicting or duplicated instructions under [Inventory](#inventory), checked against `CLAUDE.md`, operator rulings and the owning rules. (2026-12-11 13:21 ET)
- [x] Align the skill and its operation guides with [Shared rules](../../../skills/data-operations/SKILL.md#shared-rules), preserving separate authority for activation, provider access, local proof and hosted work. (2026-12-11 13:21 ET)
- [x] Trace a routine load and a blocked delivery under [Traces](#traces). Verified no approval, provider request or switch-on follows from the retained evidence. (2026-12-11 13:21 ET)
- [x] Publish the scoped change in [Reconcile Data Operations authorization and verification rules](https://github.com/paulananth/edgartools-platform/pull/2596). Fifteen focused Hatchet checks, 199 documentation checks and 33 affected links passed. (2026-12-11 13:23 ET)
- [x] Learning → skill: [Shared rules](../../../skills/data-operations/SKILL.md#shared-rules) and [Close or hand off](../../../skills/data-operations/SKILL.md#operate-the-recurring-loop) separate permission, control state, stored reconciliation and publication. Verified by the retained replay and failed-step traces. (2026-12-11 13:21 ET)

## Answer

Data Operations carries the authority for the exact environment, action,
target and delivery. A local proof, activated version and runtime login are
independent facts; none expands that scope. Report completion from scoped run
accounting, grain-appropriate worker evidence, independent MDM/Silver readback
and required Journal acknowledgment. Catalog publication verifies no load.

Repository baseline `07226867a` contains the five resolved prerequisites.
The installed Data Operations entrypoint differs byte for byte and was not
changed. The separate daily hosted runbook is not changed here.

## Inventory

| Concern | Authoritative home | Disposition |
| --- | --- | --- |
| Execution permission and force | `CLAUDE.md`, Talking with the operator and Shared local data; [Hosted runtime](../../../skills/data-operations/HOSTED-LOADS.md#where-a-load-runs) | A prior qualification or changed input does not authorize a run or a forced publication. Use the agreed revision for changed scope; force only when the operator names it. |
| Rules switch-on and restore | [Data Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops); [Configuration promotion](../../../docs/runbooks/edgar-intelligence/ci-cd.md#configuration-promotion); [published pin restore](../../../skills/data-operations/scripts/rdm_restore_published.py) | An offline check, registration or image does not switch on a Rule. Read back the authorized active version. The standing restore ruling applies to exact published versions in an authorized restore, not new or changed code sets. |
| Provider access | `CLAUDE.md`, Commits, PRs and secrets; Data Platform hard stops | The registry and existing capture are the first evidence. An unverified registry row, missing receipt or schedule is not authority to make any provider request. |
| Credentials and configuration only | [Connection duties](../../../skills/data-platform/CONNECTIONS.md#database-connections-and-duties); [Data Onboarding hard stops](../../../skills/data-onboarding/SKILL.md#hard-stops) | Use the named loader or reader duty without printing a credential or record value. Catalog connection selection stays in Data Platform. A readiness check does not retire logins, create tables, author a custom loader or bypass a missing configured worker. |
| Local proof and scenario approval | `CLAUDE.md`, Tests and Shared local data; [Prove the configured path](../../../skills/data-onboarding/LOAD.md#prove-the-configured-path); [Testing](../../../skills/testing/SKILL.md); the [scenario gate](../map.md#priority-and-dependency-policy) | Distinguish the loader-image rule for operational runs from bounded disposable proof. Reuse evidence only within scope; a shared-store or hosted load is not a test. Keep scenario approval before new test code. |
| Resume and closed runs | [Bookkeeping recovery](../../../skills/bookkeeping/RECOVERY.md); [loader open-run selection](../../../edgar_warehouse/rules/loading.py#L169-L196) | A stopped subpipeline does not itself mark a run abandoned. Resume a finishable run at its original grain and pins; preserve and report blocked or inaccessible work without repinning it. |
| Completion and catalog | [Verification by grain](../../../skills/bookkeeping/RUN.md#verify-or-continue); [Journal recovery](../../../skills/change-journal/SKILL.md#recover-delivery); [Catalog boundary](../../../skills/openmetadata/SKILL.md#pipeline-execution-boundary) | Distinguish stored outcomes, required worker checks, delivery acknowledgment and publication readback. Neither a run status nor a receipt proves all of them. Preserve partial work, and report a hosted result only from hosted readback. |

The established findings, designed-key, Mapping Document, quality and
switch-on decisions remain with their existing owners. No new operator
decision is needed for this reconciliation.

## Traces

- **Routine:** The [retained Ownership proof](23-data-onboarding-generic-verification.md#answer)
  used a pinned, receipted capture and registered specs on disposable
  PostgreSQL 16. Both targets processed two filings; independent reads
  reconciled their stored keys and links. The same capture and identity
  selected zero files and started zero runs on replay. Reuse only that
  bounded proof; report no new provider access, deployment or hosted result.
- **Blocked:** A configured target has no readable capture receipt, as in the
  [scheduler stop case](../../../tests/unit/test_load_jobs.py#L806-L810).
  Hold that target and route the evidence gap to the capture owner; independent
  ready work stays eligible. A provider registry entry, deployed Rules and
  runtime connection do not permit acquisition, force, or a new switch-on.
  A failed required check remains separate from receipt delivery, as the
  [stopped-run proof](47-bookkeeping-generic-verification.md#answer) shows.

These are scoped traces of retained evidence, not a new load, scenario,
catalog write, provider request or deployment.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
