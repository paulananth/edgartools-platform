# Company facts reads the cef, fnd and us-gaap-ebp taxonomies

Status: open
Type: bug

A hosted load stopped `company-facts` on its first daily delivery with `lookup_missing: no key in reference taxonomies`:
the source extract lists its taxonomies, and a file with any other is refused with its whole bundle. Operator, 2026-12-08:
"yes, stop the capture and fix the taxonomy".

Measured on the captured files (counts only): of 28,661 daily files, 132 use `cef` (31 filers), 11 `us-gaap-ebp`
(2 filers) and 3 `fnd` (1 filer). No other taxonomy is unlisted.

## Parts

- [x] The three taxonomies have their assertion, reference line and `concepts_` table in `facts.yaml` (tests in `tests/engine/test_company_facts_reading.py` failed first with `lookup_missing`, 5 of 28; 28 pass) (2026-12-08 06:31 ET)
- [x] The changed reader on real captured files refuses none: the 146 files using a new taxonomy, the 50 largest, and every 50th of all files (581) (2026-12-08 06:31 ET)
- [ ] A hosted load lands the daily deliveries; the changed rules also read the cohort files again
- [ ] NVIDIA's line items and measures are read back from Gold
- [x] Learning → skill: `skills/data-operations/HOSTED-LOADS.md`, "Deploying the machine": register changed silver specs before a new image loads (2026-12-08 06:31 ET)
