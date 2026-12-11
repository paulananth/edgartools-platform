# change-journal: Reconcile shared rules

Type: task
Status: resolved
Priority: P1
Blocked by: 02, 44, 49
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [change-journal](../../../skills/change-journal/SKILL.md)
Step: 2 of 6
Skill dependencies: bookkeeping
Applicability: Every source whose processing or publication produces journal events and delivery receipts.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: durable event and receipt evidence plus a truthful delivery status.

Start from skills/change-journal/SKILL.md: Skipping and forcing, Required independence, Validate, Recover delivery. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [bookkeeping: Reconcile shared rules](./44-bookkeeping-consistent-rules.md); [change-journal: Define one responsibility](./49-change-journal-responsibility.md)

Priority rationale: Producer completion and delivery evidence must remain distinct.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory duplicated or conflicting instructions under [Inventory](#inventory), against `CLAUDE.md` and the owning shared guides. (2026-12-10 21:33 ET)
- [x] Align the [Journal's shared rules](../../../skills/change-journal/SKILL.md#shared-rules) and [contract](../../../skills/change-journal/SPEC.md) with the authority inventory while preserving the producer and operator boundaries. (2026-12-10 21:33 ET)
- [x] Trace the routine and blocked cases under [Traces](#traces) using retained evidence; no approval, provider access or switch-on was inferred. (2026-12-10 21:33 ET)
- [x] Publish the scoped change in [Reconcile Change Journal authority and receipt rules](https://github.com/paulananth/edgartools-platform/pull/2581). Local Hatchet passed 11 independence, bundle, ownership and receipt/recovery checks, including both disposable PostgreSQL cases; 199 documentation checks and 45 local link checks passed. (2026-12-10 21:35 ET)
- [x] Learning → skill: [Result](../../../skills/change-journal/SKILL.md#result) keeps exact envelopes in the authorized record and reports delivery, owner and blockers separately from producer completion. Verified against the receipt and recovery traces. (2026-12-10 21:33 ET)

## Answer

The Journal returns exact durable receipts or a pending or blocked delivery
status. The owner of the producer's work retains its permissions, evidence
and recovery decisions. The audit uses the repository snapshot `fd67372b1`;
the installed Change Journal entrypoint differs and was not changed.

## Inventory

| Concern | Authoritative home | Disposition |
| --- | --- | --- |
| Execution approval and deployment | `CLAUDE.md`, Talking with the operator; [Data Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops); [AWS operations](../../../skills/aws-snowflake-operations/SKILL.md) | Store qualification and previously verified delivery describe evidence, not the scope of permission. Apply only the authorized Journal migration; route feed promotion to the owning workflow. No Journal-only rollout or new approval path. |
| Rules proof and activation | `CONTEXT.md`, Rule Activation Approval and Proving Run; Data Platform hard stops | The Rules store can hold proof, approval and activation evidence; the operator owns switch-on. Registration and immutable receipts confer no approval. |
| Provider access | `CLAUDE.md`, Commits, PRs and secrets; Data Platform hard stops | Preserve the producer's pre-request gate and lease check. A feed declaration or `capture.authorized` event does not authorize a provider request. Recover exact recorded intent, not source acquisition. |
| Secrets and public evidence | `CLAUDE.md`, Commits, PRs and secrets; [Connection duties](../../../skills/data-platform/CONNECTIONS.md#database-connections-and-duties); [Data Onboarding hard stops](../../../skills/data-onboarding/SKILL.md#hard-stops) | Keep migration and runtime duties distinct. Inspect exact envelopes in the authorized record; public reports use counts and invented values, not private identifiers, credentials or envelope destinations. |
| Configuration-only work | Data Onboarding hard stops; [Journal independence](../../../skills/change-journal/INDEPENDENCE.md) | Preserve the generic envelope. A missing producer capability goes to its owner; never insert a source-specific callback or borrow another store's connection. |
| Local proof and scenario approval | `CLAUDE.md`, Tests and Shared local data; [Testing](../../../skills/testing/SKILL.md); the [scenario gate](../map.md#priority-and-dependency-policy) | Carry matching evidence. Changed behavior qualifies on a disposable store at the selected scope; new test code requires scenario approval. This reconciliation adds no runtime change or scenario code. |
| Completion and truthful delivery | [Bookkeeping verification by grain](../../../skills/bookkeeping/RUN.md#verify-or-continue); [Journal recovery](../../../skills/change-journal/SKILL.md#recover-delivery) | Receipt readback proves bytes and identity. Exit 3 preserves a pending delivery or reports a delivery error; exit 0 is not completion of the producer's run or proof of all worker checks. |

No unresolved policy decision or additional operator authorization was needed
to reconcile these instructions.

## Traces

- **Routine:** For an already authorized Bookkeeping control outbox replay,
  retry the committed envelope at the original Journal destination. The
  [exact-retry case](../../../tests/integration/test_change_journal_postgres.py)
  reads the original receipt back. Bookkeeping acknowledges verified delivery;
  Data Operations verifies run completion separately. No source work,
  provider permission, mapping approval or switch-on follows from this receipt.
- **Blocked:** If the Journal is unavailable, the
  [bounded recovery case](../../../tests/integration/test_change_journal_postgres.py)
  returns exit 3 with one pending delivery. Leave the original intent and
  fence intact; send the availability blocker to its owner. Different content
  under an existing event key also remains blocked. A login, feed declaration
  or retained authorization receipt does not allow a new provider request,
  an invented event or a restart of the producer's business work.

These are document traces grounded in existing disposable test cases, not a
new operational run or deployed qualification.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
