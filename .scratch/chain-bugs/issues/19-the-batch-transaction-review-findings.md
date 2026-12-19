# 19. The batch-transaction review's findings

Status: resolved

A Tessl review of an earlier version of the batched derive found two "should fix" and two advisory points. Each was
read against `main`; the operator said yes to the recommendation (2026-12-19: "yes"), and that the quality column on
every table was decommissioned, having been added without approval.

- [x] An append or upsert derived table keyed by the partition is landed whole: only a snapshot is built a batch at a time. Test `test_an_append_table_built_by_partition_is_landed_whole` failed with `Blocked: silver.pair_total: only a snapshot is delivered within partitions`; passes with the fix, PostgreSQL and MySQL (2026-12-19 08:24 ET)
- [x] A batch's pending change rows are found by partition from one grouping, not by scanning every pending row each batch (no behaviour change: the 67 derive storage tests and 22 integration tests pass, the settling tests among them) (2026-12-19 08:24 ET)
- [ ] ~~The combined quality report sums every batch~~ dropped: the operator decommissioned the quality column on every table (added without approval); no reader takes the derive's returned report, and each batch's checks are still recorded by `land`
- [x] A whole rebuild that empties a snapshot: kept as it is; the hosted finish takes the change list, never this path, the floor check stops the derive loudly, and the table is rebuilt from its reads. Written in data-operations `HOSTED-LOADS.md`, the finish (2026-12-19 08:24 ET)
- [x] Review: Standards, Spec and GoF (reviewer): GoF leave it; Spec: a whole-landed append table refuses a changed row, which is the append contract however it lands, so it stays; Standards: this ticket's open parts (2026-12-19 08:24 ET)
- [x] Learning → skill: data-operations `HOSTED-LOADS.md`, the finish: a whole rebuild's empty table stops at the floor check; only a snapshot is built a batch at a time (2026-12-19 08:24 ET)
