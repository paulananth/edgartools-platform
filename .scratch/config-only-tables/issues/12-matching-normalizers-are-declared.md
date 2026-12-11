# The engine's hand-written matching normalizers are declared

Type: task
Status: resolved
Blocked by: 06

## Question

`normalize_identifier@sec-cik-v1`, `sec-cik-v2`, `crd-v1` and `crd-v2` are written in the engine
(`record_tests.rs`, `normalize_value`), and the merge rules name `sec-cik-v2`. Declare how each compares in
`rules/identifiers/` (`compared_as`: keep Unicode decimal digits, drop leading zeros), so no identifier is named in
code, and move the merge rules to the declared normalizers as a matching-rule change.

## Parts

- [x] Failing test first: a declaration whose comparison keeps decimal digits and drops leading zeros. `test_compared_as_keeps_any_decimal_digit_and_may_drop_leading_zeros` failed on origin/main with `DeclarationError: compared_as: a character is digits, letters or one character, not "decimal digits"`; passes here, beside the crate's own test of the same name (2026-12-11 16:38 ET)
- [x] The comparisons declared; the four engine arms deleted; matching answers on real records identical before and after:
  - `compared_as` gains `decimal digits` (a decimal digit of any script) and `leading_zeros: dropped`.
  - `rules/identifiers/sec_cik.yaml` version 2 compares a CIK by its decimal digits, zeros kept (`normalize_identifier@sec_cik-v2`).
  - New `crd.yaml` version 2 drops the leading zeros (`normalize_identifier@crd-v2`, the name and answers the rules already used; version 1 kept them).
  - New `bd_number.yaml` keeps every digit (`normalize_identifier@bd_number-v1`).
  - Shapes from the retained captures: CRDs are 2 to 9 digits (Form ADV writes 2 to 6, N-CEN pads to 9); all 277 broker-dealer numbers are `8-` and 3 to 8 digits.
  - Old engine (main checkout) against the declared comparisons, on the retained Form ADV and N-CEN values: 10,405 CIKs, 21,371 CRDs and 277 broker-dealer numbers, 0 differ. The normalized values are all a matching rule reads of these identifiers, so its answers are the same.
  - Crate 37 test binaries under `--locked`; MDM and rules 1,074 passed (2026-12-11 16:38 ET)
- [x] The merge rules name the declared normalizers, approved as a rule change (operator, 2026-12-11: "implement ticket 10 to 13"): Company's `cik` and Person's `cik` compare by `sec_cik-v2`, Company's `bd_number` by `bd_number-v1`, and the CRD contracts keep `crd-v2`. The kinds' versions are `company-2026-12-11.declared-identifier-comparisons` and `person-2026-12-11.declared-identifier-comparisons`; the Mapping Documents are regenerated; the rules guard passes (2026-12-11 16:38 ET)
- [x] Review (risky-reviewer, Standards, Spec and GoF) answered: GoF "leave it"; a test pinning that a retired name is unknown removed (it described what was); the `compared_as` shape comment names its four keys; a superscript digit is shown dropped (a number, not a decimal digit) (2026-12-11 16:38 ET)
- [x] Learning → skill: data-onboarding REFERENCE "Identifier types" lists `decimal digits` and `leading_zeros`, and SKILL "One identifier, two paddings" says the declaration drops the zeros (2026-12-11 16:38 ET)
