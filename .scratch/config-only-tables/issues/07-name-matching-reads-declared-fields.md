# The SEC and GLEIF fields the matching reads come from the pair comparison, not from Python

Type: task
Status: resolved
Blocked by: none

## Question

`rules/mastering/engine-v1.yaml` already declares, for the Rust pair test, which fields hold the name, the addresses,
the state of incorporation and the entity status (`pair_comparisons.existing-name-binding`). The Python that builds the
passes' inputs repeats them as literals: `filer_of` reads `name`, `address`, `state_of_incorporation`;
`entity_of` reads `jurisdiction`, `gleif_last_update`, `identifiers.lei`; `fit_place` defaults to
`("headquarters_address", "address")`; `waterfall.py` names the reading file `name-count-complete-stream.yaml`; and the
GLEIF reading's `wanted` lookup is checked in code. Make the declaration the only place.

## Design to implement

- Extend the declared pair comparison with the fields the Python reads (last-update field, filer name, business country
  key, incorporation field) and with the reading file (`name_count_reading:`), so `filer_of`, `entity_of`, `fit_place`
  and `GLEIF_READING` take them from it.
- Name-key preparation (`legal_form_key`, `sec_legal_form_key`, `edgar_jurisdiction`, `postal_codes_agree` and the other
  `names.py` functions) already runs in Rust through `compare_matching_values`; keep one path and delete the Python
  wrappers a caller can reach through that command directly, or leave a one-line call where several callers share it.
- A second pair comparison (another source pair) then needs a YAML block only.

## Decision

Generic between any two sources (operator, 2026-12-11: "must not hardcode source name it should be generic between
any sources"). The waterfall reads a left and a right record (`Left`, `Right`, `left_of`, `right_of`); the pair
comparison declares every field it reads: beside the name, addresses and jurisdictions it gains
`left_jurisdiction_table`, `left_country_field`, `right_last_update_field`, `eligibility_test`, `name_count_reading`
and `waterfall_version`. A pass states `left_normalizer` and `right_normalizer` (the rule arguments were named after
the two sources; both company name rules take new versions, `2026-12-11.name-and-city-or-postcode` and
`2026-12-11.name-and-state-of-incorporation`, switched on in `policy.yaml`, the company Mapping Document regenerated). `names.py` keeps one `legal_form_key` (with `remove_tag`) and a `reference_code` read through any
pinned table. `merge.apply_pairs` and `merge.name_keys` read the answer's place and identifier from the comparison. The GLEIF-metadata `pairs`
path had no caller and is gone (the preparation uses `declared_pairs`). What stays named: the name-count reading's own
output columns (its declared interface), the pass part `jurisdiction`, and the engine primitives
`gleif_entity_eligible@1` and `holds_no_other_lei@1` (ticket 13).

## Parts

- [x] Failing test first: `tests/mdm/test_waterfall_passes.py::test_a_pair_comparison_naming_other_fields_pairs_records_by_them` (invented sources: `title`, `site`, `office`, `reg_no`). On the base the readers take no comparison: the left record's key reads `''` and the right id `None`, so nothing pairs; here it pairs `A-1` with `R-9` (2026-12-11 11:33 ET)
- [x] `left_of`, `right_of`, `fit_place` and the reading path read the declaration; no source or field name is left in `mdm/waterfall*.py` or `names.py` beyond the reading's output columns and the pass part names (2026-12-11 11:33 ET)
- [x] Pairs identical before and after. The local store is empty (reset), so the records were built from the retained captures (no provider request): 76,230 SEC submissions as left records and 3,428,477 GLEIF golden-copy records (11,299 holding a wanted name) as right records, through the base code (from origin/main) and this code with the active passes: every left and right record reads the same; 7,069 pairs both ways (4,639 name and city or postcode, 2,430 name and jurisdiction), every answer identical (2026-12-11 11:33 ET)
- [x] The catalog refuses a pair comparison missing a field (`test_a_pair_comparison_missing_a_field_is_refused`); `rules check` all ok; 4,482 unit, mdm and engine tests, the waterfall storage tests on both databases (`adapter_test.sh`) and `cargo test --locked` pass (2026-12-11 11:33 ET)
- [ ] ~~The engine primitives `gleif_entity_eligible@1` and `holds_no_other_lei@1` named generically~~ deferred to 13: a primitive's name is rule vocabulary, so renaming it is a rule change of its own
- [x] Learning → skill: mdm-engineering REFINING-RULES "Name matching across two sources" says the pair comparison declares every field, the code names none, and a new pair of sources is a block of configuration (2026-12-11 11:33 ET)
