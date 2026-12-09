# company_split is built from its spec and a rules file

Type: task
Status: resolved
Blocked by: 01

## Question

Move `line_items.split_steps` and its constants into configuration.

## Design to implement

- `sources/sec.company-facts/silver-company-split.yaml` gets `build.steps`: `split_ratio`, `restated`, `split_candidate`,
  `split_tagged`, `split`, written in ticket 01's structured form (no SQL text: the platform is database neutral), with
  `split_ranked` and `split_cumulative` kept for the line items' adjustment and declared in ticket 03.
- `sources/sec.company-facts/splits.yaml` holds the values: the ratio list (`SPLIT_RATIOS`), `tolerance` (0.02), the least
  restated share counts (`SPLIT_FACTS`, 3), the tag names (`SPLIT_TAGS`) and the tag window in days (`SPLIT_TAG_DAYS`, 400).
  The reverse ratios are written out or derived by one declared rule, never a copy.
- Delete `SPLIT_*`, `split_steps`, `split_query` and `build_splits` once proven.

## Parts

- [x] The grammar gains what this build needs and lacks (found by ticket 01's review): a date plus a number of days (`add_days`) and `between`; each operation neutral, run on PostgreSQL and MySQL, and added to the every-operation test. Verified: `test_silver_derived_build.py` 95 passed; `adapter_test.sh` on both engines, a filed ratio 400 days after the split counts and 401 does not (2026-12-09 18:13 ET)
- [x] Parity: on the all-filers `company_fact` (the hosted store, read-only: 391,524 share counts of 387 companies), the configured rows equal today's rows: 147 splits of 96 companies, every column equal, 1.5 s each; invented answers written into `tests/silver_storage/test_company_split_build.py` (2026-12-09 18:13 ET)
- [x] Existing split tests (`tests/integration/test_company_split_silver.py`) pass against the configured build with their answers unchanged; the build call is `derived.run`, and the line item, worker and target tests register or name `company_split` as the line items now read it. Verified: 62 passed with the line item and measure tests (2026-12-09 18:13 ET)
- [x] A changed value in `splits.yaml` changes the rows, shown by a test for each of its five values (ratios, tolerance, least_facts, tags, tag_days); a ratio's reverse follows it, a ratio stated old for new is taken, and a split seen again in a later filing is no new split. Verified on both engines, 6 passed each (2026-12-09 18:13 ET)
- [x] The line items read `company_split` (the landed table) for their split adjustment, and every build of them runs after it: `rebuild` orders them after `company_split` (`test_one_rebuild_after_the_loads_builds_every_derived_table`), and a target's derived steps run in their listed order (2026-12-09 18:13 ET)
- [x] Parity of the line items: on the hosted store (read-only), main's line items query and this one, which reads the declared splits, give the same 33,373 rows for the 96 companies with a split: same keys and every value equal (129 s and 133 s, steered as the build runs) (2026-12-09 18:13 ET)
- [x] Python split code deleted (`SPLIT_RATIOS`, `SPLIT_TOLERANCE`, `SPLIT_FACTS`, `SPLIT_TAGS`, `SPLIT_TAG_DAYS`, `split_query`, `build_splits`; the line items keep only the factor steps over `company_split`); `rules check --source sec.company-facts` ok (2026-12-09 18:13 ET)
- [x] Hosted: the changed `company_split` spec registered as the deployer (`deploy-silver.sh` with `deployer.env`, from main at the merge, no AWS); the hosted registry's spec holds the build (reads `company_fact`, 21 ratios, five steps); a repeat registers all 96 specs unchanged (2026-12-09 18:31 ET)
- [x] Catalog and the repository spec test read each spec file as registration does (`spec_file`), so a spec's values from a rules file are read in: `tests/unit` silver, spec, catalog set 674 passed (2026-12-09 18:13 ET)
- [x] Learning → skill: company-financials "Share counts and per-share figures are on the latest share basis" points at `splits.yaml` (2026-12-09 18:13 ET)
