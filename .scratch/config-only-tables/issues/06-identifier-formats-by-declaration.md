# The five hand-written identifier formats are declared in rules/identifiers

Type: task
Status: resolved
Blocked by: none

## Question

`mdm/adapters.py` writes five formats as Python in `FORMATS`: `sec_cik`, `lei`, `name_id@1`, `name_place_id@1`,
`issuer_symbol_id@1`. The other ten identifiers (`cusip`, `figi`, `isin`, `ticker` and so on) are declared in
`rules/identifiers/*.yaml` (length, characters, case, a check digit), and the code refuses a name that is both declared
and written. Declare these five the same way.

## What each does today, and what the declaration needs

- `sec_cik`: digits only, one to ten of them, not all zero, left-padded to ten. Needs `pad` and `not_zero` on a part.
- `lei`: eighteen letters or digits then two digits, ISO 7064 mod 97-10 over letter values (letters as 10 to 35).
  Needs a `check_digit` family `mod97 over letter values` beside the existing `luhn` ones.
- `name_id@1`, `name_place_id@1`, `issuer_symbol_id@1`: an id made from words, not a checked value: NFKC and case fold,
  tokens split on non-letters and digits, joined, prefixed with the version name and a separator byte, sha256. Needs a
  declared `derived` identifier: its parts (a name; a name and place tokens; an issuer CIK as written and a symbol's
  tokens), the token rule, the hash and the version prefix, with the refusal reason for each part left empty.
- The refusal reasons (`invalid_cik`, `invalid_lei`, `invalid_lei_checksum`, `invalid_name`, `invalid_name_place`,
  `invalid_issuer_symbol`) are the declaration's own `refusal` names, so stored set-aside reasons stay the same.

## Constraint

Stored ids and keys never change: every output must be byte-identical to today's for the same input. The version name
stays in the id text; a change to a declaration is a new version name (the identifier files already say so).

## Decision

One evaluator, in the Rust engine (`crates/source-contract/src/identifier_types.rs`), reads any declaration; no
identifier is named in code (operator, 2026-12-11: "you cannot name function lei", "it must be implemented generically
no concreate implementation"). Python reads the files and asks the engine (`identifier_types` command); the Python
check-digit families, the five hand-written formats, the source contract's `lei` check and `lei_check_digit@1` are gone.
New keys: `pad`, `refuse_all_zeros`, `refusal`, `compared_as` (how a matching rule compares: the LEI's matching
normalizer is now its declaration's) and the made-from-words form (`made_from`, `hash`; format `<name>@<version>`).
A source contract names `check: identifier` with `identifier: <name>`; the engine gets the declaration with it.
Words are NFKC, full case folding and NFKC again, split on what is not a letter or digit (Unicode 15.0: the pinned
crates and the fold table). A source contract's identifier check trims a value as the format does; no LEI in the
9,475,424 rows of the retained ISIN-to-LEI file has outer spaces. A list or mapping where a made id reads text is
refused (no real value is one).

## Parts

- [x] Parity on real values: the shared local store is empty (reset), so the retained captures on this machine were read instead (no provider request): SEC submissions, ownership filings, the ISIN-to-LEI file and 1,373,788 GLEIF golden-copy records. Old Python against the declared formats: `sec_cik` 78,807 distinct, all the same id; `lei` 1,425,504 distinct, 1,425,368 the same value and 136 the same refusal; `name_id@1` 1,441,449, `name_place_id@1` 1,485,488 and `issuer_symbol_id@1` 9,865, all the same id; 0 differ. Every code point (in a word, and 100,000 random four-character strings: 1,212,064 inputs) through all five formats: 0 differ (2026-12-11 10:04 ET)
- [x] Failing test first for each new declaration feature on invented values: `tests/mdm/test_identifier_types.py` (padded number and all zeros, `compared_as`, an id made from words, refused made-id declarations) fails on origin/main with `DeclarationError: unknown keys ['pad', 'refusal', 'refuse_all_zeros']`, `['compared_as']` and `['hash', 'made_from', 'refusal']`; passes here; Rust unit tests in `identifier_types.rs` (2026-12-11 10:04 ET)
- [x] The five files under `rules/identifiers/` (`sec_cik`, `lei`, `name_id`, `name_place_id`, `issuer_symbol_id`); `FORMATS` is built from the declarations only; `rules check` all ok; identifier, quality, profiling, GLEIF contract and matching tests pass (4,443 unit and mdm, 1,051 engine, architecture and edited integration; `cargo test --locked` both crates) (2026-12-11 10:04 ET)
- [x] `_sec_cik`, `_lei`, `_tokens`, `_name_id`, `_name_place_id`, `_issuer_symbol_id`, the hand-written `FORMATS` entries, the Python check-digit families, `lei_check_digit@1`, the engine's `lei` check and `normalize_identifier@lei-v1` arm, and profiling's copy of the name id deleted; the exact-name rule's ids are the declared made ids, not a list (2026-12-11 10:04 ET)
- [x] The Rust engine reads the same declarations: every format, check-digit family and the LEI matching normalizer are evaluated from the declaration in one engine module (2026-12-11 10:04 ET)
- [ ] ~~The engine's hand-written matching normalizers `normalize_identifier@sec-cik-v1/v2` and `crd-v1/v2` declared~~ deferred to 12: the merge rules name them, so declaring them is a matching-rule change of its own
- [x] Learning → skill: data-onboarding REFERENCE "Identifier types" lists the new keys and the made-from-words form, and says the engine reads every declaration; data-profiling points its name id and identifier formats at `rules/identifiers/` and keeps no copy of them; data-quality maps a check digit to the declared type's own reason (no LEI check) (2026-12-11 10:04 ET)
