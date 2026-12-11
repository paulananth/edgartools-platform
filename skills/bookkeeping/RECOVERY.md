# Recovery decisions

Read [INDEPENDENCE.md](INDEPENDENCE.md) and identify the run's grain, frozen
runtime and retained evidence. The listed acceptance cases qualify only the
scopes they exercise, not the selected deployment. Unit-grain recovery uses
`bookkeeping resume` to recheck retained evidence before workers continue.
For a run-grain load use [Data Operations](../data-operations/SKILL.md#when-it-stops);
it has no unit leases to resume. An unsupported dependency path is a capability
gap, not a reason to reintroduce a loader into control.

Read bounded status first, and leases at unit grain. See the
[specification](SPEC.md) for authority and
storage semantics; use live CLI help when an option differs.

## Resume from the source log

Use Data Platform's [shared Resume record](../data-platform/RESUME.md#the-record).
Record the source, target and configured grain, and link the validated plan and
its pinned Rules, input manifest and processing identities. For execution, use
the run ID to retrieve status, receipts and checkpoints from their owners
instead of copying the unit list, lease tokens or checkpoint values into the log.
Record the verified steps and the unfinished step or handoff in `Next action`,
with the relevant evidence reference, a sanitized failure reason and its owner.
At run grain, use the loader's stage evidence and the worker and Journal receipts;
there are no Bookkeeping unit rows, leases or checkpoints.

1. **Match the run.** Read [bounded status and checks](RUN.md#verify-or-continue);
   compare the frozen source/feed membership, target, scope, grain, Rules and
   input references and any applicable runtime pins. If the submission response
   was lost, find the run by matching those facts before submitting again.
2. **Keep matching proof.** Hand off a verified, complete run without executing
   it again. For an incomplete unit-grain run, keep admitted units and their
   checkpoints; pick the earliest runnable unfinished step, or pending delivery
   if all work is verified. At run grain, Data Operations continues the same
   frozen run from its first step; the loader and workers reuse matching
   artifacts and recorded effects where supported.
3. **Separate a new request from damaged evidence.** Changed requested inputs,
   Rules or processing versions reopen dependent validation for new work; they
   never replace the original pins. If an original artifact is missing or
   mismatched, or a required store, runtime or authorization is unavailable,
   block that action and name who can restore the prerequisite. Keep the old
   evidence and unfinished actions visible. An active authoring change alone
   does not prevent continuation of the matching frozen run.
4. **Route the first unfinished action.** Data Operations drives the run under
   the authorized scope. For committed receipt delivery only, use
   [Change Journal recovery](../change-journal/SKILL.md#recover-delivery) with the
   owning producer; verify its acknowledgment before Data Operations checks
   completion. Neither a checkpoint nor a receipt proves the whole run finished.

## Quality evidence is on for every load

Every frozen silver landing step names `silver.quality.evidence.v2` and every frozen merge step names
`mdm.quality.evidence.v1`; no environment setting turns either off. A step frozen without the check (a run that
began before it) still verifies, since a worker accepts the check alone or with the quality check.

A new versioned receipt format is made the default only after its recovery path is ready: name the recovery
owner, document how an interrupted run resumes from that format, measure a resume with a disposable run, and
set a maximum recovery time. Parsing receipts or passing unit tests does not prove resume works.

### The version-2 quality receipt: owner, procedure, measurement

**Owner.** The operator decides whether to resume a version-2 quality run.
Data Operations performs the authorized recovery with the appropriate duties
through Bookkeeping's control contract. Holding a login does not authorize a run.

**Procedure.** A version-2 receipt names the work unit, not the attempt, and
carries the observation time of that unit's first successful landing. A unit
re-executed after a lost report therefore writes the same bytes to the same
immutable output, and the evidence a resumed load carries is the evidence the
first attempt produced.

1. Read bounded status: `edgar-warehouse bookkeeping status <run-id>`. A
   `running` unit's worker stopped only once its lease expires; a live lease
   still holds the unit.
2. Reopen the run: `edgar-warehouse bookkeeping resume <run-id>`. Completed
   units stay complete and are not checked again. Exit 3 means the run is not
   complete yet, which is expected here.
3. Run the workers for the run's profiles again, in step order:
   `edgar-warehouse workers work <profile> <run-id> --reports <report-root>
   --limit 100`. Repeat until the run's units are all verified. A unit whose
   attempt ended is reclaimed only after its lease expires (the default is 120
   seconds); a re-execution reconciles with the receipt it already wrote.
4. Finish: `edgar-warehouse bookkeeping finalize <run-id>`. It delivers control's
   events and records the run's checks; exit 3 means the run is not complete
   yet.
5. Read the admitted quality evidence with `edgar-warehouse rules catalog
   check --bookkeeping-run <run-id>`. It is read-only: its report carries the
   run's admitted quality summary and it never publishes. An incomplete run
   returns a pending report before OpenMetadata is contacted, so it stays
   unknown and is never published as a load's quality result. Publish with
   `edgar-warehouse rules catalog publish --bookkeeping-run <run-id>` only
   when the result is wanted in the catalog.

**Measurement.** A disposable resume was measured (ET) over
invented source files in a disposable PostgreSQL 16 container, with no
provider data: `tests/integration/test_quality_recovery_postgres.py`. Two
interruption shapes were exercised — a receipt reported and not admitted, and
a receipt written whose report was lost — and both resumed to a complete run
with admitted version-2 evidence. Over nine runs the measured resume (reopen,
work, verify, deliver, finalize) was between 0.146 s and 0.263 s.

That measurement is the evidence the operator's maximum is set against. The
operator set the maximum recovery time at **5 minutes**,
after reviewing the measurement. The measured resume is within that maximum by
three orders of magnitude.

The measured resume is within the maximum, and the operator authorized the evidence for every load.

### MDM quality evidence v1

MDM quality evidence is the frozen `mastering.merge` check `mdm.quality.evidence.v1`; its recovery path is the
disposable lost-report resume proof (`tests/integration/test_mdm_quality_evidence_postgres.py`).
Definitions come from each registered source contract's quality rules; no
source or mastered-entity adapter may define its own result shape. The receipt
contains source contract code, quality version, check identity/action, bounded
counts, an opaque work-unit reference and observation time. It contains no
record values or provider record identifiers.

The worker re-reads journal-skipped input batches under the same registered
reading identity to reproduce their quality counts without repeating the
merge. A retry reuses the observation time retained in its immutable output.
Bookkeeping admits only verified receipts with matching run/step/unit identity
and valid counts. Missing receipts or unchecked rows remain unknown. Keep
quality status separate from the run's completion status. OpenMetadata may
show `Aborted` for incomplete evidence, with counts from verified work only;
its exact timestamped readback is required before publication is confirmed.
Use the immutable Bookkeeping run creation time as the per-check history key
so a later complete result for the same run corrects the earlier `Aborted`
row at that timestamp. Keep receipt observation times in the result
correlation.

## General run recovery

These operational cases cover existing runs; they do not demonstrate a
version-2 receipt resume or satisfy the qualification gate above.

Resolve the requested source/feed again and compare its dataset/member set
with the run's frozen manifest. A matching source name alone does not identify
the same feed. Preserve the original Rules digest when recovering a run;
today's authoring document may have changed.

| Observation | Action |
| --- | --- |
| Waiting unit, another owner has an unexpired lease | Let bounded contention retry leave work waiting. Independent scopes can continue. Resume after ownership is available; preserve the current owner's lease. |
| Worker stopped or acknowledgement was lost | Resume the same run. Destination reconciliation precedes execution; retained receipts and business idempotency keys prevent duplicate effects. |
| Expected count exceeds verified count | Inspect pending/waiting units and prerequisite steps. Item listings are bounded; state counts cover the run. Checkpoints cannot advance over holes. |
| All work verified, deliveries pending | Restore ledger availability and resume. Delivery retries the exact event id/envelope. Completion waits for acknowledgement. |
| Publication verification failed | Correct availability/read-back failures, then resume. Exact required consumers must verify. Hosted export/graph adapters are currently unsupported. |
| Missing/corrupt manifest, receipt or output | Preserve failure evidence. When repair is authorized, recover exact original bytes from trusted retained evidence. A replacement scope/hash requires a new run. |
| Worker runtime changed | A run pins each profile's runtime at its first completed unit; a different runtime is refused. Run the pinned runtime, or submit new work. |
| Output written, report lost | Once the lease expires, a worker reclaims the unit and reconciles its earlier effect before writing. |
| Rules retired or authoring YAML changed | Resume from the frozen export. Recover its exact bytes if missing; the live active version cannot replace it. |
| Unknown/legacy run id | Use bounded fresh run discovery. Legacy history is not imported; submit new work when no fresh run exists. |
| Compacted run | Retain its summary, references and checkpoints as audit evidence. Compacted runs cannot resume. |

Pass lease proof separately from business payloads. Database time, fencing
tokens and destination transaction guards determine mutation authority.
Completion and journal intent commit together in Bookkeeping; destination
transactions and ledger delivery are separate commits, not a transaction
across databases.

Preserve state, receipts, tokens and expiry rather than setting them with SQL
to turn a run green. Restore the failed dependency and let the engine verify.
Distinguish authorized dependency repairs from unsupported configuration or
capabilities; report the latter as implementation work with the run incomplete.
