# No parent company link from GLEIF is loaded

Type: task
Status: open
Kind: loader issue
Blocked by: 02

Loader issue: configuration. Read on the hosted store as the catalog reader, 2026-12-20.

The rules declare `IS_DIRECTLY_CONSOLIDATED_BY` and `IS_ULTIMATELY_CONSOLIDATED_BY`; the store holds no link of either type among 425,405. The GLEIF source reads the relationship file in its rules (`gleif.relationships.v1`), but no load job takes the `golden-copy` input that holds it, and the daily capture fetches only the Level 1 file. That capture's files are links to a folder that is gone, and the bucket never had it.
The empty `relationship_path` table and the never-filled `source_relationship_status` and `source_registration_status` columns follow from it.

**Question asked:** The audit's `input no load takes`; then which relationship types have rows, computed on the store, as no row exists to ask about.

## Checklist

- [x] The operator's word (2026-12-20): "get the latest gleif"; "yes" to the relationship and reporting-exceptions files; "do we have loaders for these make sure the load reflects what it is actually loading"; "load it to hosted store" (2026-12-20 21:50 ET)
- [x] A load job for the relationship file (2026-12-20 21:50 ET): `gleif-parent-links` reads the direct and ultimate accounting parents, and `gleif-companies` the company records; each job is named for what it loads and takes that file's newest folder alone. `gleif-pairs` is removed: nothing read its pairs
- [ ] ~~The reporting exceptions: a silver table (LEI, category, reason) and its job~~ deferred to ticket 20: its own work, after the coming load. The merge would set each of the 6.6 million aside with its whole body, so it is not used
- [x] The daily GLEIF capture fetches the relationship and exception files beside Level 1 (2026-12-20 21:50 ET): each into its own family with its own record count; `tests/contracts/test_gleif_captures_each_file_it_loads.py`, 4 tests, all failed first (only `lei2` asked; `DID NOT RAISE`; `not enough values to unpack`)
- [x] The publication of 2026-12-20 19:00 ET is in the bucket, sizes checked (2026-12-20 21:50 ET): 3,534,553 company records, 495,833 relationships, 6,562,010 reporting exceptions
- [x] The unusable `golden-copy` input is replaced by a whole capture (2026-12-20 21:50 ET): the inputs are `companies` and `relationships`, the newest daily folder of each
- [x] Proved on a disposable store with real records of the September file (2026-12-20 21:50 ET): 550 relationship records gave the 450 accounting parents and no other type; 352 are links, 98 wait for a company the sample lacks, and 187 ultimate parents are calculated with 189 path steps; a second load found nothing to do and a second link build changed nothing
- [x] That proof found two faults that would have stopped the hosted load (2026-12-20 21:50 ET): a target of master data alone stopped its load (`silver created` asked about no table; `test_a_load_that_writes_master_data_alone_asks_for_no_table` failed first: the store was asked), and a calculated parent stopped the link build (`test_a_calculated_link_is_stored_with_its_path_and_no_evidence` failed first: `KeyError: 'evidence'`, then `KeyError: 'valid_from_basis'`)
- [ ] Read but not loaded, for the operator: the relationship file's fund managers (150,982 in September), sub-funds (73,834), branches (1,959) and feeders (1,381)
- [x] Both link types are in the store: AutoOntology counts 122,386 direct and 263,203 ultimate accounting-parent links (2026-12-25 21:48 ET)
- [ ] Both counted against the file's own records; `relationship_path` holds the ultimate parents
- [ ] Asked of AutoOntology: how many companies have an ultimate parent
- [x] Review on `risky-reviewer` (2026-12-20 21:50 ET): GoF, leave it; Standards and Spec, nothing blocks: four stale lines corrected (init, PROVIDERS, the source's comment, ticket 234)
- [x] GLEIF's Mapping Document is generated from the new targets (2026-12-20 22:02 ET): CI's installed-bundle check named the removed one; `rules mapdoc check` passes
- [ ] Learning → skill
