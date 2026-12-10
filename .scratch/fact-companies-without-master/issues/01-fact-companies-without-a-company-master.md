# Companies with filed facts but no Company master

Status: open
Type: task

## Question

Why do 37 of the 395 companies in the hosted `silver.company_fact` have no Company master in MDM, and what makes them
resolve?

## What is known

- Measured on the hosted stores on 2026-12-10, after the Gold build (`snowflake_deploy.py gold`) at main #2545:
  - `company_fact`: 37 of 395 companies (239,299 rows) have a CIK that no Company master holds, and 1 of the 37 is set
    aside (`silver.set_aside`).
  - `company_split`: 5 of 96 companies (7 rows), each among the 37.
  - MDM holds none of the 37 CIKs under any kind (`mastering_identifier`, namespace `cik`): no master was made for them.
- Gold's link tests `company_fact_company_key_resolves` and `company_split_company_key_resolves` fail on this. The Gold
  views give these rows the unknown member, so a Gold reader sees no company for them.
- It is not a derived-build defect: `company_split` reads `company_fact`, and its 5 come from the 37.

## Parts

- [ ] Find where each of the 37 stops: no captured submission, a submission whose source extract refuses it, a record
  withheld or deferred in mastering, or a key in another form. Count by cause, from the stores and the captures on the
  machine; no request to SEC without the operator's permission.
- [ ] Fix the cause by configuration or the existing load (a capture, a reload, a rule), with the operator's word for
  any provider request or hosted write.
- [ ] Gold's two link tests pass on the hosted store after the fix.
- [ ] Learning → skill
