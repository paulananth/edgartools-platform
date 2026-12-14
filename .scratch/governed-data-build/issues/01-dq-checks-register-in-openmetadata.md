# The data quality checks register in OpenMetadata

Type: task
Status: open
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
- [ ] Profile each source that has no rule, with Data Profiling, and keep each `findings.yaml`
- [ ] Choose and write the rules per source with the Data Quality skill (`plan`, `measure`, `decide`, `write`); each measured on a real capture
- [ ] Publish with `rules catalog publish` and read back the test cases by source
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
