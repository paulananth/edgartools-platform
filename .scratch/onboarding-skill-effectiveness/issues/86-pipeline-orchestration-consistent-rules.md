# pipeline-orchestration: Reconcile shared rules

Type: task
Status: resolved
Priority: P3
Blocked by: 02, 44, 50, 56, 85
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [pipeline-orchestration](../../../skills/pipeline-orchestration/SKILL.md)
Step: 2 of 6
Skill dependencies: data-operations, bookkeeping, change-journal
Applicability: Conditional: onboarding includes a recurring timer, dependency sequence or start/stop deployment.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: reviewed orchestration configuration, verified lifecycle behavior and rollback instructions.

Start from skills/pipeline-orchestration/SKILL.md: Establish the runnable pipeline, Keep execution ownership intact, Prove and operate. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [bookkeeping: Reconcile shared rules](./44-bookkeeping-consistent-rules.md); [change-journal: Reconcile shared rules](./50-change-journal-consistent-rules.md); [data-operations: Reconcile shared rules](./56-data-operations-consistent-rules.md); [pipeline-orchestration: Define one responsibility](./85-pipeline-orchestration-responsibility.md)

Priority rationale: Scheduling follows a verified runnable source.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory each duplicated or conflicting instruction with its authoritative source and proposed disposition. [Inventory](#inventory) covers shared gates and distinct lifecycle evidence. (2026-12-17 20:13 ET)
- [x] Align the local phase with the shared rule decision while preserving explicit operator boundaries. The [runnable-pipeline gate](../../../skills/pipeline-orchestration/SKILL.md#establish-the-runnable-pipeline), [proof steps](../../../skills/pipeline-orchestration/SKILL.md#prove-and-operate) and [AWS guidance](../../../skills/pipeline-orchestration/references/aws-execution.md) keep their owners and authorization separate. (2026-12-17 20:13 ET)
- [x] Trace a routine path and a blocked path; confirm no new approval, provider access or switch-on authority was inferred. Reviewed both [traces](#traces) against retained evidence and current owner guidance; no operation ran. (2026-12-17 20:13 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Reconcile orchestration’s shared authorization and proof rules](https://github.com/paulananth/edgartools-platform/pull/2804) opened with scoped links, skill size, checklist, timestamps and whitespace checked. (2026-12-17 20:14 ET)
- [x] Learning → skill: [Prove and operate](../../../skills/pipeline-orchestration/SKILL.md#prove-and-operate) separates local proof, hosted authorization and active timer state. Verified against both traces and the existing hosted deployment boundary. (2026-12-17 20:13 ET)

## Answer

Inherit the shared stops from [Data Platform](../../../skills/data-platform/SKILL.md#hard-stops),
[Data Onboarding](../../../skills/data-onboarding/SKILL.md#hard-stops)
and the owning phase. Orchestration supplies reviewed timer and dependency
configuration, verification of the selected lifecycle, and a scoped rollback
handoff. Authorization, plan validation, lifecycle readback, and source-run
completion are independent facts. Keep untested or unsupported behavior open.

### Inventory

| Local instruction or gap | Authoritative home and disposition |
| --- | --- |
| Configuration, qualification, deploy and a named target stood beside permission to switch on. | [Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops) and [Rules terminology](../../../CONTEXT.md#language). Keep the exact timer disabled until the operator authorizes switch-on. Rules activation and source-run authority remain separate. A routine check within existing scope creates no new approval. |
| A schedule names when work is due; a capture, provider registry entry or workflow cannot authorize a request. | [Platform provider gate](../../../skills/data-platform/SKILL.md#hard-stops) and [Operations shared rules](../../../skills/data-operations/SKILL.md#shared-rules). Use retained inputs first; keep acquisition blocked without permission for the request. |
| Platform role and credential mechanics duplicated or implied generic workflow permission. | [Connection duties](../../../skills/data-platform/CONNECTIONS.md#database-connections-and-duties) and [AWS access identities](../../../skills/aws-snowflake-operations/SKILL.md#access-identities-read-only-first). Use configured references and publish no values; a usable credential is not grant of action scope. |
| A missing workflow builder or worker invited manual rollout or source-specific logic. The AWS reference obscured the difference between Terraform validation and deployment. | [Onboarding configuration-only gate](../../../skills/data-onboarding/SKILL.md#hard-stops) and the [committed hosted workflow](../../../infra/terraform/load-machine/main.tf#L449-L462). Use the owner's authorized deployment path; the checked-in definition supports deployment, but validation and plan do not apply it. Route unsupported behavior to its owner. |
| The local proof and hosted run were written as a single required path. | [Testing](../../../skills/testing/SKILL.md) and the [scenario gate](../map.md#priority-and-dependency-policy). Reuse matching scoped evidence; get requested scenario approval before new test code or execution. An emulator checks its own scope; use a separately authorized hosted proof, never a production run as a test. |
| Restart and removal language could imply authority from status or a stopped worker. | [Bookkeeping recovery](../../../skills/bookkeeping/RECOVERY.md) and [Operations recovery](../../../skills/data-operations/SKILL.md#decisions-artifacts-and-handoffs). Preserve frozen inputs, durable receipts and existing retry ownership. Record exact rollback and removal scope and verify both workflow and compute state. |
| Definition validation, a terminal execution and a durable receipt might be reported as one result. | [Bookkeeping verification](../../../skills/bookkeeping/RUN.md#verify-or-continue) and [Journal receipt recovery](../../../skills/change-journal/SKILL.md#recover-delivery). Report lifecycle readback separately from required checks, receipt verification and independent stored results. |

### Traces

- **Routine:** For an already authorized unchanged scope, use the
  reviewed inputs and retained evidence. The
  [responsibility traces](85-pipeline-orchestration-responsibility.md#boundary-traces)
  show preparation without dispatch and recovery of the same frozen run.
  Report the applicable checked stage; neither action requires repeating
  a source load to reconfirm it, or grants a new switch-on.
- **Blocked:** A local definition check passes, but hosted timer approval
  and a required capture receipt are missing. Leave the timer disabled.
  Have Data Operations route the receipt blocker, as in its
  [retained blocked trace](56-data-operations-consistent-rules.md#traces).
  Do not query the provider, invent a worker, provision a timer, or treat
  a cloud execution/receipt as verified completion.

No new operator decision was needed for this guidance reconciliation.
No timer, platform, provider or source operation ran. Access audit:
not applicable; no role, login, grant, credential, connection or audited
setting changed. Repository baseline `84951f1ed`; the installed entrypoint
differed, and the AWS reference matched before the edit.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
