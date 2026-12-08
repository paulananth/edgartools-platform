# data-onboarding: Define one responsibility

Type: task
Status: resolved
Priority: P0
Blocked by: 01, 13, 25
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-onboarding](../../../skills/data-onboarding/SKILL.md)
Step: 1 of 6
Skill dependencies: data-modeling, data-quality
Applicability: Every new source or new kind; live-source revisions route to refining-rules.

## Question

Which decisions and artifacts belong here, and which must be handed to another skill?

## Scope and evidence

Establish this boundary: Turn the modeled parts into configured readers, Dataset Contracts, quality mappings, target declarations and steward artifacts.

Inventory existing instructions against the neighboring owners: bookkeeping for execution and data-operations for the local proof and operational handoff. Reconcile the current index and references before moving any text.

Start from skills/data-onboarding/SKILL.md: Modes in order, The files are the rules, metadata, check and load; MAP.md and TARGETS.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

The prior split is recorded in [The data-onboarding skill is split behind pointers](../../rebuild-priorities/issues/215-split-the-data-onboarding-skill.md); inspect current references before repeating it.

## Prerequisites

[data-platform: Define one responsibility](./01-data-platform-responsibility.md); [data-modeling: Define one responsibility](./13-data-modeling-responsibility.md); [data-quality: Define one responsibility](./25-data-quality-responsibility.md)

Priority rationale: A complete configured source is the primary deliverable.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] List decisions, inputs and outputs owned here using current repository evidence; recorded in [Decisions, artifacts and handoffs](../../../skills/data-onboarding/SKILL.md#decisions-artifacts-and-handoffs), checked against Data Platform, Data Modeling, Data Quality, Bookkeeping, Data Operations, Refining Rules and Data Catalog ownership sections. The Data Platform row was missing from the table and was added on this pass; re-verified by reading the table and running the link and anchor check on `skills/data-onboarding/` (no broken links). (2026-12-03 21:57 ET)
- [x] Assign each overlapping responsibility one authoritative owner and a named handoff; verified by reviewing the owner and handoff columns against each named skill's current instructions. This is a document review, not behavioral proof. Re-verified on this pass with the Data Platform row added. (2026-12-03 21:57 ET)
- [x] Demonstrate the boundary on a multi-part source and an interrupted configuration build: reviewed the retained SEC Ownership and N-CEN onboarding records linked in the answer below. (2026-12-03 21:57 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. Published as [PR #2395](https://github.com/paulananth/edgartools-platform/pull/2395) (`codex/hatchet-onboarding-responsibility`), merged on green CI. (2026-12-08 06:19 ET)
- [x] Learning → skill: each onboarding artifact has one decision owner and an explicit handoff to its producer or next phase; recorded in [Decisions, artifacts and handoffs](../../../skills/data-onboarding/SKILL.md#decisions-artifacts-and-handoffs). (2026-11-20 20:03 ET)

## Answer

Data Onboarding owns the configuration that turns approved findings and
Data Modeling's decisions into source readers, Dataset Contracts, quality
mappings, target declarations, silver specs and steward artifacts. Data
Profiling supplies measurements and approved findings; Data Modeling supplies
part semantics; Data Quality owns check meaning, counts and dispositions;
Data Catalog owns business definitions and publication. Bookkeeping owns the
`bookkeeping` execution section and run-control semantics. Data Operations
owns initial local proof, loads and the operational handoff. Refining Rules
owns changes to an already configured source. The authoritative artifact and
handoff list is in [the skill's owner table](../../../skills/data-onboarding/SKILL.md#decisions-artifacts-and-handoffs).

**One source, three parts.** The [SEC Ownership onboarding record](../../onboarding/sec.ownership/onboarding-log.md#decisions) separates reporting-owner identity and issuer links (MDM), the pinned `sec-ownership-transaction-codes` vocabulary (RDM), and reporting-owner and position facts (Silver). Onboarding configures those contracts, pins and table specs; it does not redefine approved code meanings, run Bookkeeping, or certify a load. The [disposable PostgreSQL proof](../../onboarding/sec.ownership/onboarding-log.md#local-proof) records nine retained files processed by each configured target and zero on the unchanged Silver rerun. The reference part reused a published pin; this was not proof of publishing a new code set.

**Interrupted build.** The [N-CEN onboarding log](../../onboarding/sec.ncen/onboarding-log.md) records the fund-series part separately from the adviser mapping, which stopped because the existing CRD normalizer preserved leading zeros. Onboarding kept the affected part pending rather than inventing identifier semantics or handing it to Operations. The same log records the later adviser contract using `crd-v2`. This is retained configuration evidence, not a test of automatic resume.
The demonstration reuses retained evidence. No provider request or new load was needed.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
