# Some golden records have no name

Status: open

Found grading AutoOntology (2026-12-24): a ranking that keeps named records only drops real ones. Measured on the hosted
store, private fund filings of March 31, 2026: 115 of 9,449 reporting advisers' Company records have an empty name. At
least one registered fund with a large securities loan value has no name on its fund record.

## Counts

Read on the hosted store as the catalog reader, 2026-12-24, through the master views.

| Entity type | Records | No name | Where the unnamed ones are |
|---|---|---|---|
| Company | 2,969,677 | 174 | all held in review |
| Fund | 138,887 | 96 | all held in review |
| Security | 458,916 | 27,240 | 27,239 accepted, 1 in review |
| Person | 55,561 | 0 | |

## Causes

A record held in review publishes no field, so it has no name.

- **Company, 174:** each carries a Form ADV filing, the cause ticket 13 fixed in the rules. Ticket 13's hosted
  reload of Form ADV is still open.
- **Fund, 96:** each holds two identifiers of one kind: 62 hold two series ids and one LEI, 30 one series id and two
  LEIs, 4 two of each. The reading lends an LEI as a matching identifier when it is one to one within one quarterly
  delivery; across deliveries it is not. 14,815 series in the captured reports: 108 ever file two or more LEIs, and
  104 LEIs are ever filed by two or more series.
- **Security, 25,698:** made from a Form N-CEN share class. The filed class name is published as the title of class
  and no source states a name.
- **Security, 1,539:** made from a Form 4 symbol no Security held. The record reads the issuer and symbol only, so
  no title and no name. 2 more come from OpenFIGI, cause not read.

## Rulings (operator, 2026-12-24)

- Fund LEI: "Series id only (Recommended)". The series id alone joins a Fund; a series' LEI is kept for lookup.
- Share class name: "Fund name + class (Recommended)". "fund/class", both as filed; a class name that holds the
  fund's name stands alone.

## Form 4 Securities: matching check

Read on the hosted store, 2026-12-24; nothing merged. Of 1,539, 1,470 have a company by its CIK and 69 none. No
other Security holds any of their symbols. Of the 1,470, the company has no other named Security for 1,050, one for
307 and two or more for 113. Of the 307, 124 are a common stock where the filing's share title says common or
ordinary (class letters not compared); the rest are a unit, warrant, fund or other type, or file no share title.

## Why Form 4 made a second Security

Operator, 2026-12-26: "fix the root cause". Read on the hosted store with the two read-only logins, 2026-12-26; nothing
merged. 1,539 Securities are made from Form 4 records alone.

- `form4-security-ticker` finds a Security by the filed symbol only. When none holds it,
  `form4-security-issuer-symbol` creates one, without asking whether the issuer's stock already exists.
- 121 of them have an issuer with exactly one other named Security, a common stock, and a filed title saying common or
  ordinary. 15 of those are held out: a class letter differs or is stated on one side only. 106 are left.
- Of the 106, the real stock holds another symbol in 71 (in 13, one symbol starts the other) and no symbol in 35 (in
  34, OpenFIGI answered). Why the symbols differ is not checked.
- 1,032 have an issuer with no other Security, where creating one is right; 69 have no Company for the CIK.

So the symbol is not enough to find an issuer's stock, and no rule asks by issuer. Joining the pairs cleans up what
exists; the next filing under another symbol makes the next duplicate.

## Checklist

- [x] Count records with no name by entity type and source: the table and causes above, hosted store (2026-12-24 20:45 ET)
- [x] Find why a Company, Fund or share class record has no name: the causes above (2026-12-24 20:45 ET)
- [x] Fund: the series id alone joins; the LEI is lookup only: test_a_fund_record_is_identified_by_its_series_id_alone, failed on main (2026-12-24 21:33 ET)
- [x] Share classes are named "fund/class": test_a_share_class_is_named_by_its_fund_and_class (2026-12-24 21:33 ET)
- [ ] The cause for the 2 OpenFIGI Securities
- [ ] Company: Form ADV reloaded on the hosted store (ticket 13)
- [x] Ruling on the Form 4 Securities (operator, 2026-12-24: "yes, join the 124 and name the rest Company/symbol"): the 124
  whose company has exactly one other named Security, that one common stock, with a filed title saying common or ordinary,
  join it; every other one is named "Company/symbol" (2026-12-24 22:07 ET)
- [x] Form 4 Securities are named "Company/symbol" where no other source names them:
  test_a_form_4_security_is_named_by_its_company_and_symbol, failed first on
  `assert record["fields"].get("name_of_issuer", {}).get("value") == expected` (None); the symbol is as the record keys
  it (letters and digits); another source's name wins: test_another_sources_name_stands_over_the_form_4_name (2026-12-24 23:32 ET)
- [x] Ruling on the cause (operator, 2026-12-26: "fix the root cause"; "Find the issuer's stock first"): a filing naming
  common or ordinary stock, whose symbol no Security holds, joins the issuer's one common stock (2026-12-26 12:57 ET)
- [x] Rule `form4-security-issuer-stock`, both readings stating `issuer_stock`:
  test_a_filing_under_another_symbol_joins_the_issuers_one_common_stock and the three beside it,
  test_only_a_common_stock_whose_issuer_is_known_states_the_id_of_its_issuers_stock, rule cases (2026-12-26 12:57 ET)
- [x] `join` reads a single XML line: test_a_form_4_states_its_issuers_stock_only_where_a_line_names_common_or_ordinary,
  refused `join_shape` before the fix (2026-12-26 12:57 ET)
- [x] A later match rule sees an earlier rule's join in the same load:
  test_a_filing_naming_no_common_stock_in_the_same_load_makes_no_second_security, failed `assert 2 == 1` before (2026-12-26 12:57 ET)
- [x] What real titles state: 30,312 March 2026 filings, 19,724 name common or ordinary stock and no class; 3,980 more
  name one only with a class or series and are left to the symbol (2026-12-26 13:14 ET)
- [x] A line with no title no longer refuses a filing: test_a_line_with_no_title_never_refuses_the_filing, refused
  `join_shape` before (review of #3074) (2026-12-26 13:14 ET)
- [x] A title naming another instrument or a class states nothing (the rule does not guess): the warrant, preferred,
  unit, depositary and class cases of the title test, which the first build matched (review of #3074) (2026-12-26 13:14 ET)
- [x] Quality checks on the title (operator, 2026-12-26: "data quality rules must be written"): filled, and no filler word;
  the writer's own checks on 86,149 lines flag 0 and 5 (2026-12-26 12:57 ET)
- [ ] A check that finds a duplicate Security on every load (a Form 4 Security beside its issuer's one common stock): no
  check type compares two golden records
- [ ] A filing that names no plain common stock (10,588 of 30,312) still creates by symbol when no Security holds it
- [ ] Two filings of one company under two symbols that OpenFIGI states no stock for still make two Securities
- [x] A held symbol is joined first, so a symbol never gains a second holder (`form4-security-issuer-symbol-held`):
  test_a_symbol_a_security_already_holds_never_gains_a_second_holder, failed `assert 3 == 1` before;
  a find-only rule may list its own source as a holder (the policy check refused it) (2026-12-26 13:23 ET)
- [x] A steward can join two golden records (`mdm steward join`, undone by `steward split`): test_steward_join.py
  (2026-12-26 14:03 ET)
- [x] The pairs are picked only where nothing is left to guess (`form4_duplicates.py`):
  test_form4_duplicates_are_picked_without_guessing.py; on the hosted store, 94 pairs of 1,539 Securities made by
  Form 4 alone, read-only (2026-12-26 14:03 ET)
- [x] The 94 pairs checked with OpenFIGI, one request of their symbols: 11 share the other Security's share-class FIGI,
  3 are another security (two units, one depositary receipt), 3 have nothing to compare, 77 symbols are unknown
  (2026-12-26 18:42 ET). The operator: "The 11 confirmed only (Recommended)"
- [ ] Join the 11 confirmed pairs on the hosted store, after store preparation and before the load
- Why fewer than the 124 ruled: that count asked only that a filing's share title say common or ordinary stock. The picker
  also holds out a company with several Securities made by Form 4 or several other named ones, a title naming another
  instrument or a class, and a named Security that states a class.
- Known limit: a company's Securities are those an open ISSUED_BY link names (OpenFIGI, N-CEN class, N-PORT), so a
  class known only from 13F is not counted.
- `steward split` undoes a join while nothing has loaded since: a later record stays on the survivor. Silver and Gold name
  the joined-away master until the next load's finish rebuilds the links.
- [ ] Reload `security_symbols` by forced load, every loaded quarter, so the names reach the hosted store
- [ ] Deploy the image with the engine's `contains` test before the share classes load
- [ ] Reload N-CEN share classes, N-CEN funds and N-PORT funds by forced load, every loaded quarter (a fund record
  not reloaded still carries its LEI, and a fund with two stays in review); split the funds the LEI joined
- [ ] Learning → skill
