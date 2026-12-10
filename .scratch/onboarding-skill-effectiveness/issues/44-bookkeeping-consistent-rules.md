# bookkeeping: Reconcile shared rules

Type: task
Status: resolved
Priority: P1
Blocked by: 02, 20, 43
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [bookkeeping](../../../skills/bookkeeping/SKILL.md)
Step: 2 of 6
Skill dependencies: data-onboarding
Applicability: Every source's declared execution targets; honor the target's configured grain.

## Question

Which local instructions conflict with or duplicate the repository's authoritative rules, and what should this skill reference?

## Scope and evidence

Audit approval, activation, provider access, secrets, configuration-only work, local proof, test-scenario approval and completion wording against current CLAUDE.md and explicit operator instructions. Keep source-phase details here and shared rules at their existing authoritative home. Record genuine unresolved decisions; do not fabricate operator approval.

Apply the shared rule disposition from the data-platform ticket to this skill's inputs and outputs: an executable run plan, verified step outcomes and recoverable execution state.

Start from skills/bookkeeping/SKILL.md: Required independence, Source registration, Grain, Validate, Recover. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Reconcile shared rules](./02-data-platform-consistent-rules.md); [data-onboarding: Reconcile shared rules](./20-data-onboarding-consistent-rules.md); [bookkeeping: Define one responsibility](./43-bookkeeping-responsibility.md)

Priority rationale: Configured targets must execute with verified recovery.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Inventory the authority, qualification and completion instructions under [Inventory](#inventory), against the shared Platform and Onboarding decisions and the Rules implementation. (2026-12-09 21:37 ET)
- [x] Preserve the existing operator boundaries in [Shared rules](../../../skills/bookkeeping/SKILL.md#shared-rules) and align the run, recovery and specification guides; checked against the retained-path traces. (2026-12-09 21:37 ET)
- [x] Trace the routine and blocked cases under [Traces](#traces); no approval, provider request, live run or switch-on was inferred or performed. (2026-12-09 21:37 ET)
- [x] Publish the scoped guidance in [PR #2540](https://github.com/paulananth/edgartools-platform/pull/2540). Link validation, 198 skill-text checks and 58 control-contract, bundle and ownership checks passed. (2026-12-09 21:38 ET)
- [x] Learning → skill: a frozen digest, verified sample and worker login describe or enable work; none authorizes it. [Shared rules](../../../skills/bookkeeping/SKILL.md#shared-rules) names the authority and the stop. (2026-12-09 21:37 ET)

## Answer

Bookkeeping validates an execution plan, admits worker reports at unit grain
and exposes state for recovery. It does not grant authorization. The run
guide retains the operating owner's scope, provider permissions and Rules
activation gate; it distinguishes worker and Journal evidence by grain
without treating a successful CLI response as completion.

Baseline `b5610e8a9` on `origin/main` contains resolved prerequisites 02, 20
and 43. The installed alias points to the main checkout and its Bookkeeping
entrypoint differs from the baseline. This audit uses the repository copy;
no installed skill or runtime file is changed.

## Inventory

| Concern | Governing home | Disposition |
|---|---|---|
| Execution approval | `CLAUDE.md`, Talking with the operator; Data Operations' run scope | A retained-capture run is not authorized by the version's proof and approval alone; keep the environment, target and bound authorized. Reuse matching validation, not implied consent. |
| Activation and failed proof | `CONTEXT.md`, Rule Activation Approval and Proving Run; [Data Platform hard stops](../../../skills/data-platform/SKILL.md#hard-stops) | The draft-to-active and failed-test overrule text reads like an implemented Bookkeeping approval path. The [current Rules API](../../../edgar_warehouse/rules/db.py#L113-L176) records submissions and saves drafts; neither does activation. Point to the operator's existing gate, preserve the frozen digest for recovery and add no approval option. |
| Provider calls | `CLAUDE.md`, Commits, PRs and secrets; Data Platform hard stops | A live feed declaration and its resolved worklist identify the request; neither authorizes it. Require permission for each provider request. Retained files need no provider access. |
| Secrets and privileges | [Connection setup](../../../skills/data-platform/CONNECTIONS.md) and `CLAUDE.md` | Keep migration-owner and runtime duties separate and use configured private credentials. A credential or grant is not authorization to run. |
| Configuration-only work | [Data Onboarding hard stops](../../../skills/data-onboarding/SKILL.md#hard-stops) and [Bookkeeping independence](../../../skills/bookkeeping/INDEPENDENCE.md) | Configure declared steps and profiles. If a required worker or capability is absent, stop and route the gap; do not change source mapping or insert callbacks in control. |
| Local proof and scenario approval | `CLAUDE.md`, Tests and Shared local data; the [map's scenario gate](../map.md#priority-and-dependency-policy) | Use bounded disposable proof for changed behavior; carry matching evidence. Keep test-scenario approval before new test code. No new scenario or runtime probe is needed for this text reconciliation. |
| Completion and recovery | [Bookkeeping grain](../../../skills/bookkeeping/SKILL.md#grain-how-much-bookkeeping-a-target-uses), [Recovery](../../../skills/bookkeeping/RECOVERY.md) and `CLAUDE.md`, Task checklists | Unit reports and control delivery are not run-grain worker evidence. Use the loader for run-grain continuation and bounded unit claims only at unit grain. Finalizing the control outbox does not clear a producer's separate intents. Keep omitted and unsupported scope incomplete. A broad, uncited qualification assertion grants no completion claim. |

The Mapping Document, findings and designed-key decisions remain with their
owners. No exception, authorization or unresolved policy decision is needed
to align these instructions.

## Traces

- **Routine:** An authorized retained-file target has matching frozen scope
  and validation. Data Operations uses the declared run grain and no `--feed`.
  The loader checks its worker outputs and the run outcome; a run-level success
  supplies no unit reports. The same frozen run can continue under its
  original scope without a new mapping approval, provider request or switch-on.
- **Blocked:** An active feed and a signed-in worker do not supply permission
  for a provider request. Stop before submission; if a required profile or
  frozen input is also missing, name it separately. Do not remove a step,
  exchange the manifest for a different scope or record the run as complete.

These are documentation traces of existing commands and contracts, not new
behavioral proof.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
