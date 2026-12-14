# The data quality checks register in OpenMetadata

Type: task
Status: open
Blocked by: none

## What to build

Every source has quality rules, and every rule is registered in OpenMetadata as a test case with its failure action and its dimension, so a steward can see the whole register and test it there.

Where it stands (read from the local OpenMetadata and the finance ark on `main`, 2026-12-14): 68 test cases on 21 tables, all with no result. 9 of the 21 source folders have no quality rule at all, and most silver tables state `checks: []`. A rule is written in `quality.yaml` (mastered records and source Dataset Contracts) or in the silver spec's `checks:`; `rules catalog publish` registers both.

Decided (operator, 2026-12-14 09:07 ET: "Agreed" to profile each source first): the rules come from each source's own profile, not from its specs alone, because the silver table already refuses an empty or repeated key and the specs alone would add few rules.

## Done when

- Each source has at least one rule, chosen from its profile with [Choose checks from a profile](../../../skills/data-quality/GENERATE.md), each proved on a real capture on a disposable store before it is written.
- `rules catalog publish` registers every rule, and a read-back lists the test cases by source and shows none missing.
- A rule no engine check kind carries is ticketed to the new-check-kinds ticket, not worked around.

## Parts

- [ ] List each source with its rules today (a table of source, rule count, failure actions) and keep it in this ticket
- [ ] Profile each source that has no rule, with Data Profiling, and keep each `findings.yaml`
- [ ] Choose and write the rules per source with the Data Quality skill (`plan`, `measure`, `decide`, `write`); each measured on a real capture
- [ ] Publish with `rules catalog publish` and read back the test cases by source
- [ ] - [ ] Learning → skill: name the skill line this changes, or write "none"
