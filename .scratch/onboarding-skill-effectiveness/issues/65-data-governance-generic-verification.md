# data-governance: Specify generic verification

Type: task
Status: resolved
Priority: P1
Blocked by: 05, 17, 64
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)
Skill: [data-governance](../../../skills/data-governance/SKILL.md)
Step: 5 of 6
Skill dependencies: data-modeling
Applicability: Every source's governed outputs and lineage claims.

## Question

Which complete behavioral scenarios prove this skill's claims, using shared tooling and source-supplied fixtures rather than copied source-specific logic?

## Scope and evidence

Propose Given–When–Then scenarios before writing test code and obtain the operator's required scenario approval. Start with: a governed input, a transient intermediate, a failed processing step and a trusted output.

Required observable proof: derive expected governed nodes and edges from configuration and compare destination readback, excluding plumbing and marking unverified outcomes. Reuse existing generic workers, fixtures and harnesses; configuration and invented input data supply source differences. If tooling cannot express a behavior, link a separate capability-gap ticket rather than adding source-specific runtime code here.

Start from skills/data-governance/SKILL.md: What is governed, Completion; LINEAGE.md. Read current main and installed skill provenance before changing anything; repository and installed copies may differ.

## Prerequisites

[data-platform: Specify generic verification](./05-data-platform-generic-verification.md); [data-modeling: Specify generic verification](./17-data-modeling-generic-verification.md); [data-governance: Make progress resumable](./64-data-governance-resume.md)

Priority rationale: Governed output and lineage meaning precede catalog presentation.

These blockers order skill-improvement work. They do not activate optional source phases or grant operational permission.

## Acceptance checklist

- [x] Record distinct Given–When–Then scenarios and obtain the required scenario approval before test implementation. The operator said “approve all four go ahead” for [S1–S4](#approved-scenarios), limited to isolated verification with no provider requests or shared-store writes. (2026-12-13 14:48 ET)
- [x] Use the existing generic path to derive expected governed nodes and edges from configuration and compare destination readback, excluding plumbing and marking unverified outcomes. [Answer](#answer): 17 directed edges matched and the reversed input was rejected. (2026-12-13 14:48 ET)
- [x] Record stored outcomes, affected checks and limitations; no mock-call-only, static-text or tautological proof. Native GET readback and the retained disposable PostgreSQL failure and recovery evidence support separate claims. (2026-12-13 14:48 ET)
- [x] Publish the scoped change and evidence in its own branch and PR; run the affected checks required by CLAUDE.md. [Evidence PR](https://github.com/paulananth/edgartools-platform/pull/2647); local Markdown links, checklist, timestamps and whitespace passed. (2026-12-13 14:48 ET)
- [x] Learning → skill: none. The existing [lineage evidence rule](../../../skills/data-governance/LINEAGE.md#coverage-and-evidence-gaps) already separates configured intent, stored metadata and verified execution. (2026-12-13 14:48 ET)

## Approved scenarios

Use `origin/main` at `f2d488161`. The installed entrypoint differs from
the repository entrypoint; the installed lineage contract matches.
Use the repository versions and the generic catalog plan, publisher and
native readback. Derive the expected graph independently from the expanded
target, its read recipes, registered outputs and declared checks, not
from the catalog plan being checked.

| Scenario | Given | When | Then |
| --- | --- | --- | --- |
| S1 — Governed input | The [Company mastering target](../../../arks/finance/sources/sec.company/source.yaml) and [combine recipe](../../../arks/finance/sources/sec.company/combine-name-count-captured.yaml) bind the submissions feed and the [exchange ticker reference](../../../arks/finance/sources/sec.company/catalog.yaml). | Generate the configured plan and read its native step lineage at the destination. | Both exact inputs reach the first governed step that consumes them, with the correct direction. The target summary Pipeline has no edge. A plan or stored edge does not claim that processing ran. |
| S2 — Transient intermediate | The same Company target passes main and ticker read results into combine and declares a prepared Company dataset for mastering. | Compare step and table identities, edges and dependencies with the native graph. | The temporary read outputs are not additional input assets, and ordinary read or bookkeeping plumbing does not become a steward step. Preserve the real source/reference links, the failable combine, prepare and merge path, and the prepared dataset's producer and consumer. |
| S3 — Failed processing step | The [invented Ownership fixture](../../../tests/integration/test_ownership_target_postgres.py) and its [retained landing failure](./59-data-operations-generic-verification.md#answer) distinguish verified owner and transaction effects from unlanded holdings and missing processed-file receipts. | Compare the stable configured Silver lineage with native readback and the failed attempt's own run and destination evidence. | The holding step stays on the configured path. Its output is not claimed verified for this attempt just because the shared Silver table and lineage exist; the holdings and processed-file receipts remain unverified. Earlier verified effects remain attributed to the same run. |
| S4 — Trusted output | The same frozen Ownership run later finishes with independently verified holdings and exact processed-file receipts. | Compare completion evidence with the configured Silver and Change Journal output edges and the destination's native metadata. | The same run supports the holdings it actually landed and the files it recorded. Its configured output graph does not become a different graph at completion, and the Journal recording task is not added as a lineage step. Report the metadata and execution confirmations separately. |

Compare directed endpoint identities, not just counts or a successful
publish. As a negative control, compare against an intentionally reversed
expected input edge and require a mismatch without writing a bad edge.
Reuse retained run evidence only for matching scope and identities.
If current native readback is unavailable, use only a dedicated disposable
OpenMetadata instance and bounded configuration; otherwise record the
gap rather than substituting a fake API. If refreshed run evidence is
needed, limit it to the existing invented fixture and disposable stores.
No provider requests, shared-store writes, resets, hosted actions or
changes to runtime, live Rules or existing catalog assets are in scope.
The approval covers exactly S1–S4 and the read-only reversed-edge check.

## Answer

Derive the selected graph from the expanded target, its inputs and declared
outputs, independently of the catalog planner. Run the existing planner and
compare directed pairs of fully qualified node identities with native
Pipeline lineage GETs, one hop in both directions. Check the target summary
Pipeline separately from its step Pipelines. Use scoped run and destination
evidence, not the presence of a native edge, to decide whether a run verified
the output.

| Scenario | Observed result |
| --- | --- |
| S1 — Governed input | The `submissions` feed and `company_tickers_exchange` reference each pointed to `combine`. The Company mastering graph matched all 7 expected edges and its target summary Pipeline carried none. Reversing only the expected submissions edge produced one missing and one extra edge against both the plan and native readback. Nothing was mutated. |
| S2 — Transient intermediate | The plan and native step graph excluded `main`, `catalog` and `processed` as steward steps. The transient reads were not new inputs on the native graph. The path kept `combine` → `records` → prepared Company dataset → `merge`, and the merge outputs to Company and Change Journal. |
| S3 — Failed processing step | Native metadata contained the configured `land_nd_holding` → `insider_position` edge. The retained failed attempt showed the run still open, 2 verified owner and 2 transaction rows, and 0 holdings or processed-file receipts for its delivery. That edge establishes intent, not a verified holding output; earlier verified effects still stand. |
| S4 — Trusted output | The retained proof finished the original Silver run, matched 2 holding rows and 2 exact processed-file receipts, and created 0 replacement runs. The independently read native projection matched all 10 expected Silver and Journal output edges across the five landings; the summary Pipeline had no edges and there was no `processed` step Pipeline. The 10 edges are configured output associations, not 10 executed effects or receipts. |

One loopback Hatchet task (`4eb99bc0-ae9e-405e-92ad-78c380dfa63f`)
ran the actual [`catalog.plan`](../../../bezalel/rules/catalog.py) and
read-only OpenMetadata 2.0.7 GETs. Ten selected installed metadata inputs
matched the authoring configuration semantically. The readback matched
eight scoped step Pipelines and both summary Pipelines, with no missing,
extra or unresolved edges in the compared sets. It used the existing local
catalog; it sent no publish, status update, provider request or other write.

The [retained disposable store proof](59-data-operations-generic-verification.md#answer)
is execution evidence for its own pinned revision (`5345b04d7`) and frozen
capture, not a new run or current-version qualification. Its loader
summaries independently identify the refusal and completion of one open
Ownership Silver run with zero new work. No catalog snapshot was taken in
the historical failed attempt; today's readback confirms metadata, not a
historical catalog status or per-attempt execution history. Scope is Company
mastering lineage and Ownership Silver output edges, not all targets,
catalog layers, column lineage or live Rules. No capability gap was found
in the scoped verification.

## Completion evidence

Record the answer and artifact links under `## Answer` when resolved. Keep private values out of the public record. A not-applicable phase needs evidence and an explicit applicability disposition, not a false PASS. Do not mark this ticket resolved while a checklist item remains open.
