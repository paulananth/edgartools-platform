# data-onboarding: Make the entrypoint executable

Type: task
Status: resolved
Priority: P0
Blocked by: 03, 15, 20, 27
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-onboarding](../../../skills/data-onboarding/SKILL.md)
Step: 3 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Every new source or new kind; live-source revisions route to refining-rules.

## Question

What is the shortest sufficient entrypoint for a reader to perform this phase correctly using existing supported commands?

## Scope and evidence

Keep the entrypoint focused on applicability, prerequisites, exact supported commands, expected outputs, next owner and stop conditions. Inputs: reusable findings, model decisions, existing engine capabilities and declared publication facts. Outputs: checked source configuration, target registration, quality configuration, Mapping Documents and a handoff record. Open optional references only when needed; do not move a hard stop out of the required reading path.

Check existing splits before proposing another move; line count alone is not a completion measure.

Start from skills/data-onboarding/SKILL.md: Modes in order, The files are the rules, metadata, check and load; MAP.md and TARGETS.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

The prior split is recorded in [The data-onboarding skill is split behind pointers](../../rebuild-priorities/issues/215-split-the-data-onboarding-skill.md); inspect current references before repeating it.

## Prerequisites

[data-platform: Make the entrypoint executable](./03-data-platform-entrypoint.md); [data-modeling: Make the entrypoint executable](./15-data-modeling-entrypoint.md); [data-onboarding: Reconcile shared rules](./20-data-onboarding-consistent-rules.md); [data-quality: Make the entrypoint executable](./27-data-quality-entrypoint.md)

Priority rationale: A complete configured source is the primary deliverable.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Produce the staged entrypoint; its [route](../../../skills/data-onboarding/SKILL.md#modes-in-order) names required evidence, configuration artifacts, registration, quality, the Mapping Document and the handoff. (2026-12-08 21:17 ET)
- [x] Verify paths, supported commands and stop conditions; link and heading validation, 198 genericity and skill-text checks, 16 CLI/guide/ownership/portability checks, and the scoped Ownership `rules check` and `rules mapdoc check` passed. (2026-12-08 21:17 ET)
- [x] Walk the [retained Ownership example](#retained-evidence-walkthrough) to the Data Operations handoff; distinguish its retained load evidence and gaps from the current offline checks. (2026-12-08 21:17 ET)
- [x] Publish the scoped change in [PR #2521](https://github.com/paulananth/edgartools-platform/pull/2521), backed by the focused checks above. (2026-12-08 21:18 ET)
- [x] Learning → skill: [Modes, in order](../../../skills/data-onboarding/SKILL.md#modes-in-order) links detail at the corresponding phase or target; cite each artifact at the handoff and do not use offline checks as load evidence. Verified by the retained walkthrough. (2026-12-08 21:17 ET)

## Answer

[Modes, in order](../../../skills/data-onboarding/SKILL.md#modes-in-order) gives each stage a required input, observable output and next owner. Required stops stay ahead of the route. The route links to the existing mapping, target, proof and handoff procedures at their point of use; the optional workflow guide is local and read-only. Scoped Mapping Document verification uses `rules mapdoc check --only <source>` (or the new kind), and catalog publication goes to Data Catalog only when in scope. No runtime code, load permissions or approvals change.

The branch starts from `origin/main` at `3922c7acf`, with blockers 03, 15, 20 and 27 resolved. The installed alias points to the main checkout and differed from that baseline; the installed copy and main checkout were not edited. The existing split remains the detail boundary.

## Retained evidence walkthrough

For the retained [SEC Ownership source](../../onboarding/sec.ownership/onboarding-log.md), use its recorded part decisions and delivery facts to route the reporting owner and issuer links to MDM, the existing transaction-code pin to RDM, and owner and position facts to Silver. Do not reprofile an unchanged approved input, publish a new code-set version for that pin, or acquire a new delivery. The public record summarizes decisions but does not prove approval of any private findings; a fresh onboarding would stop without that evidence.

Trace the configured [source and target declarations](../../../sources/sec.ownership/source.yaml), [quality mapping](../../../sources/sec.ownership/quality.yaml), [Silver owner spec](../../../sources/sec.ownership/silver-owner.yaml), [Silver position spec](../../../sources/sec.ownership/silver-line.yaml) and [review workbook](../../../sources/sec.ownership/MAPPING.xlsx) to the [local-proof record](../../onboarding/sec.ownership/onboarding-log.md#local-proof). That record shows nine retained files per declared local target and zero on the unchanged Silver replay. At handoff, carry the configuration, evidence for the registered destinations and capture provenance, and keep unavailable evidence open. Do not infer an MDM zero-work replay, full daily coverage, or a fresh approval from this trace. It needs neither business catalog publication nor hosted operations.

If an input format has no supported reader, record the refusal and route the capability gap before mapping or proof for that part. An export may inform discovery but cannot qualify the original format. Neither a declared reader nor an offline check supplies missing approval or load evidence.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
