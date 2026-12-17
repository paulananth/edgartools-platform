# openmetadata: Make the entrypoint executable

Type: task
Status: resolved
Priority: P2
Blocked by: 03, 69, 74
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [openmetadata](../../../skills/openmetadata/SKILL.md)
Step: 3 of 6
Skill dependencies: data-catalog
Applicability: Conditional: OpenMetadata is the configured catalog destination.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: the business catalog contract, configured instance and private credential-variable names. Outputs: published native objects, readback reconciliation and separate status for each publication family. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/openmetadata/SKILL.md: Readback and reconciliation traps, Operator outcome report, Pipeline execution boundary. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-catalog: Make the entrypoint executable](./69-data-catalog-entrypoint.md); [openmetadata: Reconcile shared rules](./74-openmetadata-consistent-rules.md)

Priority rationale: Conditional destination adapter consumes catalog expectations.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce an entrypoint that consumes the business catalog contract, configured instance and private credential-variable names and yields published native objects, readback reconciliation and separate status for each publication family. [Start here](../../../skills/openmetadata/SKILL.md#start-here-project-and-confirm-the-catalog) routes plan, authorized writes, independent readback and handoff. (2026-12-16 19:59 ET)
- [x] Verify referenced paths and supported commands; retain mandatory stops and discoverability of optional detail. The current console CLI advertised the four catalog actions and evidence options; an offline plan succeeded and a check with no credentials stopped before publish or readback. [Walkthrough](#ownership-walkthrough). (2026-12-16 19:59 ET)
- [x] Walk one applicable example to its handoff without loading unrelated references or repeating another skill's procedure. The [Ownership walkthrough](#ownership-walkthrough) reused the approved contract and reported what was configured, not sent or confirmed. (2026-12-16 19:59 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Make the OpenMetadata catalog entrypoint executable](https://github.com/paulananth/edgartools-platform/pull/2778) opened with offline CLI, scoped links, skill size, checklist, timestamps and whitespace verified. (2026-12-16 20:00 ET)
- [x] Learning → skill: [Start here](../../../skills/openmetadata/SKILL.md#start-here-project-and-confirm-the-catalog) distinguishes whole-root publish scope from the reviewed subset and a plan-only result from destination evidence. Verified by the offline plan and missing-connection stop. (2026-12-16 19:59 ET)

## Answer

[Start here: project and confirm the catalog](../../../skills/openmetadata/SKILL.md#start-here-project-and-confirm-the-catalog)
takes the Data Catalog contract and matching assembled Rules revision.
Plan is offline; connected work binds the intended instance and version
using the private credential variables; publication requires authorization
for the whole affected scope and readback confirms only what it checked.
Return separate plan, send and readback outcomes to Data Catalog. Pipeline
status and quality results use their own commands and verified inputs.

Shared write stops stay before the first command. Reuse the existing
readback, connection, status and result references on their corresponding
paths; targeted lineage GETs are with readback. No runtime changes or
new guide split. The exact semantic text moves remain with
[Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).

### Ownership walkthrough

Use the approved inputs and expected scope in
[Data Catalog's Ownership walkthrough](69-data-catalog-entrypoint.md#ownership-walkthrough).
The local Rules assembly in this worktree was stale for the selected
source files, so `bezalel ark assemble` rebuilt it; the source and quality
files then matched the checkout. The checkout's `bezalel.cli:main` ran
with no network sockets and no catalog credentials, using an existing
engine environment with matching crate sources. It reported:

- `rules catalog --help`: `plan`, `publish`, `check`, `status` and the
  `--root`, `--results`, `--bookkeeping-run` options.
- `rules catalog plan --root install/rules`: exit zero, whole-root JSON,
  `PENDING` and nothing sent. The reviewed subset matched two domain
  memberships, the Person glossary term and the configured check with its
  `exception` action; the plan did not emit domain lineage.
- `rules catalog check --root install/rules`: exit 2 at configuration
  without credentials; send and readback both `not_run`.

Hand the planned native inventory and unverified dimensions to Data
Catalog. The [retained native proof](71-data-catalog-generic-verification.md#answer)
is evidence for its own revision and dimensions, not a current-revision
readback, execution result or permission to publish. No new catalog
readback, publication, load, provider request or lifecycle action ran.

Baseline `4fabb44ab`; installed readback and local-server guides matched the
repository, and the installed entrypoint differed. Only the repository
guide was changed. Access audit: not applicable; no role, login, grant,
credential, connection or audited setting changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
