# Capture the information table of each daily 13F-HR filing

Type: task
Status: open
Blocked by:

## Question

The daily capture command fetches submissions and whole ownership filings. Extend it (`--source sec.thirteenf.securities`) to fetch each 13F-HR filing's information-table document that the day's form index names, into `sec.thirteenf.securities/daily-<date>`, and add the daily line to `sources/sec.thirteenf.securities/inputs.yaml`. A code change to a generic script: ask before coding. Every request needs the operator's permission.

## Checklist

- [x] Capture command made generic: a source's `capture.yaml` (forms, document rules, listing expansion) is read by one loop, so a new document type is a file, not code; `sec.company`, `sec.ownership` and 13F are three such files; 36 unit tests, including an invented source captured with no code and the refusals (2026-12-02 10:12 ET)
- [x] Real day 2026-11-30: 4,922 index lines, 15 13F filings, 15 information tables, 31 requests; one disposable-store load gave 4,243 holding rows from 15 filings, equal to an independent count of the tables; replay loaded 0 and skipped 15; the reader now selects only information tables (`files:` on its pass), since the folder also holds its index (2026-12-02 10:12 ET)
- [ ] AWS one-step run and catalog read back
- [ ] Learning → skill: INSTALL-SOURCE capture note, or "none"
