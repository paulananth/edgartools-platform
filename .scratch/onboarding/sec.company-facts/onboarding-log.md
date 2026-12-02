# sec.company-facts: the three decisions and the daily capture

## MDM

None. The facts are the filer's own transactions; the filer is found by its CIK.

## RDM

The taxonomy concept names and units are read as filed. Their meanings come from the standard taxonomies' published pages, which need the operator's permission for the request, so no code set is built here.

## Silver

`company_fact` and its four derived tables stay. `company_fact` is `upsert`: of 81,962 fact keys shared between the retained cohort copy and a fresh copy of three filers, 435 changed their frame and none changed their value, so an append table would refuse a later capture. The derived tables are rebuilt whole when a changed file is named.

## Capture

`capture.yaml` selects each filer named under an annual or quarterly report form (10-K, 10-Q, 20-F, 40-F, amendments and transition forms) in the day's form index and fetches its facts file once. The form list is a choice; adding a form is a line. The reader now selects only `*.json` (the folder also holds its index), so the 368 cohort files are processed again once.

Real day 2026-11-30 (operator-approved requests): 13 filers selected, 13 files, 14 requests. One disposable-store load: 165,485 fact rows from 13 filers, equal to an independent count of the files (one file holds a taxonomy value that is text, not an object; the reader and the count both skip it); 4,117 line items and 7,160 measures built; replay loaded 0 and skipped 13.
