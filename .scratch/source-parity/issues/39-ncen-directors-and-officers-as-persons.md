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

- [ ] CRD's reliability profiled over all four retained quarters (a table of people report, per the data-profiling skill): fill rate, ids with two spellings, names under two parents
- [ ] Decision recorded by the operator: how a director or officer with no CRD is identified (an id made from the name and the registrant's complex, or left silver-only)
- [ ] Person kind's identifier grammar for a CRD, the merge rule and the relationship type (director of, chief compliance officer of) named from the source's own terms, in the rules files
- [ ] A mastering target for each of the two tables; the Merge Stage loads them on a disposable store, counts only
- [ ] Hosted run and catalog read-back
- [ ] Learning → skill: data-modeling or data-onboarding line the ticket changed, or "none"
