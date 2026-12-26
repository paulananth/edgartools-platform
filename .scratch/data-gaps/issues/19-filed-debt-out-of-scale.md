# Total debt that is out of scale or breaks between years

Type: task
Status: resolved
Kind: data quality
Blocked by: none

Found by asking which companies cut their debt the most from fiscal year 2022 to 2025 (hosted store, 2026-12-22):

- Two small companies' own annual reports file debt about a thousand or a million times too large, so each seems to repay billions.
- A lender's total debt can break between two years: `LongTermDebt` holds the debt of its consolidated trusts in one year's report and
  leaves it out in the next.

Neither is the loader's: the figures are as filed. The declared question leaves both out by its size limits.

## Checklist

- [x] A quality rule flags a line item that is 500 times or more its company's year before and after, with the data-quality skill: test type `out_of_scale`, two checks in `company_line_item`'s spec. Failed first: 24 tests (`KeyError: 'out_of_scale'`, `DID NOT RAISE Blocked`), and an empty year (`TypeError`, found in review); 41 pass. Run with the writer's own code on the hosted store's 1,609,071 figures in 27 s: 510 too large, 727 too small, no figure changed; the same counts in SQL (2026-12-22 10:02 ET)
- [x] The opposite slip is flagged too (found while measuring): more figures are a 500th or less of their years than 500 times or more, most of them K times out. The first and last year are judged on the large side only, since a young company's first years are small (2026-12-22 10:02 ET)
- [x] The outside standard for a lender's consolidated trust debt is read before the total-debt list changes: US GAAP counts it, and the lender's latest report gives it in no undimensioned concept, so the list stays (research 02, section 2) (2026-12-22 10:02 ET)
- [x] A built table's flags are reported for all its rows (found in review): a build lands 50 companies at a time, each batch's counts replaced the last, and a worker process's were dropped, so no derived table's flags were ever told whole. The counts are summed, told once per table and recorded once. Failed first: `(0, 0)` where 2 of 2 rows fail; 75 build tests pass on PostgreSQL and the new ones on MySQL (2026-12-22 10:02 ET)
- [x] Reviewed on three axes: Standards 2 and Spec 2 found, all fixed; GoF none; the report fix reviewed again, nothing found (2026-12-22 10:02 ET)
- [ ] ~~The hosted store holds the spec with the two checks~~ deferred to the next hosted load: it registers every committed spec first, and registering this one names every company for a rebuild (55 minutes on 2026-12-22), so doing it alone would build the same figures twice
- [x] Learning → skill: data-quality (`out_of_scale` in SKILL, WORTH and GENERATE), company-financials (a figure out of scale is flagged, never changed; a lender's trust debt) (2026-12-22 10:02 ET)
