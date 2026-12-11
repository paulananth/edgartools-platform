# The pair tests the matching rules call are named generically

Type: task
Status: open
Blocked by: 07

## Question

`gleif_entity_eligible@1` and `holds_no_other_lei@1` are engine primitives named after one source and one identifier
(`record_pairs.rs`, `matching.py`, `activation.py`, `rules/merge/kinds/company.yaml`). Name them by what they test
(a right record's eligibility; the left master holds no other right identifier), reading the namespace from the pair
comparison, so a second pair of sources uses them unchanged.

## Parts

- [ ] Failing test first: an invented pair comparison's rule calls both tests by their generic names (fails today: the names are unknown)
- [ ] The primitives renamed in the engine, the activation checks and the rules, as one rule change with new versions; matching answers identical on real records
- [ ] Learning → skill: mdm-engineering REFINING-RULES names the generic tests; or "none"
