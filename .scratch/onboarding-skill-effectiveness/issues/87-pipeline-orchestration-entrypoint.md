# pipeline-orchestration: Make the entrypoint executable

Type: task
Status: resolved
Priority: P3
Blocked by: 03, 45, 51, 57, 86
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [pipeline-orchestration](../../../skills/pipeline-orchestration/SKILL.md)
Step: 3 of 6
Skill dependencies: data-operations, bookkeeping, change-journal
Applicability: Conditional: onboarding includes a recurring timer, dependency sequence or start/stop deployment.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: verified runnable targets, declared dependencies, schedule requirements and authorized deployment scope. Outputs: reviewed orchestration configuration, verified lifecycle behavior and rollback instructions. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/pipeline-orchestration/SKILL.md: Establish the runnable pipeline, Keep execution ownership intact, Prove and operate. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [bookkeeping: Make the entrypoint executable](./45-bookkeeping-entrypoint.md); [change-journal: Make the entrypoint executable](./51-change-journal-entrypoint.md); [data-operations: Make the entrypoint executable](./57-data-operations-entrypoint.md); [pipeline-orchestration: Reconcile shared rules](./86-pipeline-orchestration-consistent-rules.md)

Priority rationale: Scheduling follows a verified runnable source.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce an entrypoint that consumes verified runnable targets, declared dependencies, schedule requirements and authorized deployment scope and yields reviewed orchestration configuration, verified lifecycle behavior and rollback instructions. [Start here](../../../skills/pipeline-orchestration/SKILL.md#start-here-plan-dispatch-and-lifecycle) names the inputs, disabled plan, rollback handoff and evidence boundary. (2026-12-17 20:28 ET)
- [x] Verify referenced paths and supported commands; retain mandatory stops and discoverability of optional detail. Current CLI help, configured names and the ordered dependency closure passed; missing selection refused before dispatch. See [the walkthrough](#offline-dependency-walkthrough). (2026-12-17 20:28 ET)
- [x] Walk one applicable example to its handoff without loading unrelated references or repeating another skill's procedure. The [GLEIF closure](#offline-dependency-walkthrough) yielded the reviewed dependency input and stopped before readiness requalification or deployment. (2026-12-17 20:28 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Make the orchestration entrypoint executable](https://github.com/paulananth/edgartools-platform/pull/2807) opened with the offline CLI walkthrough, scoped links, skill size, tracker, timestamps and whitespace checked. (2026-12-17 20:30 ET)
- [x] Fix the installed-bundle command path rejected by [CI](https://github.com/paulananth/edgartools-platform/actions/runs/50201782967/job/154824827298). `test_doctor_passes_from_the_installed_bundle` exited 1; `test_doctor_names_a_command_no_skill_may_write` returned an extra checkout-only command. The local bundle validator reproduced that rejection and reported zero unresolved entries with the skill-relative command; the offline closure and refusal still passed. (2026-12-17 20:41 ET)
- [x] Learning → skill: [Start here](../../../skills/pipeline-orchestration/SKILL.md#start-here-plan-dispatch-and-lifecycle) identifies the offline closure as valid configuration evidence, not a due-work selector or permission to launch. Verified by the current CLI and the handoff trace. (2026-12-17 20:28 ET)

## Answer

[Start here: plan dispatch and lifecycle](../../../skills/pipeline-orchestration/SKILL.md#start-here-plan-dispatch-and-lifecycle)
takes a qualified target, frozen Rules and input identity, declared waits,
schedule requirements and authorized platform scope. The offline commands
produce a named inventory and ordered dependency list. Check those against
the declaration, record a disabled plan and exact rollback scope, then hand
off to the platform owner only for an authorized lifecycle action.
Return observed lifecycle evidence separately from definition checks,
authorization, and verified source execution.

Use the existing execution owners and [AWS reference](../../../skills/pipeline-orchestration/references/aws-execution.md)
when the selected platform needs them. There is no new command, schema,
or implied recurring timer. Keep an unsupported lifecycle action disabled
and name its owner. The shared hard stops stay before the first command.

### Offline dependency walkthrough

The [finance load jobs](../../../arks/finance/rules/load-jobs.finance.yaml#L609-L623)
declare that GLEIF mastering waits for both Company paths and the GLEIF
subfund pairs. Selected assembled inputs were stale in the new worktree.
The local `bezalel ark assemble` rebuilt them; the assembled finance load
jobs then matched the tracked configuration byte for byte.

- The checkout script's `--help` exposed `--list`, `--closure`, and
  `--subpipelines`; `--list` included all four relevant names.
- `python skills/data-operations/scripts/load_jobs.py --closure --subpipelines gleif`
  returned `{"steps":["company","company-named","gleif-pairs","gleif"]}`.
- `--closure` without a selected subpipeline refused with exit 2. The CLI
  processes could not open network sockets or launch child processes, and
  they did not use capture, store, or log directories. No local Hatchet
  container was running; the walkthrough ran directly.

Hand the ordered dependency input to the orchestration owner for a
**disabled** proposal, with Data Operations as the next owner to verify
readiness for the intended environment. If subsequently authorized, hand
the selected definition, switch-on scope and rollback target to the
platform owner. No current readiness, active timer, deployment, provider
request, execution, stop or rollback was claimed or run.

Repository baseline `3389dfd41`; the installed entrypoint and AWS reference
both differed. Only repository guidance changed. Access audit: not
applicable; no role, login, grant, credential, connection or audited setting
changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
