# change-journal: Make the entrypoint executable

Type: task
Status: resolved
Priority: P1
Blocked by: 03, 45, 50
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [change-journal](../../../skills/change-journal/SKILL.md)
Step: 3 of 6
Skill dependencies: bookkeeping
Applicability: Every source whose processing or publication produces journal events and delivery receipts.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: producer event identity, source and content fingerprints, processing identity and delivery destination. Outputs: durable event and receipt evidence plus a truthful delivery status. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/change-journal/SKILL.md: Skipping and forcing, Required independence, Validate, Recover delivery. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [bookkeeping: Make the entrypoint executable](./45-bookkeeping-entrypoint.md); [change-journal: Reconcile shared rules](./50-change-journal-consistent-rules.md)

Priority rationale: Producer completion and delivery evidence must remain distinct.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce an entrypoint from exact producer identity, processed-file fingerprints and the authorized destination to receipt and delivery evidence. Verified against the [entrypoint](../../../skills/change-journal/SKILL.md#start-here-verify-a-receipt-or-recover-delivery) and existing command definitions. (2026-12-11 06:14 ET)
- [x] Verify referenced paths and supported commands; keep shared stops, recovery independence and optional modes. Verified the route against the Journal and application CLI registrations. (2026-12-11 06:14 ET)
- [x] Walk the retained Ownership receipts to their Data Operations handoff under [Answer](#answer), without a producer rerun or unrelated references. (2026-12-11 06:14 ET)
- [x] Publish the entrypoint in [Give Change Journal a verified receipt and delivery entrypoint](https://github.com/paulananth/edgartools-platform/pull/2584). Eleven focused checks through local Hatchet (including the two disposable CLI cases), 199 documentation checks and 35 local links passed. (2026-12-11 06:16 ET)
- [x] Learning → skill: [Start here](../../../skills/change-journal/SKILL.md#start-here-verify-a-receipt-or-recover-delivery) separates bounded receipt inspection, exact verification and producer recovery. The retained processed-file case and CLI acceptance cases distinguish all three. (2026-12-11 06:14 ET)

## Answer

The [Journal entrypoint](../../../skills/change-journal/SKILL.md#start-here-verify-a-receipt-or-recover-delivery)
matches the original identity, destination and duty; inspects or verifies
durable evidence; and routes only committed delivery to its producer. It
keeps the existing ownership, contract and independence guides. The
repository baseline is `583a0b3d5`. The installed entrypoint differs from
that snapshot and was not changed.

### Retained example — two processed-file receipts

The [Ownership Silver recovery proof](47-bookkeeping-generic-verification.md#answer)
recorded two invented Form 4 files in disposable PostgreSQL 16 after the
same frozen run finished. Match the retained `change-propagation`
producer, root and exact processed-file identifiers: source `sec.ownership`,
file keys, content SHA-256 and the loader's frozen processing identity for
the `silver` target. Use the original Journal destination. The proof
matched both keys by exact lookup; no bounded page or status total was
used as proof of absence.

The handoff is **two exact processed-file matches** to Data Operations,
together with its separately verified run outcome and Silver keys. These
file events do not belong to Bookkeeping's control outbox, so do not run
outbox recovery. A receipt does not prove worker-check coverage,
grant provider permission or qualify a deployment. This is a walkthrough
of recorded evidence, not a new source run.

### Command checks

The [Journal CLI](../../../edgar_warehouse/change_journal/cli.py) registers
`status`, bounded `events` and receipt-file `verify`; `verify` returns the
verified receipt, not a completeness verdict. The
[application wrapper](../../../edgar_warehouse/application/journal_recovery.py)
alone registers `recover bookkeeping`, with one run and a batch bound.
Existing PostgreSQL CLI cases exercise inspection and verification,
pending delivery on outage and successful replay. The retained Ownership
proof used lookup, not this CLI inspection sequence.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
