# Move the remaining append silver tables to upsert

Type: task
Status: open
Blocked by:

## Question

Twelve silver specs still say `load_mode: append` (the ownership, prospectus, registration, IPO, company-facts, ADV, N-PORT holdings and 13F holdings tables). Each refuses a changed row on the first daily load that delivers a restated key. Change each spec to `upsert` and update its hosted registry record, so no daily load stops on a changed row. Needs ticket 24 (`register` accepts the change) to avoid a hand update per table.

## Checklist

- [x] Each of the ten silver specs (and the three OpenFIGI profile summaries) says `upsert`; Mapping Documents regenerated and unchanged (they hold no load mode); `rules check` and 577 silver, shape, catalog and mapping tests pass (2026-12-03 06:37 ET)
- [x] Hosted registry holds all 38 specs: `deploy-silver.sh` with the hosted owner login created the 20 missing tables (fund tables, `nport_fund_report`, `private_fund_report`) and left 25 unchanged (2026-12-03 07:56 ET)
- [ ] The mirror holds the 20 added tables, every one REPLICATING (`ALTER_MIRROR` add-only applied on the operator's word; listing still at 26 tables at 07:55 ET, watcher running)
- [ ] One hosted daily load of each source lands
- [x] Learning → skill: HOSTED-LOADS.md names the fix for a failed `REFERENCE` or `MIRRORED` check; HOSTED-MIRRORING.md names the extra the add needs and the listing's lag (2026-12-03 06:37 ET)
