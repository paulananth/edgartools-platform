# The SEC and GLEIF fields the matching reads come from the pair comparison, not from Python

Type: task
Status: open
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

## Parts

- [ ] Failing test first: a pair comparison naming other field names than SEC's and GLEIF's pairs invented records by them (fails today: the field names are literals)
- [ ] `filer_of`, `entity_of`, `fit_place`, `GLEIF_READING` read the declaration; no source field name is left in `mdm/waterfall*.py` or `names.py`
- [ ] Pairs on the local store's records identical before and after (count and every CIK-to-LEI answer)
- [ ] `rules check` refuses a pair comparison missing a field; tests pass
- [ ] Learning → skill: refining-rules "Name matching across two sources" says where the fields are declared; or "none"
