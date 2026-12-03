# `silver register` accepts a load mode or wording change

Type: task
Status: resolved
Blocked by:

## Question

A spec whose only changes are `load_mode` and `why` was refused ("a changed spec is registered as a new table"), though the table's columns and key are the same. The registry's record was updated by hand to unblock a hosted load. Make `register` treat those two keys as the same shape, as it does for links and words. A code change: ask before coding.

## Checklist

- [x] A changed load mode records over the held spec; a changed column, key, partition or check is still refused. Failed before the fix on Postgres at the new assertion (`Blocked: silver.<table> holds another spec ... registered as a new table`); passes on Postgres and MySQL (tests/silver_storage/test_delivery.py) (2026-12-02 22:20 ET)
- [x] Learning → skill: TARGETS.md says the registration records the new mode over the held spec (2026-12-02 22:20 ET)
