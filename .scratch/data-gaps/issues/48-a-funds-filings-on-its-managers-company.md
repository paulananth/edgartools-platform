# A fund's filings on its manager's company

Status: ready-for-agent

Operator, 2026-12-26: "count how many companies hold another entity's records", then "yes, make the N-PORT LEI rule change".

## Found (hosted store, read-only, 2026-12-26)

- 11 companies hold another entity's records, each a fund and its manager on one company.
- 7: a fund's filings on its manager's company. The N-PORT filing states the manager's LEI, and a matching rule joined by
  that LEI alone.
- 4: an adviser's records on a fund's company. The Form ADV lists the fund's CIK as the adviser's own, and `iapd-adv-cik`
  joins by it.
- Compared: names across sources on 14,047 companies with two or more kinds of source. 189 differ only between scripts and
  7 by word order, so names cannot settle them; the other 105 differences were read. A floor, not the total.

## The N-PORT LEI

The registrant's LEI is a quoted value (`nport_reg_lei`, lookup). `nport-registrant-lei-and-name` merges the registrant's
company with GLEIF's only when the names agree; under another name a data steward decides.

An identifier that leaves a data contract needs a new source code, so the registrant is `sec.nport.registrant.v3`. Its
files are read again at the next rebuild (data-gaps 43); until then the v2 records keep their LEI as an identifier. No
load on data-gaps 43 reads registrant files, so the rules may deploy with the image for those loads.

Measured on the latest N-PORT registrant record of each (2,114; 2,105 state an LEI):

| Outcome | Records |
|---|---|
| Names agree: still joined | 258 |
| Names differ, on one company today: apart, to a steward | 23 |
| Names differ, apart today: to a steward | 2 |
| No GLEIF record for the LEI: the company keeps it for lookup only | 1,822 |

Of the 1,822: no Form ADV custodian record states one of their LEIs, and the issuer link on fund holdings goes through the
GLEIF record they do not have.

## The adviser's listed CIK

Operator, 2026-12-26: "yes, take the adviser CIK join next", then, asked how the rule should work: "Guard funds only".

`iapd-adv-cik` has a `name_guard`: the CIK never joins a Company holding an N-PORT or N-CEN registrant record under another
name. The adviser gets its own Company by its CRD and the CIK is withheld. A filing that no stated LEI settles goes to a data
steward (`possible_same_master`).

Measured on the latest record of each adviser listing one CIK (8,319), read as the reader, 2026-12-26:

| Choice | Effect |
|---|---|
| Names agree on every CIK join | 521 of 6,453 records with an SEC company record apart, mostly one firm spelled differently |
| Guard funds only | 7 records on 4 companies apart, the 4 wrong ones; 1 on a fund of its own name stays |

The guard sees only what is stored. An adviser that arrives before the fund's registrant record holds the CIK, and the
registrant then joins it by CIK. The load order covers the rebuild (`adv-mastering` waits for both registrant loads), not a
fund whose first N-PORT or N-CEN comes after its adviser's filing.

## Checklist

- [x] Rule, reading and cases: `exercise_rules` cases and `test_quoted_identifier_merge.py`; failed on the old reading:
  `test_a_registrants_stated_lei_is_a_quoted_value_and_never_its_identifier` (the LEI was an identifier) (2026-12-26 17:27 ET)
- [x] `yields_to`, which only this LEI used, removed from the merge and the skills; 90 adapter tests and 1,253 contract
  and architecture tests passed (2026-12-26 17:27 ET)
- [x] The removed LEI guarded the SEC-GLEIF name rules (a company holding another LEI is not paired by name). Of the 1,822,
  1,350 hold an SEC company record; 1 has the exact name of a GLEIF record on another company, before the address test
  (read through the name-key index; the passes also fold the spelling of the legal form, not counted) (2026-12-26 17:27 ET)
- [x] GLEIF's load waits for the registrant's: two merges side by side would miss the pair (Spec review) (2026-12-26 17:41 ET)
- [x] Review (Standards, Spec, GoF, `risky-reviewer`): GoF nothing; the rest fixed here; the split case is kept with
  custodian records; Mapping Documents of the five other company sources written (2026-12-26 17:41 ET)
- [x] CI green: #3083 merged (2026-12-26 18:08 ET)
- [ ] ~~The 7 existing joins~~ deferred to the next rebuild (data-gaps 43): a rule change leaves the joins it made
- [ ] ~~The 4 adviser joins at the rebuild~~ deferred to data-gaps 43: a rule change leaves the joins it made
- [x] The guard, its activation check and cases: `test_adviser_not_on_a_fund.py`; the joining case failed before the guard read the rule's setting (`assert not one(db, mine, *trust)`) (2026-12-26 18:08 ET)
- [ ] A fund that arrives after its adviser: the same guard the other way round; the operator's word
- [ ] Learning → skill: CROSS-REFERENCE.md and data-onboarding say a stated LEI is quoted and merges only with an agreeing name; CROSS-REFERENCE.md says when to use a `name_guard`
