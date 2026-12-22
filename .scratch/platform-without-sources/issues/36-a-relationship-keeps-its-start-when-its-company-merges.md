# A relationship keeps its start when its Company merges

Type: task
Status: resolved
Owner: claude

## Question

A relationship no source dates starts when the platform first saw it. The links build read each record's newest revision and took the
earlier start from the relationship the last build stored, found by an id that holds the two masters' ids. Operator, 2026-12-22, on a
start lost by a split as well as a merge: "Fix this too".

**Root cause:** the start was kept in the output of the last build, not found in the records. A merge or a split gives the relationship a
new id, so the start was not found again; and an earlier revision loaded before the first build was never seen at all. The records hold
every revision, and nothing deletes one.

**Measured on the hosted store, read-only:** 2,841 starts are later than the records' own earlier revision shows (1,309 `ISSUED_BY`, 792
`INVESTMENT_ADVISER_TO`, 540 `IS_SUBFUND_OF`, 200 `EMPLOYED_BY`).

## Parts

- [x] A test per side (2026-12-22 18:17 ET): `test_a_start_survives_a_merge_and_the_split_that_undoes_it` merges the source, and
  `test_a_start_survives_the_merge_of_the_company_a_link_points_to` the target Company, on PostgreSQL and MySQL
- [ ] ~~The links build finds a stored relationship by its masters as they are after the merge~~ deferred to none: the build reads no stored
  relationship, the records give the start
- [x] Two relationships that become one keep the earlier start (2026-12-22 18:17 ET): `test_two_relationships_that_become_one_start_at_the_earlier…`
- [x] A link no source dates carries the earliest time of the unbroken run of its record's revisions that state it (2026-12-22 17:50 ET):
  `tests/storage_adapters/test_links_follow_a_merge.py`, nine tests on PostgreSQL and MySQL; six failed first, such as
  `assert '2026-04-01…' == '2026-02-01…'` for a later file moving a start
- [x] A merge, and the split that undoes it, leave each start as it was (2026-12-22 17:50 ET): the same file, one relationship and two that become one
- [x] Every hosted relationship calculated from the records alone (2026-12-22 17:50 ET): 811,066 rows, 2,841 starts earlier, none later, and
  none that silver holds missing; no two rows share one id and start
- [x] The build reads no earlier result of its own (2026-12-22 17:50 ET): the stored starts, and the code that matched them, are out; the mastering
  tests pass on PostgreSQL and MySQL
- [x] Review (2026-12-22 18:17 ET): a first sighting earlier than a fund's profile dropped the link (its own test
  in `tests/contracts`); an ended link opened again from its first day (its own test); `keeps_start` is described as it
  works, the earliest start among the records that state the link; the three integration tests that stand in for the calculation pass
- [x] Learning → skill (2026-12-22 17:50 ET): `skills/data-modeling/SKILL.md`, "Dates"

## Limits

- A revision that states no relationship at all is not read by the links build, so a link that stopped for exactly that revision and came
  back keeps the start it had before the gap.
- A record that names another source record of the same master, or states a dated start between two undated ones, begins its run again.
- Two records of one pair of masters that first state the link at the same time with different properties would give two rows of one id
  and start, which the write refuses. The hosted store has none.
