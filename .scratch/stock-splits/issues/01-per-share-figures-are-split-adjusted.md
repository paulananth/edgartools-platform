# Per-share figures and share counts are split-adjusted

Status: open
Type: feature

Operator, 2026-12-08: "Yes /plan using data onboarding", "Must align with market data providers like FactSet and
Bloomberg"; the plan was approved.

Problem: a line item takes the latest-filed copy of its year. A filing restates only the years it shows, so older years
stay on the share basis from before a split, and per-share growth across the boundary is wrong.

Approved design: a split event table in silver (ratio as new shares per old share, effective date, confirmation); only a
ratio confirmed by the filer's own share counts adjusts anything; the factor of a value follows the filed date of the
copy used; share units are multiplied, per-share units divided; as-filed value and factor are kept.

## Parts

- [x] Research note restored (it was missing from `main`) with a section on splits (2026-12-08 14:06 ET)
- [x] Profile the split ratios over the captured files (`research/02-split-profile.md`): 1,286 of 2,551 tagged events confirmed; 154 stated the other way round; 1,244 restatements with no tag (2026-12-08 14:06 ET)
- [ ] The operator approves the findings, and whether restated share counts, not the tag, define an event
- [ ] Model the split event (data-modeling)
- [ ] Silver table spec, mirror entry, Gold view
- [ ] Adjustment in the line items and measures, tests first (a split before the restated window fails today)
- [ ] Real check on a disposable store: shares move smoothly, EPS x diluted shares is close to net income
- [ ] Compare with FactSet or Bloomberg figures the operator supplies (kept out of the repository)
- [ ] Hosted: register specs, deploy, rebuild, read back from Gold
- [ ] Learning → skill: `company-financials` on the latest copy and splits
