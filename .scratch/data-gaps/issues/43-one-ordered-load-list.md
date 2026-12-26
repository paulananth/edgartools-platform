# One ordered load list for the data fixes

Type: task
Status: open
Kind: missing data
Blocked by: none

**Operator, 2026-12-26:** "prepare to fix data issues but not load". Every fix is made and merged, and what is left to run is this
list. Nothing here has been run.

## Before the first load

1. Run from a checkout of `main` that holds every merged fix, on this Mac ("use mac").
2. Register the silver specs that changed (tickets 34, 35, 37), as the silver owner.
3. Publish `financial-line-items` version 2 to the hosted RDM (`reload_rdm.py`, ticket 37).

## The loads, in order

| # | Subpipeline | How | Tickets | What it brings | Size or time |
|---|---|---|---|---|---|
| 1 | `company-named` | normal | 03, 05 | Companies of the bulk filing lists (`sec.submissions.company/named-*`) | 93,331 companies that filed since 2026-07-01 |
| 2 | `filing`, `ipo`, `13f-filings`, `person` | normal, after 1 | 03 | Their filing lists | not timed |
| 3 | `company-facts-part-8` | normal, after 1 | 04, 05, 37 | 21,115 companies' facts; line items and measures rebuilt once | not timed; estimate before starting |
| 4 | `ownership-silver-part-1` to `-4` | normal | 06 | Positions and transactions of filings already mastered; only new files are read | last night's same-size mastering part took under 1 hour |
| 5 | `registration`, `prospectus` | normal | 09, 21 | Nine prospectus quarters, 7,636 filings | not timed |
| 6 | `ownership-symbols-part-1` to `-4` | forced | 29 | Names for Securities known only by a symbol | not timed |
| 7 | `ncen-class` | forced, after 6 | 29 | Share class names | not timed |

Then: the views applied to AutoOntology, the gap audit again, and one full question run.

## Already loaded, not to be run again

Read from the load logs and counted on the hosted store, 2026-12-26.

- `adv-mastering`, `nport-fund`, `ncen-fund` (tickets 13, 29): forced, this morning, 04:17 to 06:12 ET.
- The six older fund report quarters (ticket 08): eight quarters of reports are in the store.
- The GLEIF parent links (ticket 07): 122,415 direct, 263,284 ultimate.

## Not on the list: the fix is not ready

- Ticket 20, why a company reports no parent: the table is not built. Its file is in the bucket only.
- Ticket 29, joining the 124 Securities: no step joins two Securities on a ruling.
- Ticket 35, the Form ADV date held as text: merged only together with its drop and reload, or loads are refused.
- Ticket 36, the JSON columns of the master store: the table design comes first.

## Waits for the operator's permission (a SEC request)

- Daily company filings of 22 to 24 December 2026 (ticket 03).
- The 2025 Q3 prospectuses the SEC did not answer for (ticket 21).

## Checklist

- [ ] Each load above run and counted against its ticket (on the operator's word to load)
- [ ] Learning → skill
