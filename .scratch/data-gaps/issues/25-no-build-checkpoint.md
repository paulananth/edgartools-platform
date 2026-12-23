# The platform keeps no record of the last links build

Status: open

`silver.build_checkpoint` let the links and held-back builds do nothing when their input had not changed. Operator, 2026-12-23, on
"Losing build_checkpoint or changed_partition would cost only a full recalculation, not data": "Delete it". `changed_partition` stays:
without it every load recalculates every company's line items and measures.

Cost: a finish with nothing new now builds the links in full (about 7 minutes on the full store, chain-state 04).

## Checklist

- [x] No code, schema or grant of the table; contract, architecture and set-aside and links tests pass (2026-12-23 11:32 ET)
- [ ] The table dropped from the hosted store and the shared local store by the owner login, after the new image is promoted (the old one reads the table and its `silver init` makes it), with no load running; the same for each worktree on the shared local store
- [ ] AutoOntology synced: no such table
- [x] Learning → skill: HOSTED-LOADS no longer describes a skip (2026-12-23 11:36 ET)
