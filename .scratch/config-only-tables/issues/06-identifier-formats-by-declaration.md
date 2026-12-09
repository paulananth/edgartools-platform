# The five hand-written identifier formats are declared in rules/identifiers

Type: task
Status: open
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

## Parts

- [ ] Parity on real values: for every distinct value read from the hosted-equivalent local store (CIKs, LEIs, names, name-and-place pairs, issuer and symbol pairs), the declared format gives the same output or the same refusal reason as the Python (counts per kind in the ticket; no value written)
- [ ] Failing test first for each new declaration feature on invented values: pad, not-zero, mod 97, derived id (fails today: the declaration language has none)
- [ ] The five files under `rules/identifiers/`; the `for _name in TYPES` loop now covers them; `rules check` and the identifier tests pass
- [ ] `_sec_cik`, `_lei`, `_tokens`, `_name_id`, `_name_place_id`, `_issuer_symbol_id` and the hand-written entries of `FORMATS` deleted
- [ ] The Rust engine reads the same declarations (one definition, never two)
- [ ] Learning → skill: data-onboarding REFERENCE "identifier types" lists the new keys; or "none"
