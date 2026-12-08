# Decide when a lost-report replay can reuse MDM quality evidence

Type: task
Status: resolved
Blocked by: 30
Labels: wayfinder:task
Map: [Make source-onboarding skills effective](../map.md)

## Question

When the mastering worker committed a batch and wrote its immutable receipt but Bookkeeping did not receive the report, can recovery reuse verified quality evidence without running the source check again?

## Evidence and bounds

[Data Quality: Measure effectiveness](30-data-quality-effectiveness.md#answer) observed two check evaluations on initial execution and two on replay, in each pinned revision. The replay produced the same receipt and did not duplicate staged rows or evidence. Mastering owns the evidence it emits and Bookkeeping owns admission. Count the repeated evaluations separately from duplicated writes or results. Do not skip verification, expand runtime permissions, or change handling of a missing, stale, or mismatched receipt.

## Parts

- [x] Consult MDM Engineering and Bookkeeping reviewers; trace prepared input, Journal, destination readback, receipt and admission. Both found no authenticated pre-admission binding for the current receipt. (2026-12-07 20:59 ET)
- [x] Record the evidence gate and proposed acceptance cases for matching, missing, partial, mismatched and stale-authority recovery. Use the retained 2/2 evaluator count as the baseline; no implementation was exercised. (2026-12-07 20:59 ET)
- [x] Learning → skill: none. [Bookkeeping recovery](../../../skills/bookkeeping/RECOVERY.md#mdm-quality-evidence-v1) describes the current reconstruction path. The conditions below are for a future change, not a supported runtime option. (2026-12-07 20:59 ET)

## Answer

**Keep recomputing for a lost pre-report replay.** The MDM quality receipt v1 is not authenticated proof of the original evaluation for a newly claimed attempt. Do not skip checks on the strength of an existing object, a freshly computed SHA-256, or the prior observation time. Static decision reviewed from both owner perspectives on `a024b4b89`; no runtime changes or new proof runs.

### Where the existing proof stops

- The worker verifies the [prepared manifest and members](../../../edgar_warehouse/workers/mastering_merge.py#L32-L52). Its [batch key and Journal event](../../../edgar_warehouse/workers/mastering_merge.py#L87-L128) bind the source, member bytes, publication, policy and selected reading to committed file keys/counts. The Journal event carries neither the unit receipt digest nor quality outcomes. A replay can select a newer registered reading: the [selected reading number](../../../edgar_warehouse/mdm/execution.py#L92-L104) is pinned within the invocation, not proved by the old unit's receipt.
- The worker [reconstructs quality for recorded batches](../../../edgar_warehouse/workers/mastering_merge.py#L279-L310) and takes the observation time from the retained output. [Immutable writes](../../../edgar_warehouse/bookkeeping/clean/artifacts.py#L260-L294) prevent replacement by a different result; they do not authenticate the provenance of bytes discovered at a URI. [Destination readback](../../../edgar_warehouse/workers/mastering_merge.py#L315-L344) checks file keys and counts, not whether the original evaluator produced the claimed outcome.
- The frozen [unit envelope](../../../edgar_warehouse/bookkeeping/clean/engine.py#L315-L336) names the intended URI and resolved input, not the prior candidate hash. The [admission path](../../../edgar_warehouse/bookkeeping/clean/engine.py#L385-L429) requires a worker report that binds the candidate to the frozen work and live attempt, names all required checks and carries proof references. The runtime pin commits at [first completion](../../../edgar_warehouse/bookkeeping/clean/engine.py#L436-L458); a profile pin from another unit cannot authenticate this candidate. A lost acknowledgement after admission is different: the exact-report retry returns the stored completion without starting another evaluation.

### Eligibility for a future change

Only consider reusing the **whole original unit receipt**. Before admission, a trusted MDM-owned commitment must bind the receipt URI and digest to the stable run/step/unit and effect identity; the resolved input digest and all prepared members, publication and row counts; the exact registered reading, quality definition and policy; and the evaluator runtime that produced it. It must cover every committed batch and its exact file-key/count set in the intended MDM store. Do not add an MDM decision, schema lookup or callback to Bookkeeping, or treat Change Journal delivery as destination verification.

Require bounded verification of that commitment and candidate, full source/check accounting, and a fresh exact readback in the same destination. Reuse skips only source-check evaluation. The [worker](../../../edgar_warehouse/workers/__main__.py#L92-L109) must run its checks and submit a new check report under the live attempt. Bookkeeping keeps [aggregation over admitted evidence](../../../edgar_warehouse/bookkeeping/clean/quality.py#L133-L199). A missing or incompatible proof leaves normal recomputation/reconciliation or the existing refusal in force. Never overwrite conflicting immutable bytes or turn unknown coverage into a pass.

The scope is unit-grain lost pre-report recovery, not [run-grain restart](../../../edgar_warehouse/rules/local.py#L19-L54), which has no admitted unit report or live unit lease. Any run-grain benefit needs separate evidence. Before a change, identify where the trusted commitment already exists or why the MDM owner must add one, and show that the saved work matters beyond the three-row fixture.

### Proposed acceptance cases

| Given | When | Then |
|---|---|---|
| Exact retained receipt and authenticated commitment; all expected batches committed, report not admitted | A fresh attempt reconciles the same frozen unit | **Positive initial evaluator calls, zero on replay**; original bytes and observation time, exact destination readback, one admission and no extra stage rows or delivery. The approved fixture stays 2 checked, 1 failed, 1 unknown, status `unknown`. |
| Missing receipt, missing independent commitment, or only part of a multi-batch unit committed | The unit retries | No whole-unit reuse. Reconstruct or reconcile through the existing path; missing evidence does not establish a pass. |
| A receipt conflicts with the authenticated digest, resolved input, reading/quality definition, policy, runtime, intended store or file set | The worker verifies it | Refuse reuse, including when the displayed version or counts still match. Preserve conflicts and enforce exact verification before any completion. |
| Historical proof matches, but a destination file marker or count no longer matches | The fresh destination verifier runs | Completion is refused. Prior evidence does not substitute for readback. |
| An attempt expires, is superseded, or resends its old report under the replacement claim | The report is admitted | The stale authority or mismatched attempt is refused. Separately, an exact repeat of an already admitted report remains idempotent. |

Use the existing [disposable lost-report test](../../../tests/integration/test_mdm_quality_evidence_postgres.py) as the positive control. Count actual evaluator calls, verify staged/unknown/unaccounted rows and admitted results, and measure bounded reads and elapsed replay time under matching inputs. Use the actual profile runtime digest for the runtime case, not a fixture constant. The [measured baseline](30-data-quality-effectiveness.md#answer) was 2 initial / 2 replay calls; changing output bytes or result counts is not an acceptable trade for lower runtime. These cases specify a gate, not authorization to change or activate recovery.
