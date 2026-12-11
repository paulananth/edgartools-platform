# The pair tests the matching rules call are named generically

Type: task
Status: resolved
Blocked by: 07

## Question

`gleif_entity_eligible@1` and `holds_no_other_lei@1` are engine primitives named after one source and one identifier
(`record_pairs.rs`, `matching.py`, `activation.py`, `rules/merge/kinds/company.yaml`). Name them by what they test
(a right record's eligibility; the left master holds no other right identifier), reading the namespace from the pair
comparison, so a second pair of sources uses them unchanged.

## Parts

- [x] Failing test first: an invented pair comparison's rule calls both tests by their generic names. `tests/mdm/test_configured_pair_comparison.py` failed on origin/main with `Conflict: Name binding test right_record_eligible@1 has no implementation`; passes here (2026-12-11 16:50 ET)
- [x] The primitives renamed in the engine, the activation checks and the rules, as one rule change with new versions; matching answers identical on real records:
  - `right_record_eligible@1` tests a right record's category, status and registration status, read from the fields the pair comparison names.
  - `holds_no_other_identifier@1` vetoes a pair whose left master already holds another identifier of the comparison's `identifier_namespace`.
  - Changed together: `record_pairs.rs`, `record_tests.rs`, `primitives.py`, `matching.py` (`HELD_IDENTIFIER_TEST`), `activation.py`, `engine-v1.yaml` (`eligibility_test`), and the Mapping Document's wording (`The {holder} holds no other value of the identifier this rule matches`).
  - The Merge Stage's veto reads the comparison's `identifier_namespace` (`merge._match_names` through `store.identifiers_of`; the store's LEI-only read is gone). `tests/unit/test_merge_name_veto.py` failed on the old code with `KeyError: 'lei'` for an invented namespace; passes here.
  - Both company name rules have new versions, `2026-12-11.name-and-city-or-postcode.eligible-with-one-identifier` and `2026-12-11.name-and-state-of-incorporation.eligible-with-one-identifier`, switched on in `policy.yaml` (operator, 2026-12-11: "implement ticket 10 to 13"). The company Mapping Document is regenerated and the rules guard passes.
  - Matching answers on real records: the rename reaches the pairing only through the waterfall's `spec` (the eligibility it reads by the test's name), and the pairing code is unchanged. The spec built from the policy is byte-identical before and after (the pair comparison's `eligibility_test` name aside: 2 passes, statuses ACTIVE, refused ANNULLED and DUPLICATE), so the 7,070 pairs measured before on the retained SEC and GLEIF records stand; a second full pairing (7 min, 408 s of it reading GLEIF) would only repeat them.
  - Crate 37 test binaries under `--locked`; MDM, rules and Merge Stage unit 1,083 passed (2026-12-11 16:50 ET)
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered: the Merge Stage veto was still LEI-only and now reads the comparison's namespace (above); the rule versions name what the rules test, not the change; the veto's wording is one in the Mapping Document and the policy language; GoF "leave it" (2026-12-11 16:50 ET)
- [x] Learning → skill: mdm-engineering REFINING-RULES names `right_record_eligible@1` and `holds_no_other_identifier@1` beside the pair comparison (2026-12-11 16:50 ET)
