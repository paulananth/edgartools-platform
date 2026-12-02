# SEC submissions Person onboarding

## Decisions

- **MDM:** keep the existing Person target: one source record per filer CIK, classification before matching, legal name and CIK on Person. The same submissions capture feeds Company independently. Person addresses remain in immutable Bronze; they are excluded from the Person projection by `docs/specs/person/consumer.md`, “The Person projection”.
- **RDM:** no new code set. This feed introduces no transaction codes or independently modeled reference rows; classification and matching use the existing shared policy and reference pins.
- **Silver:** none. The submissions document provides Person identity and classification evidence, retained in Bronze and MDM source provenance. Filing history is handled by filing sources; Company facts and addresses do not become Person detail. This feed asserts no Person capacity, transaction or holding to land separately.

## Capture

Use the existing `sec.submissions.company/all-76230` capture and the declared daily folders shared with Company. No new capture or provider request is needed for Person. This ticket makes no provider request. Cadence follows the Company submissions capture; scheduling is outside the source-parity map.

## Verification

### Configuration and registration

`doctor`, `rules check --root <worktree>/rules --source sec.submissions.person`,
`rules sequence check --source sec.submissions.person` and the source-scoped
`rules mapdoc check` pass. The existing mastering target, load-job step `person`,
source sequence and provider metadata already register this feed. No new source,
code set, Silver spec, mirror table or shared registration entry is needed.

### Local retained-file proof

Private evidence: `~/.local/share/edgartools/mdm/research/source-parity-03/`.
The retained capture has 76,231 receipts. The first 512 documents yield 97 Person
candidates, 264 classification deferrals and 151 undetermined entities. The proof
selects four records per outcome (12 total), verifies each original receipt hash,
and references the original bytes through symlinks. The native reader returns
12 complete records equal to independently decoded JSON objects.

Disposable store `source-parity-03`: run `77ff0480-8222-4b48-9ecb-cf9037b57aae`
completed mastering; 4 stored records, 4 Person masters, 4 classification deferrals,
and 4 undetermined entities. The standard Silver setup supplies shared relationship
storage; this source has no Silver detail table. After setup, the links command
succeeds. The unchanged load reports 0 loaded and 12 already loaded, with no new
mastering run. These are sample results, not full-delivery totals; malformed CIKs,
blank names, every classification branch and cross-source conflicts are outside
this real-file cohort's measured coverage.

Validation: 181 skill/genericity checks and 357 existing native-submissions,
source-sequence, load-job and every-source-mastering tests pass. No source behavior
or test expectation is changed.

### Hosted verification

Execution `aws-2026-12-01-person-202430` requests only `person`. It uses deployed
main image `3a4361e9bb5e76aff4f9a8868a4a4b113aa3514c`; the source folder, Person
policy, shared merge policy and reference pins match this ticket's main baseline.
No source/configuration deployment is required for a documentation-only decision.
The pre-start check found no running load. The standard AWS watcher observed the
execution through success. All shipped Python/Rust/package code matches this ticket's
baseline; the later main changes are documentation and source-parity records.

The execution succeeded in 385.302 seconds (6 minutes 25 seconds). The Person step
reports 2,377 documents loaded and 76,231 already loaded across two deliveries,
with sampled peak memory 0.53 GB. Hosted delivery/stored/deferred readbacks before
and after reconcile the daily increment: 689 additional stored records, 1,688
additional classification set-asides (1,034 deferred and 654 undetermined), and
182 additional Person masters. Cumulative source totals are 72,538 stored records
on 31,279 masters and 99,709 classification set-asides across retained publications.
These cumulative publication counts are not a distinct-filer count or a claim
that the local 12-file cohort equals the entire hosted population.

The image's readiness gate reports `READY` and `MIRRORED` exact, with every listed
table replicating. Its final mirror refresh reports applied. There is no new
Person Silver table to create or add to the mirror.

`aws-catalog.sh aws-2026-12-01-person-202430` confirms the Person status Successful.
Native OpenMetadata 2.0.7 API readback confirms that status and all four tasks:
read, records, merge, processed. The catalog helper reports quality results not
published because Bookkeeping quality evidence on the AWS task is not available
from this Mac, as documented in HOSTED-LOADS; this is not a published quality-result
claim. Pipeline status readback is confirmed.

After successful status publication and a fresh no-running-load check, the load
logins secret was scheduled for deletion with the 30-day recovery window; metadata
readback confirms the scheduled state. No secret values were printed. The
disposable local store was stopped, preserving its volume and private evidence.

### Review

Standards: no findings. Spec: completed local scope matches; the hosted requirement
is fulfilled by the completion and API evidence above. GoF: leave the existing
design; this ticket changes documentation only. The required parallel review axes
used this runtime's available review agents; Haiku/Sonnet overrides are unavailable.

## Operational handoff

The existing `person` step reads the Company-shared initial and daily deliveries
through `sources/sec.submissions.person/inputs.yaml`. No independent fetch is
required. Later deliveries use Data Operations; the source-parity map leaves
capture scheduling outside this ticket. Keep the MDM-only destination decision and
the source's classification/set-aside accounting with those operations.


## Source identity

Source and target: `sec.submissions.person` / `mastering`; AWS load-job step: `person`.
