# The strict-to-loose one-to-one assignment runs in the engine, parameterized by the declaration

Type: task
Status: open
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

## Parts

- [ ] Failing test first on invented filers and entities: ordered passes, one-to-one, an over-shared address, a conflicting jurisdiction flag, a name held by another candidate (fails today only in the sense that the engine has no primitive; the expected answers are written by hand)
- [ ] Parity on the whole local store: the same CIK-to-LEI answers, passes and flags as the Python, counts per pass reported, answers written once
- [ ] A new part (for example a second postcode form) is one declaration and one test, shown
- [ ] Python assignment and its vocabulary deleted; the policy digest and the mastering fixture's `policy_digest` updated only if the rules text changed (the failing test prints it)
- [ ] `rules check`, the Rust tests and the installed-bundle test pass
- [ ] Learning → skill: refining-rules and data-modeling say the passes' vocabulary is in `engine-v1.yaml`; or "none"
