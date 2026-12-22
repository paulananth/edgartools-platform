# An adviser and its LEI are one Company

Type: task
Status: open
Owner: claude

## Question

Form ADV creates an adviser's Company by its CRD, and GLEIF creates the same company by its LEI. When does one record that names two
Companies make them one?

## Decision

Operator, 2026-12-22: "Merge" (a record naming two existing Companies), then "Maybe try lei before finalizing", then, asked "merge when
LEI and name both agree, and send the rest to review?": "Yes". It replaces, for these cases, the rulings of 2026-10-09 ("Keep LEI, lookup
only") and 2026-12-07 (the CIK is withheld, never merged).

1. The LEI and the name both agree: the two Companies merge.
2. Each has its own LEI: two companies, never merged.
3. The LEI agrees and the name does not, or no LEI settles it: a data steward decides.

## Measured on the hosted store (read-only, 2026-12-22)

23,167 filings, 4,715 of them stating an LEI:

| Outcome | Filings |
|---|---|
| Already one Company | 1,156 |
| LEI and name agree, two Companies | 2,803 (2,405 pairs) |
| LEI agrees, name differs | 267 (235 pairs) |
| No Company of GLEIF's holds the LEI | 462 |
| No Company yet, waiting | 27 |

Of the 2,405 pairs 29 hold two CIKs and 3 two LEIs. In 3 pairs GLEIF's record sits on a trust that filed its adviser's LEI, so the names of
that Company's other records must agree too. Comparing names by the spelling of the legal form (`Ltd`, `Limited`) and not letter by letter
took the pairs from 2,309 to 2,405.

## Proof on a disposable store

The real records of the 6,633 Companies concerned (13,991 records), replayed under the rules without this one, then with it. A filing that
lists several CIKs lends none, as its reading does:

| | Companies | Two of one CIK, CRD, LEI or BD number | Reviews |
|---|---|---|---|
| Before | 6,688 | 0 | 0 |
| After: 2,387 merged | 4,301 | 0 | 325 |
| Read again | 4,301 | 0 | 325 |

29 filings agree by LEI and name while another record of the adviser's own Company carries another name. Some are one firm spelled two
ways; others sit on another firm's Company, because the filing lists that firm's CIK (a law firm, a fund, a sister company).

## Parts

- [x] The rule `iapd-adv-lei-and-name`, family `quoted_identifier`, and its step (`bezalel/mastering/quoted.py`): its tests on PostgreSQL and
  MySQL, among them either arrival order, a trust holding the adviser's LEI, two CIKs, two CRDs, a steward's split, and advisers loaded
  before the rule (2026-12-22 14:21 ET)
- [x] A record dated after the load's own time decides nothing yet: found by the replay (`KeyError`), then its own test (2026-12-22 14:21 ET)
- [x] Exercised: the rule's own cases and two with several sources (2026-12-22 14:21 ET)
- [x] `adv-mastering` waits for `gleif-companies` in a load: two merges running beside each other do not see each other's new Company; `load_jobs.py --closure` lists it
  before `adv-mastering` (2026-12-22 14:21 ET)
- [x] The replay above: a second read changes nothing (2026-12-22 14:21 ET)
- [ ] Before the load: silver rows and relationships that name a merged Company follow it. A small load on a disposable store under the
  rules without this one, then with it by several workers, then the finish: no row names a merged-away id, and a second run changes nothing
- [ ] ~~A relationship keeps its start when its Company merges~~ deferred to ticket 36, before the load
- [ ] The operator sees the counts before a load changes the hosted store
- [ ] After the load, read back: the Companies merged, the reviews, and no Company with two CIKs or CRDs
- [ ] ~~The same rule for N-CEN's advisers and registrants~~ deferred to ticket 34: the operator decides; about 151 advisers Form ADV does not list state an
  LEI; 168 registrant pairs agree by LEI and name, and 132 differ, mostly an insurer's separate account stating the insurer's LEI
- [ ] ~~A new trust that files an adviser's LEI joins the Company holding it when that Company has no CIK (rule `nport-registrant-lei`)~~
  deferred to ticket 34: it is so without this rule, and the Company now carries the adviser's CRD too
- [x] The workbook states the rule's conditions and what happens otherwise in words (Standards review): read back from `company.xlsx` (2026-12-22 14:26 ET)
- [x] Correctness review, each fault with a test that failed first: a merge into an alias an earlier merge left; an LEI a filing no longer
  states; a review left open after its two Companies became one; an adviser stating two LEIs, decided by reading order; a review between
  Companies with two LEIs; an adviser on another firm's Company (2026-12-22 14:38 ET)
- [x] A steward's split, for every kind, returns every revision of a record and the records of a master the returning one had absorbed.
  By row, a revised record stayed or went by the order the store read it (4 of 6 cases failed on MySQL):
  `test_a_split_returns_a_record_revised_after_the_merge`, `test_a_split_returns_the_records_of_a_master_the_returning_one_had_absorbed` (2026-12-22 15:05 ET)
- [x] After a split of this rule's merge, a filing that joined later goes back by its CRD and gives way on a CIK the other Company
  states, as a record that stays gives way on the returning Company's LEI; for no other rule, since Securities share tickers: `test_a_split_returns_a_later_filing_by_its_crd_and_leaves_the_cik_it_lists`,
  `test_a_record_that_stays_after_a_split_gives_way_on_the_returning_companys_lei`, `test_a_ticker_two_securities_share_moves_no_record_when_they_are_split` (2026-12-22 15:05 ET)
- [x] A review no longer depends on which of an adviser's filings is read first:
  `test_a_review_does_not_depend_on_which_filing_is_read_first` (2026-12-22 15:05 ET)
- [ ] ~~Advisers already on another firm's Company~~ deferred to ticket 35: they were there before this rule, which sends them to review
- [x] Learning → skill: mdm-engineering CROSS-REFERENCE, "A quoted identifier merges two masters only with an agreeing name" and "A split returns records, not rows";
  refining-rules, "Replay the real records" (2026-12-22 14:21 ET)
