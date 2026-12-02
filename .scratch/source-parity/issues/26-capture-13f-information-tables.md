# Capture the information table of each daily 13F-HR filing

Type: task
Status: open
Blocked by:

## Question

The daily capture command fetches submissions and whole ownership filings. Extend it (`--source sec.thirteenf.securities`) to fetch each 13F-HR filing's information-table document that the day's form index names, into `sec.thirteenf.securities/daily-<date>`, and add the daily line to `sources/sec.thirteenf.securities/inputs.yaml`. A code change to a generic script: ask before coding. Every request needs the operator's permission.

## Checklist

- [ ] Capture command extended with a test; a day's folder holds each information table once
- [ ] One disposable-store load on a real day; counts only; replay loads zero
- [ ] AWS one-step run and catalog read back
- [ ] Learning → skill: INSTALL-SOURCE capture note, or "none"
