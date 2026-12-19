# 18. The batched derive's review findings

Status: resolved

The Tessl review of the batched derive (#2839) found three defects and one advisory point. Each defect is real; each
test below failed on `main` with the assertion named, on PostgreSQL and MySQL.

- [x] Settling a batch deletes only the change rows its own landings recorded, by change id: another delivery's change
  for a table the build lands stays. Test `test_a_change_another_delivery_records_for_a_table_the_build_lands_is_kept`
  failed with `assert ([], 0) == ([('pair_double', 'a', 'pair_total')], 1)`; passes with the fix (2026-12-18 21:42 ET).
- [x] A table that reads only tables built earlier in the same rebuild is built, even when those were empty at the
  start. Test `test_a_table_read_only_from_a_table_built_in_the_same_rebuild_is_built` failed with
  `assert {'pair_total': 2} == {'pair_double': 2, 'pair_total': 2}`; passes with the fix (2026-12-18 21:42 ET).
- [x] Worker processes build on the stores the caller gave (their engines' URLs), not on the configured ones. Test
  `test_workers_build_on_the_stores_they_are_given_not_the_configured_ones` failed with
  `KeyError: "DATA_URL is not set ..."` raised in a worker; passes with the fix, two spawned processes (2026-12-18 21:42 ET).
- [x] A batch's rows are released before the next batch is read (advisory; one line, no test; the derive tests pass, 66 storage and 22 integration) (2026-12-18 21:42 ET).
- [x] Review: Standards, Spec (risky-reviewer) and GoF (reviewer): GoF leave it; fixed a batch's change id summed into the table result, `connect`'s URL type, and the last table's rows kept past the batch. A worker opens no runtime role, as `rebuild`'s own engines open none (2026-12-18 21:42 ET).
- [x] Learning → skill: performance-tuning, "Fix in this order": a worker opens its caller's stores; change rows are consumed by change id; an input an earlier step fills counts (2026-12-18 21:42 ET).
