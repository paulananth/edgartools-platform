# The engine's hand-written matching normalizers are declared

Type: task
Status: open
Blocked by: 06

## Question

`normalize_identifier@sec-cik-v1`, `sec-cik-v2`, `crd-v1` and `crd-v2` are written in the engine
(`record_tests.rs`, `normalize_value`), and the merge rules name `sec-cik-v2`. Declare how each compares in
`rules/identifiers/` (`compared_as`: keep Unicode decimal digits, drop leading zeros), so no identifier is named in
code, and move the merge rules to the declared normalizers as a matching-rule change.

## Parts

- [ ] Failing test first: a declaration whose comparison keeps decimal digits and drops leading zeros (fails today: `compared_as` has neither)
- [ ] The comparisons declared; the four engine arms deleted; matching answers on real records identical before and after
- [ ] The merge rules name the declared normalizers, approved as a rule change
- [ ] Learning → skill: data-onboarding REFERENCE "Identifier types" lists the new `compared_as` keys; or "none"
