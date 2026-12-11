# The strict-to-loose one-to-one assignment runs in the engine, parameterized by the declaration

Type: task
Status: resolved
Blocked by: 07

## Question

`waterfall_passes.assign` (Python) pairs filers with entities in ordered passes, one to one, strictest first; the passes
themselves (`compare` lists, `over_shared`, eligibility) are already configuration in `rules/merge/kinds/company.yaml`.
What is code: the assignment, the fixed vocabulary of address parts (`PARTS` = street, city, postcode, jurisdiction and
how each is compared), the two flag names (`CONFLICT`, `NOT_UNIQUE`) and their tests, the address key (first street line,
five-digit postcode, country), `VERSION`, `TEST`, and the over-shared fallback to country only.

## Design to implement

- A generic Rust primitive `pair_passes` in `crates/source-contract` (beside `record_pairs.rs`, which already checks each
  pair on its own rows): inputs two record sets, a candidate key (the name keys), and a pass list; output the one-to-one
  assignment with the pass name and flags. No source name appears in it.
- The vocabulary is declared in `engine-v1.yaml`: each part names its fields and a comparison kind (`overlap` of a set,
  `equal`, `postal`, `crosswalk-equal`); each flag names its test (`conflict` of two crosswalked places, `held by another`);
  the address key and the `over_shared` fallback are declared once.
- `waterfall_passes.assign`, `count_addresses`, `agrees`, `_part_agrees`, `_usable`, `place` and their constants are
  deleted; `matching.py`, `activation.py` and `mastering/merge.py` call the primitive.
- The recorded version text (`sec-gleif-cascade-v1`) is read from the declaration and stays unchanged; a changed
  assignment would be a new version.

## Decision

The engine's `pair_passes` (`crates/source-contract/src/pair_passes.rs`) pairs two record sets strict to loose, one to
one, by the declared vocabulary (`rules/mastering/engine-v1.yaml`, `pair_passes`): the address (street lines,
postcode, country, the key's postcode length), each part's field and comparison (`overlap`, `equal`, `postal`,
`place`), what an over-shared address keeps, and the flags (`place_conflict`, `held_by_another`). A part's field is
read from the address, else from the record's values. Python keeps the reading (`fit_place`, `left_of`, `right_of`)
and one call (`waterfall_passes.pair`). The left records' addresses are counted in the engine, as the production path
counted them. `TEST` (`waterfall_pass@1`) stays: it is the rule test's name, not the assignment. The version text was
already read from the declaration (ticket 07).

## Parts

- [x] Failing test first on invented records: `pair_passes.rs` tests (ordered passes, one to one, an over-shared address compared by its country, a place conflict and a name held by another flagged, an ineligible record never pairs, an unknown part refused), answers written by hand; the engine had no `pair_passes` before (2026-12-11 13:03 ET)
- [x] Parity: the local store is empty (reset), so the records were built from the retained captures (no provider request): 76,230 SEC submissions and 3,428,477 GLEIF golden-copy records (11,299 holding a wanted name). The Python assignment from origin/main against the engine: 7,069 pairs both ways, 0 differ (4,639 name and city or postcode, 2,430 name and jurisdiction; flags: 181 incorporation conflicts, 89 names held by another); the engine pairs them in 12 s (2026-12-11 13:03 ET)
- [x] A new part is one declaration and one test: `a_declared_part_is_compared_with_no_new_code` adds `region` (`compare: equal`) to the vocabulary and pairs by it (2026-12-11 13:03 ET)
- [x] `assign`, `place`, `Place`, `count_addresses`, `agrees`, `_part_agrees`, `_usable`, `_with_jurisdiction`, `PARTS`, `CONFLICT`, `NOT_UNIQUE` deleted; activation reads the parts and flags from the vocabulary; the merge rules' text is unchanged, so the policy digest is unchanged (2026-12-11 13:03 ET)
- [x] `rules check` all ok, mapdoc check clean, the rules guard passes, `cargo test --locked`, the waterfall, matching, activation and catalog tests pass; the installed-bundle test runs from the commit (below) (2026-12-11 13:03 ET)
- [x] Learning → skill: mdm-engineering REFINING-RULES and data-modeling say the passes' vocabulary is declared in `engine-v1.yaml` (`pair_passes`) and a new part is configuration (2026-12-11 13:03 ET)
