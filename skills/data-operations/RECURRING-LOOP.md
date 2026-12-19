# Operate the recurring loop

Part of the `data-operations` skill: [SKILL.md](SKILL.md) says when to read this.

## Operate the recurring loop

1. **Inventory and readiness.** Account for the entire declared delivery and its
   acquisition completion evidence, expected/available file counts and receipt
   hashes. Check approved processing versions and required references. An existing
   folder or timestamp alone cannot establish downloaded-and-ready status. Let
   independent ready sources proceed when another source is delayed; hold only
   genuinely dependent work. Never start acquisition to resolve a missing delivery.
2. **Changes.** Compare with the last verified inventory and consult the Change
   Journal under the actual processing identity. Distinguish new bytes, changed
   rules/shared inputs, suspected renames and schema drift using the Edgar Intelligence daily-run runbook. Route
   new feeds to [data-onboarding](../data-onboarding/SKILL.md), shape/meaning changes
   to [data-profiling](../data-profiling/SKILL.md), and existing rule changes to
   [refining-rules](../refining-rules/SKILL.md). Routine deliveries reuse applicable
   qualification and approval; missing version evidence is reconciled, not invented.
3. **Size the work.** Measure usable CPU, memory, disk, database connection budget
   and competing work at the actual execution host/container. Fit the load into
   the window (**Load a capture**) before choosing `--bundles`. Use prior verified measurements and current supported bounds to choose
   concurrency and bundle size.
   Unknown estimates start conservatively; exhausted
   resources wait. Size divides the whole backlog into work, never drops records.
   A proof is not this step: [Choose the cheapest proof](../mdm-engineering/SKILL.md#choose-the-cheapest-proof)
   stops once every new case is shown. A load still takes every file.
4. **Submit or resume.** Run `bezalel load` (**Load a capture**): it
   resumes an open run before submitting. Underneath, use [Bookkeeping run](../bookkeeping/RUN.md) and
   [recovery](../bookkeeping/RECOVERY.md) for the existing task protocol. Keep the
   source-owned steps, original input/rule/reference/runtime pins and authoritative
   leases. Run declared local prerequisites only through supported approved paths.
   A preferred `after` order does not pull another source into this run. When
   the task is one source at a time, use [Operate an onboarded source](SKILL.md#operate-an-onboarded-source)
   and finish that run before the next source. Missing common-command support
   remains a blocker, not permission to invent source-specific orchestration.
5. **Work.** Each worker checks its own units. Adjust dispatch
   between invocations within supported limits as capacity changes. Changing a
   frozen contract or input requires new work; preserve the existing run. Inspect
   progress, contention, failures and pending events with bounded queries. Use
   [Change Journal](../change-journal/SKILL.md) for receipts/delivery recovery through
   the producer that owns the outbox, never direct edits to journal or run state.
6. **Close or hand off.** Apply [completion evidence by grain](../bookkeeping/RUN.md#verify-or-continue).
   Account for selected, skipped, processed and refused work. Reconcile exact
   MDM and Silver outcomes where applicable against separate stored readback;
   verify required checks and Journal acknowledgment. For a recorded target,
   unchanged replay selects zero new files and starts no run. Report missing
   evidence and blockers with the run ID and next owner.

For a monitoring request, check every 30 minutes and exit on completion,
blockage, cancellation or the deadline. A quiet interval sends no message.
At expiry retain resumable state and report the next action.

### Schedule a recurring load

A schedule repeats steps 1 to 6 above; it adds no step of its own.

- **What may be scheduled.** A `load` of files that are already captured. A
  scheduled run never starts acquisition and never makes a provider request. A
  schedule that would fetch is a different job: it needs the operator's
  permission for that request, recorded in the schedule itself with the words
  and the time.
- **Where it runs.** On the machine that holds the store, because the load
  needs the store's connection files. The agent runtime's scheduler can run a
  session-bound interval there; a hosted routine reaches only a hosted store.
  A hosted load writes MDM, RDM and Silver to Snowflake-hosted Postgres; Snowflake
  reads them only through the managed mirror. `--stores` selects connections, not an
  environment by itself: verify they target the requested hosted stores before
  planning or loading. See [AWS and Snowflake
  operations](../aws-snowflake-operations/SKILL.md#data-layers).
- **What one scheduled run does.** Read `profile_load.py progress` first.
  The configured loader finishes matching open runs before submitting new work.
  Report runs that cannot continue with their blocker; never repin them.
  Report `progress`, `failures` and `quality` as counts and times, no values.
- **How it ends.** Every schedule carries a deadline and an exit for each
  outcome: complete, blocked, cancelled, deadline. A quiet interval sends no
  message; a failure or a finished bundle does. At the deadline it keeps the run
  resumable and reports the next action.
- **Who owns it.** The schedule names the source, the capture folder, the store,
  the interval and the deadline in its own prompt, so the next agent can read,
  change or stop it without asking.
