# sec.thirteenf.securities: the three decisions

Retained evidence: the fixed cohort folder holds 52 information-table documents (53 files with its receipt). The source masters one Security per CUSIP and keeps every holding line in silver `thirteenf_holding`, keyed by accession number and holding index.

## MDM

The Security master by CUSIP is unchanged: one CUSIP is one Security; FIGI, ticker and SEDOL are lookup only. No new kind or field.

## RDM

The Section 13(f) official list carries an Added or Deleted status per CUSIP. A CUSIP is never a code in RDM (operator, 2026-12-03): RDM is stored in full, published to git and mirrored. The list lands in a silver table whose CUSIP column is `personal`; reading it needs the operator's permission for that request (given for ticket 27).

## Silver

No change: `thirteenf_holding` holds the holdings (append: a filed table never changes, and the row carries no `observed_at`, so a later folder holding the same filing arrives as an identical row).

## Capture

The cohort is fixed. A daily capture of the information table of each 13F-HR filing the daily index names needs the capture command to fetch a filing's information-table document, which it does not do today (it fetches submissions or whole ownership filings). That is a code change to a generic script, so it is ticket 26 and waits for the operator's word to code; the daily folder's inputs line follows with it.

Nothing in this source's configuration changes, so there is no new image, table or hosted run for this ticket.
