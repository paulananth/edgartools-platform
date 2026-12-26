# A rule joins only on what the form identifies

Status: open

Operator, 2026-12-26: "remove all my guess rules, check against reality and keep only true rules"; "data profile
must support the rules"; "You can identify in a form unique identifiers and relationships and related data".

So a matching rule may join or create only on an identifier that the data profile shows names one thing. A name, a
trading symbol or a share title is related data. A record with no identifier waits.

## Measured on the hosted store, read as the catalog reader, 2026-12-26

A join is checked where another source on the same master states an LEI.

| Rule | Joins | Could be checked | Disagreed |
|---|---|---|---|
| `sec-gleif-name-city-or-postcode` | 4,788 | 863 | 30 |
| `sec-gleif-name-jurisdiction` | 3,333 | 871 | 18 |
| The three `iapd-adv-custodian-name*` rules | 1,261 | 0 | none checkable; of 404 custodian names that file an LEI, 41 name two or more |
| `form4-security-issuer-symbol` | 1,539 Securities made | SEC symbol list only | 263 symbols SEC does not list; 339 companies with no list |
| `form4-security-issuer-stock` | none yet | the pairs it would join | SEC's list supports the filed symbol for 17 of 94 |

A disagreement is the filer's quoted LEI, not a wrong join (the lookup below). Identifier values on two masters: CRD 1, ISIN 21, LoanX 60, SEDOL 17. Company
masters holding two of one identifier: CRD 2 accepted and 5 in review, CIK 1 in review.

## Parts

- [x] The GLEIF disagreements sorted: 8 are filers' errors, 40 cannot be told, no bad join found (hosted, read-only) (2026-12-26 15:15 ET)
- [x] The `iapd-adv-lei-and-name` merges counted: no company master holds two LEIs (hosted count above). An adviser only quotes its LEI, so this does not show that every merge is right; each also needed the name to agree (2026-12-26 15:15 ET)
- [x] The identifier rules checked for one value on two masters: counts above (2026-12-26 15:15 ET)
- [ ] The identifier values on two masters: cause found
- [x] The two GLEIF name rules stay (operator, 2026-12-26: "Keep them"): name plus place, no bad join found where checkable (2026-12-26 15:23 ET)
- [x] All 48 quoted values looked up in the captured GLEIF file of 2026-09-11: 19 are not LEI-shaped, 15 are not in it, 10 belong to another name, 4 are the same name's retired LEI; no bad join (2026-12-26 15:23 ET)
- [x] A record a source's rules leave unplaced records why: `test_step_6_a_record_left_waiting_has_a_recorded_reason` (it failed with `0 == 1` once the name rules were gone) (2026-12-26 15:28 ET)
- [x] One open reason at a time: a conflict keeps its one review and replaces an earlier waiting one: `test_two_companies_holding_the_lei_send_the_registrant_to_review` (the wider version left two reviews) and `test_a_waiting_review_gives_way_to_the_reason_a_later_delivery_brings` (2026-12-26 15:40 ET)
- [x] The adviser-to-custodian link test states the new answer: a custodian named only by name has no Company, so no link; CI failed on it with `assert 2 == 3` (2026-12-26 15:55 ET)
- [ ] `form4-security-ticker` and `ncen-class-ticker`: the operator's ruling, since each joins on a trading symbol
- [x] The three custodian name rules and the three Form 4 rules that join or create a Security are removed: `test_a_symbol_no_security_holds_creates_and_joins_nothing`, `test_a_filing_never_joins_by_the_issuer_and_symbol_another_filing_holds`, `test_the_real_policy_never_joins_a_custodian_by_its_name` failed on the old rules; ticket 43 row 6a, only for the stock rule, removed (2026-12-26 15:15 ET)
- [ ] The name-match family, its keys and the reading columns no rule reads are removed
- [ ] The data profile records, for each form, the unique identifiers, the relationships and the related data, and a
  script reports each matching rule's evidence; no rule without it
- [ ] Joins already made by a removed rule counted, and their repair planned; any forced load added to ticket 43
- [ ] ~~Joining the Securities a Form 4 made twice~~ deferred to 29: each pair needs evidence first
- [x] Learning → skill: REFINING-RULES, "A rule joins or creates only on what the form identifies"; mdm-engineering, a name is not an identifier; security-master, Form 4 (2026-12-26 15:15 ET)
