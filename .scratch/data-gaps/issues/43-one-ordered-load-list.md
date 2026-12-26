# One ordered load list for the data fixes

Type: task
Status: open
Kind: missing data
Blocked by: none

**Operator, 2026-12-26:** "prepare to fix data issues but not load". Every fix is made and merged, and what is left to run is this
list. Nothing here has been run.

## Before the first load

1. The loader image built from a `main` commit that holds every merged fix (#3060, #3061, this list's change): a load runs only in
   that image (`infra/load-pipeline/load.sh`, on this Mac: "use mac"), and `image-status.sh` says which commit it has. The
   engine's `contains` test (ticket 29) must be in it.
2. Publish `financial-line-items` version 2 to the hosted RDM (`reload_rdm.py`, ticket 37).
3. Then register the silver specs that changed (tickets 34, 35, 37), as the silver owner.

## The loads, in order

| # | Subpipeline | How | Tickets | What it brings | Size or time |
|---|---|---|---|---|---|
| 1 | `company-named` | normal | 03, 05 | Company records of the bulk filing lists (`sec.submissions.company/named-*`) | 93,331 filers since 2026-07-01, individuals included; 300 minutes, 4 attempts |
| 2 | `filing`, `ipo`, `13f-filings`, `person` | normal, after 1 | 03 | Their filing lists | not timed |
| 3 | `company-facts-part-8` | normal, after 1 | 04, 05, 37 | 21,115 companies' facts; line items and measures rebuilt once | About 20 hours at the earlier loads' rate (2,023 files in 2 hours, 2 workers, 12-17): sized to 8 bundles at once, about 2.5 hours if it scales evenly. A forecast: time the first bundles and stop above 4 hours |
| 4 | `ownership-silver-part-1` to `-4` | normal | 06 | Positions and transactions of filings already mastered; only new files are read | last night's same-size mastering part took under 1 hour |
| 5 | `prospectus` | normal | 09, 21 | Nine prospectus quarters, 7,636 filings | not timed |
| 6 | `ownership-symbols-part-1` to `-4` | forced | 29 | Names for Securities known only by a symbol | not timed |
| 7 | `ncen-class` | forced, after 6 | 29 | Share class names | not timed |

Then: the views applied to AutoOntology, the gap audit again, and one full question run.

## Already loaded, not to be run again

Read from the load logs and counted on the hosted store, 2026-12-26.

- `adv-mastering`, `nport-fund`, `ncen-fund` (tickets 13, 29): forced, this morning, 04:17 to 06:12 ET.
- The six older fund report quarters (ticket 08): eight quarters of reports are in the store. Ticket 08's check that no fund
  holds a value from an older quarter is still to be run.
- The GLEIF parent links (ticket 07): 122,415 direct, 263,284 ultimate.

## Not on the list: the fix is not ready

- Ticket 08, Securities mastered from the older fund report quarters: waits for the lookup size fix (hosted-load-aws 27).
- Ticket 20, why a company reports no parent: the table is not built. Its file is in the bucket only.
- Ticket 29, joining the 124 Securities: no step joins two Securities on a ruling.
- Ticket 35, the Form ADV date held as text: merged only together with its drop and reload, or loads are refused.
- Ticket 36, the JSON columns of the master store: the table design comes first.

## Waits for the operator's permission (a SEC request)

- The 2025 Q3 prospectuses the SEC did not answer for (ticket 21).

The daily company filings of 22 and 23 December need no request: the bulk file holds them (4,208 and 5,138 filings dated those
days, counted in `named-20261224`), and none dated the 24th, a day with no SEC form index (ticket 06).

## Checklist

- [ ] Each load above run and counted against its ticket (on the operator's word to load)
- [ ] Learning → skill
