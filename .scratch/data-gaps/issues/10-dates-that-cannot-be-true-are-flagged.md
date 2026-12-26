# Dates that cannot be true are flagged

Type: task
Status: open
Kind: loader issue
Blocked by: none

The source's own error, not flagged. Read on the hosted store as the catalog reader, 2026-12-20.

| Table | Rows |
|---|---|
| `company_fact`: the period ends after the filing | 16,764 of 100,533,382 (some state a future period on purpose) |
| `company_line_item`, `company_line_item_input`: the same | 45 and 32 |
| `insider_position`: a transaction after the filing | 3 |
| `thirteenf_filing`: the report date a thousand years ahead | 1 |
| `report_filing`: the report date in 2045 | 1 |

The stored value stays as filed. A date like these becomes "the latest" in any answer that asks for it.

**Question asked:** Report and 13F filings carry the landing check `report_date_not_after_filing_date`, which flags such a row in its landing report and keeps the date as filed; insider lines and line items carry none. Asked: 13F filings with a report date later than the filing (1), insider transactions dated after the filing (3); AutoOntology gave the store's own count. The audit's `date after it was recorded` gives the rest.

## Checklist

- [ ] Read a few of each against the filing: the source's error, or ours
- [x] A business date after its filing date is flagged: insider lines gain `transaction_date_not_after_filed`; report and 13F filings already held it. `tests/contracts/test_a_date_after_its_filing_is_flagged.py` failed first on insider lines (0 flagged), 3 passed after (2026-12-20 15:06 ET)
- [x] A date is compared as a day whatever form it is delivered in: an insider filing's SGML header gives `filed` as YYYYMMDD text, which compared as text never flagged a later transaction (Tessl on #2881). `test_only_a_date_after_the_filing_is_flagged` failed first on the YYYYMMDD form (`[3] == [2, 3]`: the day after the filing unflagged), and now names the flagged rows on every table; 12 pass (2026-12-20 16:02 ET)
- [x] Two values are compared by kind: as days when both read as dates, as amounts when both read as numbers, so a share count delivered as text beside one delivered as a number orders as a number. Failed first: `test_a_part_is_compared_with_its_whole_as_a_number` (main flagged 900 against "1000": `[0, 1] == [1]`); review found the number rules on the first fix (Standards, Spec and GoF on `reviewer`); 175 check tests pass (2026-12-20 16:05 ET)
- [x] Two timestamps are compared with their time of day: a time later the same day as its bound is flagged, where reading both as days let it pass (Tessl on #2885). `test_a_moment_later_the_same_day_is_flagged` failed first on a timestamp and on ISO text (`[] == [2, 3]`). Review (`reviewer`) found a date bound read as midnight and a zoned time beside one without raising `TypeError`: a pair with a day on either side compares as days, and a time without a zone is UTC (`test_a_time_on_the_day_of_a_date_bound_is_not_flagged` failed `[0, 1] == [1]`, `test_a_time_with_a_zone_is_compared_with_one_without` raised `TypeError`); 151 check tests pass (2026-12-20 16:50 ET)
- [x] A whole number is never read as a time: only ISO text (a day, YYYY-MM-DD, YYYYMMDD or a week date, with a time after T or a space) is a date or a moment, and a number delivered as a number is an amount (Tessl on #2890: `2026030290100` read as 01:00). `test_whole_numbers_that_look_like_times_compare_as_amounts` failed first (`[] == [0]`, as a number and as text). Review (`reviewer`) found an ISO week date read as text: it orders as its day and keeps a time it states (`test_an_iso_week_date_orders_as_its_day_and_keeps_a_time_it_states`); 154 check tests pass (2026-12-20 19:56 ET)
- [x] The changed insider spec registered on the hosted store: `sync_store.py` reports the hosted store in step with main at 03329c9a1 (2026-12-25 21:42 ET)
- [x] The future periods that are meant stay outside it: a company fact may state a period to come (a maturity, a commitment), so `company_fact` and the line items built from it carry no such check; ticket 11 stops such a period opening a line item's year (its test, 115 rows for 115 expected) (2026-12-20 15:06 ET)
- [x] A time after a lowercase `t` is a time (Tessl on #2895): `test_a_time_after_a_lowercase_t_is_a_time` failed first (`[0, 1] == [1]`) (2026-12-20 20:30 ET)
- [x] Learning → skill: data-quality GENERATE, a business date and its filing date are a `not_after` pair on every table that holds both (2026-12-20 15:06 ET)
