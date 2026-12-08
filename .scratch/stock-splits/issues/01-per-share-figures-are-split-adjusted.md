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
- [x] Operator, 2026-12-08: "Yes" to restated share counts defining a split, the filed ratio as support (2026-12-08 14:48 ET)
- [x] Model: a split is the first filing restating a company's share counts by one whole ratio (at least 3 counts, or 2 with an agreeing filed ratio); later sightings of the same split are dropped. Key company, filing, ratio. Company facts carry no share class, so a company is one series (2026-12-08 14:48 ET)
- [x] `silver-company-split.yaml` (may be empty), its derive build `splits` first, mirror list and Gold exposure; three new columns on the line items (`value_as_filed`, `split_new_shares`, `split_old_shares`); MAPPING.xlsx regenerated, `rules mapdoc check` passes (2026-12-08 14:48 ET)
- [x] Adjustment in the line item query (so its inputs and checks see the same figures; GoF consult): a copy filed before a split is multiplied, or divided, by the cumulative ratio of the splits filed after it; measures follow. `test_company_split_silver.py` failed first (no split table, no `build_splits`), 13 cases now pass; 40 database tests and 171 architecture and unit tests pass (2026-12-08 14:48 ET)
- [x] Real check, two captured filers on a disposable store (facts read by a throwaway script, not the production reader): both splits of the first and the reverse split of the second found; adjusted diluted shares smooth across 17 years; EPS x shares / net income between 0.97 and 1.01 in every year but those the filer tagged in thousands (2026-12-08 14:48 ET)
- [ ] Compare with FactSet or Bloomberg figures the operator supplies (kept out of the repository)
- [ ] Hosted: deploy the image, rebuild, read back from Gold
- [x] Reviews, `risky-reviewer` (Sonnet): GoF nothing to restructure; Standards: the condition built by text substitution is a function, and the company-financials rule lands here; Spec: a ratio that does not divide evenly (3-for-1) stopped the whole build (new test failed first with `A figure does not fit DECIMAL(38,10) exactly`; now rounded to 10 places, the filed figure kept), two splits filed one day now take the one whose ratio includes both, unchanged copies are left out before matching ratios. The largest combined ratio measured in any company is about 2.8 million, far within bigint (2026-12-08 14:55 ET)
- [x] The line items keep their columns: a hosted store refuses a changed column list for a registered table, so the filed figure stays in `company_fact` (named by the row's filing and concept) and the ratio in `company_split`; the changed line-item spec has the same shape, so it registers over the held one (checked with `spec.shape`). Only `company_split` is new (2026-12-08 15:09 ET)
- [ ] Hosted: the silver owner registers `company_split` and the line-item spec's new words; the deployer adds `company_split` to the mirror and builds its Gold view
- [ ] Open from the Spec review: the split steps run in each of three builds; a copy of another filing on the split's own date stays unadjusted
- [ ] Some filers tag a share count in thousands for some years (shares 1,000 times too small against EPS and net income): a quality check, its own ticket
- [x] Learning → skill: `company-financials`, the time model: share counts and per-share figures are on the latest share basis, by the copy's filing date; the filed ratio alone is not trusted (2026-12-08 14:55 ET): `company-financials` on the latest copy and splits
