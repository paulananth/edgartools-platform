# Run the validated source and feed

First read [INDEPENDENCE.md](INDEPENDENCE.md) and the [shared rules](SKILL.md#shared-rules).
Use Data Operations' [load procedure](../data-operations/SKILL.md#load-a-capture)
for a configured target over a retained delivery. It chooses the approved
environment and the target's declared grain. The unit-grain commands below
are for diagnosing the fixed protocol in an authorized scope. A missing
worker profile is a blocker, not a reason to substitute another execution path.

Load the source/feed plan and validation evidence. Check their hashes against
the intended Rules body, processing versions and frozen manifest; resolve every
declared feed member. Confirm the requested environment, target and bound.
Use existing authorization for the run scope. Missing validation or an
unsupported required stage is a blocker, not a reason to drop that stage.

## Configuration and execution

Select the environment, the worker duty, manifest storage and any
registration connections through
[Connection URLs and environment](../data-platform/SKILL.md#connection-urls-and-environment).
Provisioning does not authorize execution.
Old run ids are not fallbacks.

A source change uses `rules check --source <name>`; changed merge and pipeline
documents use the local changed-document guard. Changed Source Extracts use
their owner-specific tests. The run then freezes and validates its own inputs
([check and load](../data-onboarding/LOAD.md)).

For **unit grain**, submit the selected manifest, then work each step in order
and finalize. For **run grain**, use the [configured loader path](SKILL.md#grain-how-much-bookkeeping-a-target-uses),
which drives workers from the frozen run without claims or unit leases.

```bash
edgar-warehouse rules run \
  --source "$RULES_SOURCE_NAME" --target "$BOOKKEEPING_TARGET" \
  --input-manifest "$INPUT_MANIFEST_URI" --input-sha256 "$INPUT_MANIFEST_SHA256"
# Add --feed "$SOURCE_FEED" only for acquisition with permission for each provider request.
edgar-warehouse workers work <profile> "$RUN_ID" \
  --reports "$REPORT_ROOT_URI" --limit 100
edgar-warehouse bookkeeping finalize "$RUN_ID"
```

`finalize` delivers the run's control outbox events, then records the run's
checks; `--limit` bounds a delivery batch (default 100, at most 1000).
Completing a producer's other Journal intents remains its owner's work.

A live acquisition run's feed is bound by the validated frozen worklist,
source-input dataset/publication identities and the Rules runner's `--feed`;
a run over captured files names none. Keep the durable run
id printed on stderr. For explicit platform jobs use their existing
`--pipeline` selection while retaining the source/feed binding in the plan
and inputs; never silently replace a source-owned mapping with a platform job.
Changed configuration, inputs or a worker's runtime require a new run.
Empty success needs explicit configuration and verified manifest evidence.

## Verify or continue

Inspect bounded `bookkeeping status <run-id> --limit 100`; use
`bookkeeping leases <run-id> --limit 100` only at unit grain. After a lost submission acknowledgement
use `bookkeeping runs --limit 100`, optionally with `--state`; prove its retained
manifest belongs to the same source/feed before selecting a run. Use
`bookkeeping checks <run-id>` for verification; corrupt frozen scope can make
it mark the run blocked. Listings are bounded; state counts cover all work.

Read [RECOVERY.md](RECOVERY.md) for incomplete runs. At unit grain, use
`bookkeeping resume <run-id>` or the original Rules selection with
`--resume-run-id <run-id>` and no replacement input options, then the workers.
At run grain, Data Operations continues the same frozen run through the
loader, not through unit reclaim. Preserve its run ID, frozen scope, pinned
runtime where applicable and business idempotency keys. The worker
reconciles prior effects; changed authoring Rules do not replace lost evidence.

At unit grain, require `run.state: complete`, admitted work and required checks,
and no pending control delivery. At run grain, verify the completed run and
its required worker and destination evidence; there are no admitted unit
reports. A status command's exit code 0 proves neither. Exit 3 can mean more
work remains; inspect the returned state. Report partial progress and the
next authorized recovery action. Deployment, provisioning and history
retirement are separately scoped operations.

For a disposable run-grain recovery proof, fail a required destination check
after a verified extract. Read back the open run, its stored effects and the
absence of processed-file receipts. Resume the same frozen run and compare
the extract identity, exact destination keys and Journal receipts. Separate
reused extracts and non-duplicated effects from worker checks that may run
again; run grain has no unit cursor.

Compare every frozen worker check with its returned result. The run-grain
driver refuses an explicit failed result but does not independently reject an
omitted result. A complete run and processed-file receipts alone cannot
qualify missing check coverage. Keep the run's control state unchanged and
report verification as incomplete. Send the coverage gap to Bookkeeping;
the declared worker's owner supplies any missing destination readback.
