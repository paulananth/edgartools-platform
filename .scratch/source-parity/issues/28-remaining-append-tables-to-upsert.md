# Move the remaining append silver tables to upsert

Type: task
Status: open
Blocked by: 24

## Question

Twelve silver specs still say `load_mode: append` (the ownership, prospectus, registration, IPO, company-facts, ADV, N-PORT holdings and 13F holdings tables). Each refuses a changed row on the first daily load that delivers a restated key. Change each spec to `upsert` and update its hosted registry record, so no daily load stops on a changed row. Needs ticket 24 (`register` accepts the change) to avoid a hand update per table.

## Checklist

- [x] Each of the ten silver specs (and the three OpenFIGI profile summaries) says `upsert`; Mapping Documents regenerated and unchanged (they hold no load mode); `rules check` and 577 silver, shape, catalog and mapping tests pass (2026-12-03 06:37 ET)
- [ ] Hosted registry records updated (`register` now records a load mode change, so the next hosted load of each source does it); one hosted daily load of each source lands
- [x] Learning → skill: none; the rule is in TARGETS.md (2026-12-03 06:37 ET)
