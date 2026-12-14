# A source's fingerprint holds only what it reads

Type: task
Status: resolved
Blocked by: 18

## Question

A source's processing identity holds every shared section of the merge policy (its name, `lists`, `reference_pins`,
`relationships`, `required_consumers`), so a change one source never reads reprocesses every source. How does each
source's identity hold only what it reads, and how does a change that cannot change output avoid a full reread?

## Decisions

- **The policy has no name** (operator, 2026-12-13: "decouple policy name and rules"): nothing read
  `version: sec-company-local-v2`.
- **A fingerprint holds only what its source reads; a change proved equal on a sample is not reread** (operator,
  2026-12-13: "is there a way to not run the whole re-process just need a few to validate unless the rule again is
  included in other fingerprints that is also a bad design"; "yes").

## Parts

- [x] The policy's name removed (#2638, folded in here); `rules check` passes (2026-12-13 11:43 ET)
- [x] The slice holds a source's own kinds, rules and contracts only; each reference pin its rules or the engine
  catalog name joins its identity as a shared input, and so does the engine catalog the merge reads; the name,
  `lists`, `reference_pins`, `relationships` and `required_consumers` leave it. Evidence, each shared section changed
  alone over the 23 sources: before, every one moved all 23; now the top-level `lists`, `relationships`,
  `required_consumers` and the relationship-types pin move none (links read the types, no file does; a shared list a
  kind's rules take still moves that kind's sources, through the kind's own copy), the place-codes pin moves all 23 because
  the engine catalog names it, and a catalog change moves all 23 (before, none: a catalog change reprocessed nothing).
  Counted by computing each source's identity with one section changed (the PR names the script); a real source's
  rules name the pin it reads (`sec.company` takes `sec-place-codes` with no catalog). A pin joins by its name or its
  code set, named in the source's rules, the kinds its rules act in or the catalog. `policy_slice` tests and
  `tests/contracts/test_processing_identity.py` (2026-12-13 11:43 ET)
- [ ] ~~Links rebuild only when what links read changes~~ deferred: the links build runs once a load and no
  measurement shows its cost (seven wastes, over-production; operator, 2026-12-13: "yes")
- [ ] ~~Lifting a quarantine is not refused by a policy change it does not read (`check_lifts`)~~ dropped: nothing
  shows a lift was ever refused (seven wastes, over-production)
- [x] The slice's test fixtures name no provider (from ticket 19) (2026-12-13 11:43 ET)
- [x] The step names name no provider (from ticket 19; operator, 2026-12-13: "Rename in #2641 (Recommended)"):
  `normalize_text@conformed-name-v1` and `normalize_text@legal-form-kept-place-tag-removed-v1`. The two GLEIF
  name-matching rules take new versions (`2026-12-13.…`), so a match refused under the old versions comes back for
  review once; the company mapping workbook is rewritten (`rules mapdoc check` passes); `cargo test` for
  `source-contract`, `tests/engine` and the mastering integration tests pass (2026-12-13 11:59 ET)
- [ ] ~~The place-tag quality fix takes its places as an argument~~ dropped: "US" names a country, no provider, and no
  second case exists (seven wastes, over-production)
- [x] A Merge Stage batch is keyed by the processing identity its files were read under, carried in the prepare
  unit's keys and the merge manifest (`processing`), not the whole policy's digest: another source's rule change merges
  no batch again; a manifest without it is refused ("prepare its batches again"), not merged under a guessed key.
  `test_a_merge_batch_is_keyed_by_the_processing_identity_its_files_were_read_under` fails on the old key; the merge
  integration tests pass (30) (2026-12-13 11:43 ET)
- [x] A full hosted reread's cost, estimated: about 4 h 35 min, the measured time of the whole hosted load from empty
  stores (2026-11-19 to 11-20, hosted-mirroring ticket 04); a reread over loaded stores is not measured. It runs
  unattended on AWS, within one load's window (2026-12-13 11:43 ET)
- [ ] ~~A change proved equal on a sample carries the Change Journal's receipts to the new identity~~ dropped by the
  rule agreed with the operator (2026-12-13: "yes"): one 4 h 35 min reread costs less than a command that re-keys
  receipts, and a wrong re-key would skip files silently (seven wastes, over-production and defects)
- [x] Learning → skill: change-journal, "Skipping and forcing": the identity holds only what the source's files are
  read and merged under; a pin joins where named; a batch is keyed by its files' identity (2026-12-13 11:43 ET)
