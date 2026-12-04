# N-CEN directors and chief compliance officers are persons: master them

Type: task
Status: open
Blocked by: ticket 10 (the registrant silver tables)

## Question

The directors and chief compliance officers of a Form N-CEN registrant are persons, and a registrant's board persists across filings and across the registrants of one fund complex. Today they land in silver only (`ncen_registrant_director`, `ncen_registrant_compliance_officer`), with the name columns marked `personal`. Master them as the Person kind, linked to their registrant (a Company master by CIK) by a relationship, identified by the CRD number the file gives some of them.

Evidence (2026q1, counts only; operator asked "Ncen registrant is a company should it not go through mdm director and other people are persons"):

| | Rows | With a CRD number | Distinct CRDs | CRDs with two names |
|---|---|---|---|---|
| directors | 11,496 | 1,577 (14%) | 336 | 18 |
| compliance officers | 1,934 | 1,114 (58%) | 202 | 15 |

The directors' names: 2,209 distinct, 1,072 of them under two or more registrants. Most directors carry no identifier, so identity by name needs the operator's word on what "same person" means (the name-id rules in `skills/data-profiling/NAME-IDS.md`; a name alone never joins).

## Checklist

- [x] CRD's reliability profiled over all four retained quarters (a table of people report, per the data-profiling skill): fill rate, ids with two spellings, names under two parents (2026-12-03 21:37 ET; counts below, from the four retained quarterly files, run once)
  - The CRD column is never blank: "N/A" stands in for no CRD, and every other value is a 9-digit number. Counting "N/A" as missing:
  - Directors: 24,150 rows, 3,195 with a CRD (13.2%), 557 distinct CRDs, 22 CRDs under two spellings of the name, 3 names under two CRDs. 3,297 distinct names, 1,510 under two or more registrants. 558 rows without a CRD carry a name that has a CRD elsewhere.
  - Chief compliance officers: 3,401 rows, 1,693 with a CRD (49.8%), 276 distinct CRDs, 26 under two spellings, 3 names under two CRDs. 580 distinct names, 300 under two or more registrants. 80 rows without a CRD carry a name that has a CRD elsewhere.
- [x] Decision recorded by the operator: how a director or officer with no CRD is identified (an id made from the name and the registrant's complex, or left silver-only) (2026-12-03 21:38 ET; operator, "Yes, CRD only", answering the recommendation: a person with a CRD is a Person master; a person without one stays in silver only, and a name never joins. Evidence: the profile above, 87% of director rows and 50% of officer rows carry no CRD, and one name can be two people on unrelated boards)
- Finding (2026-12-03 22:02 ET): the CRD "000000000" is a stand-in (167 director rows under 42 names, 14 officer rows, four quarters); the reading sets it aside with "N/A" and blank.
- Finding (2026-12-03 22:02 ET): the matching normalizer strips a CRD's leading zeros, but the store keeps the value as filed; two datasets that file the same padded CRD therefore never find each other's master (local proof: 536 stored identifiers, 531 distinct, five people twice). With the zeros stripped in the reading the same files give 531 and 531. Operator: "yes" (strip the zeros in the readings); done in both readings.
- [x] Person kind's identifier grammar for a CRD, the merge rule and the relationship type (director of, chief compliance officer of) named from the source's own terms, in the rules files (2026-12-03 22:08 ET; `crd` in `rules/merge/kinds/person.yaml` with one binding rule per dataset, listed in policy.yaml; EMPLOYED_BY with capacity director or officer, title "Chief Compliance Officer"; `rules check` and `rules mapdoc check` pass)
- [x] A mastering target for each of the two tables; the Merge Stage loads them on a disposable store, counts only (2026-12-03 22:08 ET; sources `sec.ncen.director` and `sec.ncen.compliance_officer`, one mastering target each, four quarters on a fresh store: 820 Person masters = 556 directors + 275 officers less 11 who are both, 820 stored CRDs all distinct, 1,963 links, nothing set aside or in review; a rerun loads 0 documents)
- [ ] Hosted run and catalog read-back
- [x] Learning → skill: data-profiling (PERIODIC-AND-PEOPLE.md: count an identifier column's stand-ins) and data-onboarding (REFERENCE.md: strip in the reading what the normalizer strips) (2026-12-03 22:08 ET)
