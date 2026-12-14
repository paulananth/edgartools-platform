# The data quality checks register in OpenMetadata

Type: task
Status: resolved
Blocked by: none

## What to build

Every source has quality rules, and every rule is registered in OpenMetadata as a test case with its failure action and its dimension, so a steward can see the whole register and test it there.

Where it stands (read from the finance ark on `main` and the local OpenMetadata, 2026-12-14 09:15 ET): OpenMetadata holds 68 test cases on 21 tables, all with no result. The 23 source folders hold 35 checks (12 in silver specs, 23 on mastered records) and 5 fixes; 11 of the 23 sources have no rule at all, and 85 of the 91 silver specs state no check. A rule is written in `quality.yaml` (mastered records and source Dataset Contracts) or in the silver spec's `checks:`; `rules catalog publish` registers both. The 68 cases are more than the 35 checks and 5 fixes: the master-record and identifier cases account for the rest, to be reconciled in the read-back part.

### The register today

| source | silver specs | specs with checks | silver checks | mastered-record checks | fixes | failure actions |
|---|---|---|---|---|---|---|
| gleif | 0 | 0 | 0 | 5 | 2 | exception 1, withhold 4 |
| iapd.adv | 1 | 1 | 1 | 2 | 0 | exception 2, flag 1 |
| iapd.adv.fund | 19 | 0 | 0 | 1 | 0 | exception 1 |
| openfigi | 0 | 0 | 0 | 0 | 0 | none |
| sec.company | 0 | 0 | 0 | 4 | 3 | exception 1, flag 1, withhold 2 |
| sec.company-facts | 6 | 3 | 9 | 0 | 0 | flag 9 |
| sec.filing | 1 | 0 | 0 | 0 | 0 | none |
| sec.ipo | 1 | 0 | 0 | 0 | 0 | none |
| sec.ncen.adviser | 1 | 0 | 0 | 0 | 0 | none |
| sec.ncen.class | 1 | 0 | 0 | 0 | 0 | none |
| sec.ncen.compliance_officer | 0 | 0 | 0 | 0 | 0 | none |
| sec.ncen.director | 0 | 0 | 0 | 0 | 0 | none |
| sec.ncen.fund | 26 | 0 | 0 | 0 | 0 | none |
| sec.ncen.registrant | 24 | 0 | 0 | 0 | 0 | none |
| sec.nport.fund | 1 | 0 | 0 | 1 | 0 | flag 1 |
| sec.nport.registrant | 0 | 0 | 0 | 1 | 0 | flag 1 |
| sec.nport.security | 1 | 0 | 0 | 3 | 0 | flag 2, withhold 1 |
| sec.ownership | 2 | 1 | 1 | 2 | 0 | exception 2, flag 1 |
| sec.prospectus | 3 | 0 | 0 | 0 | 0 | none |
| sec.registration | 2 | 0 | 0 | 0 | 0 | none |
| sec.submissions.person | 0 | 0 | 0 | 2 | 0 | exception 2 |
| sec.thirteenf.filings | 1 | 1 | 1 | 0 | 0 | flag 1 |
| sec.thirteenf.securities | 1 | 0 | 0 | 2 | 0 | flag 2 |
| **total (23 sources)** | 91 | 6 | 12 | 23 | 5 | |

Decided (operator, 2026-12-14 09:07 ET: "Agreed" to profile each source first): the rules come from each source's own profile, not from its specs alone, because the silver table already refuses an empty or repeated key and the specs alone would add few rules.

## Done when

- Each source has at least one rule, chosen from its profile with [Choose checks from a profile](../../../skills/data-quality/GENERATE.md), each proved on a real capture on a disposable store before it is written.
- `rules catalog publish` registers every rule, and a read-back lists the test cases by source and shows none missing.
- A rule no engine check kind carries is ticketed to the new-check-kinds ticket, not worked around.

## Parts

- [x] List each source with its rules today (a table of source, rule count, failure actions) and keep it in this ticket (2026-12-14 09:15 ET): the table above, counted from `main`
- [x] Profile the N-CEN family (2026-12-14 10:17 ET): the six N-CEN sources share one capture (`sec.ncen-datasets/2026q3`, 5.6 MiB, read from the bronze bucket with `s3 cp` only). Loaded on a disposable store: 52 silver tables, 679,513 rows (measured), 9 tables empty for the quarter. The profile gave 655 quality proposals.
- [x] Profile the other sources without a rule and write what the profile shows (2026-12-14 14:26 ET): loaded on a disposable store (read from the captures on this machine) and counted with the writer's own `checks.run`. `sec.prospectus` (9 filings, the 2 capture folders): shares offered at least 1 and over-allotment not above shares offered, both hold on every row, written as guards (`silver-offering.yaml`). `sec.registration` (732 offerings, 27,415 statement lines): the same two checks, 1 offering with a count of zero or below, 0 over-allotment breaches; the statement `scale` column holds `thousands`, `THOUSANDS` and `Thousands`, a reader fix for Refining Rules, not a check. `sec.filing` (448,614 filings of one daily folder, 2,631 files): a report period ending after the filing date, 20 rows (`report_date_not_after_filing_date`, flag); a file number with a `-01` style suffix is a real shape, not a defect. `sec.ipo` (7,958 filings from the same folder): no rule, since the table's key and typed date already refuse what fails (no filing dated in the future, the one closed list `stage` is assigned by the reader). `openfigi`: no new rule, since its contract already defers an invalid FIGI, CUSIP or ISIN check digit and a missing identity (`nonblocking_deferred_reasons`), so a check would repeat it. A source with no rule says so with the count that shows it.
- [x] Apply the worth gate to the N-CEN proposals (2026-12-14 10:17 ET): 312 of 655 proposals are trivial and dropped (64 `missing`, 200 `code_list`, 39 `code_set`, 9 `no_natural_key`; none had a failing row). Of the 198 with failing rows, kept: LEI check digit on 11 columns and one country per LEI on 2 tables. Dropped after a look at the rows: name and `fund_id` disagreements per LEI (a service has many funds; names vary by typing), stand-in values (a reader fix), and two measured cross-field rules that failed no row (a payment type "other" with no description: 0 of 131; securities lending without authorization: 0 of 850).
- [x] Prove the kept rules on real loaded rows (2026-12-14 10:17 ET): the stand-in `N/A` is in 5,678 rows of the 12 LEI columns, so the check as first written flagged 5,851 of 94,845 rows (6.2%), nearly all stand-ins. With `N/A` read as empty in each LEI column's reader (`null_if`), a fresh store loaded with the new specs flags 170 of 94,061 rows (0.18%): the real check-digit failures (30 custodian, 36 pricing service, 14 transfer agent, 10 authorized participant, and 3 to 9 in seven other tables) and the minority country of a LEI (11 and 34 rows). The load's own `checks.run` produced the counts. One table, `ncen_fund_collateral_manager`, is left out: its LEI column is part of the key and "N/A" is its own value, so it cannot be nulled.
- [x] Merge the N-CEN rules (2026-12-14 14:10 ET): the patch applied with the key `dq_checks`: 13 checks in 11 silver specs (11 LEI check digits and 2 one-country-per-LEI) (9 tables of `sec.ncen.fund`, `sec.ncen.registrant`, `sec.ncen.adviser`) and `N/A` read as empty in each LEI column's reader (`null_if`). `rules check` is ok for the three sources, every changed spec passes `silver_spec.check`, the Mapping Documents are unchanged (`mapdoc check`), and 39 contract and engine tests pass. Before and after, measured in the earlier proof: 5,851 of 94,845 rows flagged (6.2%) before the reader edit, 170 of 94,061 (0.18%) after. A store registers these specs again before its next load (`silver register`), and files already processed load again with `--force`, since the reader edit changes what is read. Not in this change: `parts_sum` and `at_least` on the creation-unit percents, whose columns are `VARCHAR` today.
- [x] Add `dq_checks:` to a silver spec on a store that holds the table (2026-12-14 14:10 ET): ticket 02's first part lets a registered spec take a changed `dq_checks:` without a new table (verified by `tests/silver_storage/test_delivery.py::test_a_changed_dq_check_is_recorded_over_the_held_spec_and_adds_no_column` on PostgreSQL and MySQL), so the 13 checks are merged in this ticket's PR. The part as first written: a registered table refuses a changed spec ("holds another spec"), and a load refuses it too, so merging the 11 spec changes breaks the next hosted load of those tables. The two changes are kept as a patch, `evidence/ncen-lei-checks-and-null-if.patch` (the 11 checks and the 11 reader edits; it applies cleanly), to be applied once ticket 02 lets a registered spec take a changed `checks:`. The reader edit changes what is read ("N/A" becomes empty), so it goes through Refining Rules with a before and after.
- [x] Publish with `rules catalog publish` and read back the test cases by source (2026-12-14 14:45 ET): published to the local OpenMetadata from `main` (merged rules); `rules catalog publish` and then `rules catalog check` both report CONFIRMED: 86 quality cases, 2 quality definitions, 28 terms, 158 assets. A direct read of the server's test cases gives 86, equal to the plan, by schema: master records 28, silver 29 (`sec`) and 1 (`iapd`) schemas, sources 18 (`sec`), 3 (`iapd`) and 7 (`gleif`) (the `sec` and `iapd` schemas split on the dot in their names). None missing. The 68 cases of the morning reconcile as 40 configured rules (35 checks and 5 fixes) and 28 master-record identifier limits; the 18 since are the 13 N-CEN checks and the 5 of filing, prospectus and registration. A result per load is ticket 03: 0 per-load results confirmed.
- [x] Learning → skill: `data-quality/WORTH.md` section 5: count on real rows first, null a stand-in in the reader before an identifier check, and a silver spec's `dq_checks:` may change on a held table (2026-12-14 10:17 ET)
