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

**Question asked:** No check flags them. Asked: 13F filings with a report date later than the filing (1), insider transactions dated after the filing (3); AutoOntology gave the store's own count. The audit's `date after it was recorded` gives the rest.

## Checklist

- [ ] Read a few of each against the filing: the source's error, or ours
- [ ] One quality check for a business date after its filing date, for every fact that has both, written with the data-quality skill
- [ ] The future periods that are meant (a maturity, an expected payment) are outside the check, with the reason
- [ ] Learning → skill
