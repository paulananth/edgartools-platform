# The derived tables are built once, after the loads

Status: open
Type: bug

Each day folder is a delivery and each delivery a run, and every run rebuilt the line item and measure tables from every
fact stored. Measured on a local store: 47 new documents took 328 s with 7.0M facts held, against 80 s for 42 documents
early on, so 285 day folders would pass the load machine's 24 hours. Operator, 2026-12-08: "1" (fix the cause first).

## Parts

- [x] A load that is one of several defers its derived builds (`load --defer-builds`), its receipts say so, and `silver derive` builds every derived table once; the finish runs it before the links (7 tests failed first; 585 unit, MDM and architecture tests and 18 worker tests on Postgres pass) (2026-12-08 07:26 ET)
- [x] Proved on a local store: three deferred days loaded (104 new documents in 139 s, 130 in 153 s, 42 in 44 s, against 47 in 328 s before), then one `silver derive` built all four tables in 491 s at 11.6M facts, 741 filers (2026-12-08 07:26 ET)
- [x] Three reviews, `reviewer` (Haiku): GoF nothing; Standards no hard violation, one docstring reworded; Spec no change (only the finish rebuilds, by design as for links, and the runbook says so) (2026-12-08 07:26 ET)
- [ ] A hosted load lands the day folders and the finish rebuilds once
- [ ] The final rebuild's time and memory at full size are measured on the hosted run
- [x] Learning → skill: `skills/performance-tuning` ("find the work each run repeats") and `skills/company-financials` (the finish builds the derived tables) (2026-12-08 07:26 ET)
