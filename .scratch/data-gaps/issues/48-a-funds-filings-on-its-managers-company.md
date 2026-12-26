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
- [ ] CI green
- [ ] ~~The 7 existing joins~~ deferred to the next rebuild (data-gaps 43): a rule change leaves the joins it made
- [ ] The 4 adviser joins: a Form ADV CIK joins a fund's company only when the names agree (operator, 2026-12-26: "yes,
  take the adviser CIK join next")
- [ ] Learning → skill: CROSS-REFERENCE.md and data-onboarding say a stated LEI is quoted and merges only with an agreeing name
