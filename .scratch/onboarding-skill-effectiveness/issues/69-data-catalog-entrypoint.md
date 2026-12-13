# data-catalog: Make the entrypoint executable

Type: task
Status: resolved
Priority: P1
Blocked by: 03, 21, 27, 63, 68
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-catalog](../../../skills/data-catalog/SKILL.md)
Step: 3 of 6
Skill dependencies: data-governance, data-onboarding, data-quality
Applicability: Every source's business metadata and steward-facing publication.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: modeled parts, source configuration, governed lineage and quality definitions. Outputs: business metadata and a destination-neutral publication and reconciliation contract. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/data-catalog/SKILL.md: Use the skill that owns the decision, Choose the catalog's own skill, Report publication as separate outcomes. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

Coordinate with [Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md). That ticket remains the owner of its exact text moves; this ticket consumes its result or links any overlap rather than creating a competing implementation.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-onboarding: Make the entrypoint executable](./21-data-onboarding-entrypoint.md); [data-quality: Make the entrypoint executable](./27-data-quality-entrypoint.md); [data-governance: Make the entrypoint executable](./63-data-governance-entrypoint.md); [data-catalog: Reconcile shared rules](./68-data-catalog-consistent-rules.md)

Priority rationale: Business metadata consumes the model, targets and checks.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce an entrypoint that consumes modeled parts, source configuration, governed lineage and quality definitions and yields business metadata and a destination-neutral publication and reconciliation contract. [Start here](../../../skills/data-catalog/SKILL.md#start-here-prepare-a-publication-handoff) names the inputs, selected scope and destination handoff. (2026-12-13 17:46 ET)
- [x] Verify referenced paths and supported commands; retain mandatory stops and discoverability of optional detail. The existing CLI returned JSON with `PENDING` on stderr, and the shared stops precede the new entrypoint. See [Ownership walkthrough](#ownership-walkthrough). (2026-12-13 17:46 ET)
- [x] Walk one applicable example to its handoff without loading unrelated references or repeating another skill's procedure. The [Ownership walkthrough](#ownership-walkthrough) checks the plan and stops at the destination owner; no operation is inferred from the plan. (2026-12-13 17:46 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2660); offline CLI walkthrough, local links, skill size, checklist, timestamps and whitespace passed. (2026-12-13 17:47 ET)
- [x] Learning → skill: [Start here](../../../skills/data-catalog/SKILL.md#start-here-prepare-a-publication-handoff) separates the whole-root plan from its scoped review and the destination handoff; verified by the offline Ownership command. (2026-12-13 17:46 ET)

## Answer

[Start here](../../../skills/data-catalog/SKILL.md#start-here-prepare-a-publication-handoff)
takes approved modeled parts and vocabulary, checked Rules, the governed
path and gaps, and quality definitions. It names a destination-independent
inventory and its confirmation criteria before comparing the scoped
projection. Pass only that scope, the configuration and destination
versions, and the uncovered claims to the destination owner. Missing
inputs stay with their owners; missing authorization stops writes and
missing evidence stops a confirmation claim.

The shared hard stops stay above the entrypoint. The existing model,
fact-evidence, source-trace, qualification and adapter references are
selected only when their topic arises. No reference split or runtime
change is required. The exact business-meaning moves remain with
[Move the business-meaning passages out of the openmetadata skill](../../catalog-skill-routing/issues/02-move-business-meaning-out-of-the-openmetadata-skill.md).

### Ownership walkthrough

Use the [Ownership source contract](../../../arks/finance/sources/sec.ownership/source.yaml),
[quality definition](../../../arks/finance/sources/sec.ownership/quality.yaml),
and the [retained model and metadata trace](67-data-catalog-responsibility.md#ownership-trace).
The [governed output proof](65-data-governance-generic-verification.md#answer)
supplies the Silver and Journal path without repeating the load or the
governance trace. The expected scope is the Person reporting-owner dataset,
Company issuer master, `EMPLOYED_BY` vocabulary, the named
`legal_name_present` check, and the `land_owner` output associations.

The console-script target `bezalel.cli:main` ran
`bezalel rules catalog plan --root install/rules` in loopback Hatchet
run `83da4220-d103-4569-a7fb-3d5b2c5da22c`, with network access denied
inside the CLI process. Three selected assembled inputs matched their
repository files. The command exited zero, emitted the whole Rules root
as JSON, and reported `PENDING` and “Nothing was sent.” The scoped review
matched two domain memberships, one relationship type asset, one check
definition and two `land_owner` output edges; the plan asserted no
relationship facts.

Hand those configured requirements and the existing evidence limits to
[OpenMetadata](../../../skills/openmetadata/SKILL.md). `PENDING` describes
this invocation, not the prior publication's state. Claim no new native
readback, result or execution. No provider request, source validation run,
test scenario, catalog write or unrelated adapter procedure was needed.

Repository baseline `afbbcc456`; the installed entrypoint and portability
reference differ, while the model reference matches. The walkthrough used
the repository entrypoint and CLI. Access audit: not applicable; no role,
login, grant, credential, connection or audited setting changed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
