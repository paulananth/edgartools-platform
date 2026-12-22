# Ultimate parents are found one corporate family at a time

Type: task
Status: open
Owner: claude

## Question

Operator, 2026-12-22: "Nothing should take 4 hours to run". The finish of the load of 2026-12-20 spent 14,992 s (4 h 10 min, on this
Mac) working out ultimate parents. For each date on which any parent link changes, the calculation read every parent link.

**Root cause:** a company's ultimate parent depends only on its own corporate family, but every family was walked on every other
family's dates, so the cost was dates times links.

## Parts

- [x] The calculation splits the links into families (links a chain joins) and walks each on its own dates (2026-12-22 17:19 ET)
- [x] The same answers (2026-12-22 17:19 ET): 60 invented sets with several parents, cycles and disputed links gave the same 3,472 ultimate parents and
  1,358 reviews on both engines, compared once by hash
- [x] A test that failed first (2026-12-22 17:19 ET): `test_thousands_of_families_with_their_own_dates_take_seconds` passed its time limit on the
  engine without this change and takes well under a second with it; `test_a_family_keeps_its_own_dates_beside_another` passes on both
- [x] The whole hosted store's links calculated read-only (2026-12-22 17:33 ET): the calculation took 53 s and the whole build's reading and
  calculation 290 s, on this Mac; each of the 134,980 calculated ultimate parents has silver's identity and first start. Later periods
  and paths were not compared there
- [x] Two families that write one instant in two forms each keep their own text (2026-12-22 17:33 ET; review): every consolidation date the hosted
  store holds is written with the offset `+00:00`, so none changes
- [ ] 13F Securities took 298 min for 8,904 new files in the load of 2026-12-21: its cause found and fixed before the load
- [ ] Learning → skill
