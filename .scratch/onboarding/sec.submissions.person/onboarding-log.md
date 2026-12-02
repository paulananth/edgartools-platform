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
The pre-start check found no running load. This execution has a standard AWS watcher.
Hosted completion, catalog readback and credentials-secret cleanup remain pending.

## Resume

Source and target: `sec.submissions.person` / `mastering`; AWS load-job step: `person`.
