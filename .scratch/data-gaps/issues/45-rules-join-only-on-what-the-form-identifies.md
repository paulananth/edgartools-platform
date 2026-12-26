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

Of the 48 GLEIF disagreements, 8 name a different entity: in each, Form ADV quotes an LEI that belongs to someone
else (a data vendor, an affiliate, a parent or an unrelated firm), so the name join is right. 40 cannot be told: the
quoted LEI is on no GLEIF record held. Identifier values on two masters: CRD 1, ISIN 21, LoanX 60, SEDOL 17. Company
masters holding two of one identifier: CRD 2 accepted and 5 in review, CIK 1 in review.

## Parts

- [x] The GLEIF disagreements sorted: 8 are filers' errors, 40 cannot be told, no bad join found (hosted, read-only) (2026-12-26 15:15 ET)
- [x] The `iapd-adv-lei-and-name` merges checked: no company master holds two LEIs, so no merge joined two (hosted count above) (2026-12-26 15:15 ET)
- [x] The identifier rules checked for one value on two masters: counts above (2026-12-26 15:15 ET)
- [ ] The identifier values on two masters: cause found
- [ ] The GLEIF name rules and `form4-security-ticker`: the operator's ruling, since each joins on related data
- [x] The three custodian name rules and the three Form 4 rules that join or create a Security are removed: `test_a_symbol_no_security_holds_creates_and_joins_nothing`, `test_the_real_policy_never_joins_a_custodian_by_its_name` (2026-12-26 15:15 ET)
- [ ] The name-match family, its keys and the reading columns no rule reads are removed
- [ ] The data profile records, for each form, the unique identifiers, the relationships and the related data, and a
  script reports each matching rule's evidence; no rule without it
- [ ] Joins already made by a removed rule counted, and their repair planned; any forced load added to ticket 43
- [ ] ~~Joining the Securities a Form 4 made twice (ticket 29)~~ held: each pair needs evidence first
- [x] Learning → skill: REFINING-RULES, "A rule joins or creates only on what the form identifies"; mdm-engineering, a name is not an identifier; security-master, Form 4 (2026-12-26 15:15 ET)
