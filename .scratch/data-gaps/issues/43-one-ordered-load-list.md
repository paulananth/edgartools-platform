# One ordered load list for the data fixes

Type: task
Status: open
Kind: missing data
Blocked by: none

**Operator, 2026-12-26:** "prepare to fix data issues but not load". Every fix is made and merged, and what is left to run is this
list. Nothing here has been run.

## Before the first load

- [ ] The loader image built from a `main` commit that holds every merged fix (#3060, #3061, this list's change): a load runs only in
   that image (`infra/load-pipeline/load.sh`, on this Mac: "use mac"), and `image-status.sh` says which commit it has. The
   engine's `contains` test and its `join` of a single XML line (ticket 29) must be in it.
- [ ] Publish `financial-line-items` version 2 to the hosted RDM (`reload_rdm.py`, ticket 37).
- [ ] Then register the silver specs that changed (tickets 29, 34, 37), as the silver owner.
- [ ] The Form ADV publication date is a date in 20 specs (ticket 35), and a held table whose spec differs refuses every load.
   Before any load: as the reader, count each table's rows and check its captured files still give them back
   ([a held table with a refused spec](../../../skills/data-operations/SKILL.md)); the drop needs the operator's words.
   Then take the 20 tables out of the managed mirror
   ([made again at the source](../../../skills/data-platform/HOSTED-MIRRORING.md#one-mirrored-table-is-made-again-at-the-source)),
   drop each (`bezalel silver drop <table> --runtime-role <role>`, as the silver owner), register its spec, then add the tables
   back to the mirror, still empty, and only then run row 0: the readiness gate refuses a load while the mirror differs from
   its list. Both mirror calls need the operator's words. The 20: `adv_custodian`, `private_fund_report`, `private_fund_primary_adviser`, `private_fund_other_adviser`,
   and the 16 `fund_*` tables of the `iapd.adv.fund` silver specs.
- [ ] Register the two new tables `gleif_parent_exception` and `gleif_parent_exception_reference` (ticket 20) and add them to the
   managed mirror ([HOSTED-LOADS](../../../skills/data-operations/HOSTED-LOADS.md) names both steps). The readiness gate reads the
   committed lists, so an image holding ticket 20 refuses every load until both are done.

## The loads, in order

| # | Subpipeline | How | Tickets | What it brings | Size and time (a forecast, from the logs named) |
|---|---|---|---|---|---|
| 0 | `adv-silver` and all 36 silver subpipelines of `iapd.adv.fund` (every `adv-fund-*` and `adv-private-fund-*` one but the mastering ones, `adv-funds` and `adv-fund-advisers`) | forced, after the drop, register and mirror steps above | 35 | The 20 Form ADV tables, rebuilt from their captured files | not measured: time the first bundles |
| 1 | `company-named` | normal | 03, 05 | Company records of the bulk filing lists (`sec.submissions.company/named-*`), among them the 3,530 companies with figures and no Company (`named-20261224-2`) | 93,331 filers since 2026-07-01, individuals included, in 183 bundles, and 3,530 more companies in 7; about 30 minutes (`company`, 86,910 files in 25, 12-17) |
| 2 | `filing`, `ipo`, `13f-filings`, `person` | normal | 03 | Their filing lists | side by side, each under 4 hours. At 12-17, about 86K files took `person` 50 minutes, `ipo` 1 hour and `filing` 3 hours 46 with fewer bundles than its 4 now; `13f-filings` about 4 hours at one worker and about 2 with its limit of 8 |
| 3 | `company-facts-part-8` | normal | 04, 05, 37 | 21,115 companies' facts in 42 bundles; about 13,600 to read, since 7,524 files are byte-identical to ones already held | 1 to 2 hours at 8 bundles at once (one full bundle ran 21 to 35 files a minute, 12-17) |
| 4 | `ownership-silver-part-1` to `-4` | normal | 06 | Positions and transactions of filings already mastered; only new files are read | under 1 hour: last night's same-size mastering part |
| 5 | `prospectus` | normal | 09, 21 | Nine prospectus quarters, 7,636 filings | not measured: time the first bundles |
| 6 | `ownership-symbols-part-1` to `-4` | forced | 29 | Names for Securities known only by a symbol | not measured: time the first bundles |
| 7 | `ncen-class` | forced, after 6 | 29 | Share class names | not measured: time the first bundles |
| 8 | `gleif-parent-exceptions` | normal | 20 | Why an entity reports no parent: one file, 6,576,354 reason rows and 3,016 reference rows | not measured: watch the first pieces |
| 9 | `nport-security`, `nport-security-other-keys` | forced, after 8 | 46, 08 | An ISIN two Securities hold stays on the older one; Securities of the older quarters (1,312,868 holdings have none) | every quarter, not measured: time the first bundles |

The load's finish then rebuilds line items and measures: every company's, since version 2 changes their build. A full
rebuild took 2 to 3 hours (12-23, 12-26). Then: the views applied to AutoOntology, the gap audit again, and one full question run.

Stop a step that will not finish inside 4 hours, and split it.

Run these by name. `company` also reads the `named` captures and is not on the list: `company-named` covers them.
A company first mastered by step 1 has not been paired with the GLEIF and Form ADV records already loaded: after the loads, ask
the gap audit for companies held twice.

- [ ] 0 `adv-silver` and the 36 silver `adv-fund-*` and `adv-private-fund-*` subpipelines (not `adv-funds`, `adv-fund-advisers`), forced
- [ ] 1 `company-named`
- [ ] 2 `filing`, `ipo`, `13f-filings`, `person`
- [ ] 3 `company-facts-part-8`
- [ ] 4 `ownership-silver-part-1` to `-4`
- [ ] 5 `prospectus`
- [ ] 6 `ownership-symbols-part-1` to `-4`, forced
- [ ] 7 `ncen-class`, forced
- [ ] 8 `gleif-parent-exceptions`
- [ ] 9 `nport-security`, `nport-security-other-keys`, forced

## Already loaded, not to be run again

Read from the load logs and counted on the hosted store, 2026-12-26.

- `adv-mastering`, `nport-fund`, `ncen-fund` (tickets 13, 29): forced, this morning, 05:30 to 06:12 ET, in the image built from
  #3058, which ranks the periods in order; each fund report delivery is one bundle, so #3060 changes nothing for them.
- The six older fund report quarters (ticket 08): eight quarters of reports are in the store. Ticket 08's count of funds
  holding a value from an older quarter is not made: the reader login sees no value's quarter. The order rests on the build.
- The insider filing lists of the recaptured days (ticket 06): `insider-filing-part-4`, this morning.
- The GLEIF parent links (ticket 07): 122,415 direct, 263,284 ultimate.

## Not on the list: the fix is not ready

- Ticket 29, joining the Securities a Form 4 made twice: a steward's join, not a load, run before row 6; until
  then a filing under a duplicate's symbol keeps joining the duplicate.
- Ticket 36, the JSON columns of the master store: the table design comes first.

## At the next rebuild: the joins of the removed rules

**Operator, 2026-12-26:** repair them "At the next rebuild" (ticket 45). Counted on the hosted store that day, read as the
reader from `mdm.match_decision`, records still on the master the removed rule gave them:

| Removed rule | Onto a master that existed | Onto a master the rule made | Still joined |
|---|---|---|---|
| `form4-security-issuer-symbol` | 11,104 | 3,509 (1,539 masters) | 14,613 |
| `iapd-adv-custodian-name` | 349 | 0 | 341 |
| `iapd-adv-custodian-name-form` | 30 | 247 (237 masters) | 277 |
| `iapd-adv-custodian-name-place` | 27 | 608 (607 masters) | 633 |

A rebuild here means the master data cleared first ([HOSTED-RESET](../../../skills/data-operations/HOSTED-RESET.md)), then
loaded under the current rules. **The loads above do not repair these joins**: a record keeps the master it was first bound
to, whatever a later or forced load reads. No command undoes such a join.

- [ ] At the rebuild: no record is joined by a removed rule (the same count is 0)
- [ ] At the rebuild: the registrant files are read as `sec.nport.registrant.v3`, and none of the 7 companies holds both a
  fund's filings and its manager's GLEIF record, and none of the 4 holds both an adviser and a fund (data-gaps 48). No load above
  reads registrant files.

## Waits for the operator's permission (a SEC request)

- The 2025 Q3 prospectuses the SEC did not answer for (ticket 21).
- 24 December: its company filings and facts (tickets 03, 04). The SEC refused that day's form index (403, ticket 06), so
  whether anything was filed is not known. Facts filed on the 23rd after 17:31 ET are not in the bulk file either.

The daily company filings of 22 and 23 December need no request: the bulk file holds their filing lists (4,208 and 5,138
filings dated those days, counted in `named-20261224`).

## Checklist

- [ ] Each load above counted against its ticket (on the operator's word to load)
- [ ] Learning → skill

## Held out of the image

Ticket 36 is built and its stores converted after these loads (operator, 2026-12-26). The master store's new tables (ticket 36) are a draft pull
request, not merged: once it is in the loader image, a load stops until the hosted store matches it.
