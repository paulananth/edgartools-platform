# Some golden records have no name

Status: open

Found grading AutoOntology (2026-12-24): a ranking that keeps named records only drops real ones. Measured on the hosted
store, private fund filings of March 31, 2026: 115 of 9,449 reporting advisers' Company records have an empty name. At
least one registered fund with a large securities loan value has no name on its fund record.

## Counts

Read on the hosted store as the catalog reader, 2026-12-24, through the master views.

| Entity type | Records | No name | Where the unnamed ones are |
|---|---|---|---|
| Company | 2,969,677 | 174 | all held in review |
| Fund | 138,887 | 96 | all held in review |
| Security | 458,916 | 27,240 | 27,239 accepted, 1 in review |
| Person | 55,561 | 0 | |

## Causes

A record held in review publishes no field, so it has no name.

- **Company, 174:** each carries a Form ADV filing, the cause ticket 13 fixed in the rules. Ticket 13's hosted
  reload of Form ADV is still open.
- **Fund, 96:** each holds two identifiers of one kind: 62 hold two series ids and one LEI, 30 one series id and two
  LEIs, 4 two of each. That the LEI matching rule is what joins two series is read from the rules, not yet tested.
- **Security, 25,698:** made from a Form N-CEN share class. The filed class name is published as the title of class
  and no source states a name.
- **Security, 1,539:** made from a Form 4 symbol no Security held. The record reads the issuer and symbol only, so
  no title and no name. 2 more come from OpenFIGI, cause not read.

## Checklist

- [x] Count records with no name by entity type and source: the table and causes above, hosted store (2026-12-24 20:45 ET)
- [x] Find why a Company, Fund or share class record has no name: the causes above (2026-12-24 20:45 ET)
- [ ] The cause for the 2 OpenFIGI Securities
- [ ] Company: Form ADV reloaded on the hosted store (ticket 13), after the running question run ends
- [ ] Fund: two series that file one LEI stay two funds, and a series with two LEIs stays accepted (needs a ruling)
- [ ] Share classes: the name a share class Security takes (needs a ruling)
- [ ] Form 4 Securities: the name they take (needs a ruling)
- [ ] Reload the records each fix reaches
- [ ] Learning → skill
