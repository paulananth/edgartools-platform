# Move the remaining append silver tables to upsert

Type: task
Status: open
Blocked by: 24

## Question

Twelve silver specs still say `load_mode: append` (the ownership, prospectus, registration, IPO, company-facts, ADV, N-PORT holdings and 13F holdings tables). Each refuses a changed row on the first daily load that delivers a restated key. Change each spec to `upsert` and update its hosted registry record, so no daily load stops on a changed row. Needs ticket 24 (`register` accepts the change) to avoid a hand update per table.

## Checklist

- [ ] Each of the twelve specs says `upsert`; Mapping Documents regenerated; `rules check` passes
- [ ] Hosted registry records updated; one hosted daily load of each source lands
- [ ] Learning → skill: none (the rule is in TARGETS.md)
