# Prospectuses hold one offering

Type: task
Status: open
Kind: missing data
Blocked by: 01

Missing data: never captured. Read on the hosted store as the catalog reader, 2026-12-20.

4,567 IPO filings are priced; one prospectus is loaded, with 22 underwriter rows. 732 registration offerings come from one capture, 547 with no price (a registration filed before pricing often states none, so part of that is right).
[The daily capture of main documents](../../source-parity/issues/31-daily-capture-of-filing-main-documents.md) decides the daily side; this ticket is the history.

**Question asked:** How many prospectus offerings are loaded, and how many IPO filings are priced? 1 and 4,567; AutoOntology gave the store's own count. How many registration offerings have no price at all? 547; AutoOntology gave the store's own count.

## Checklist

- [x] Scope decided and requests permitted: 424B4, 424B1 and 424B5 filings of the last two years, about 15K, never 424B2. Asked with those forms and figures (estimated from 529 daily indexes on this Mac), the operator answered "yes, use many lanes as possible" (2026-12-25 20:36 ET)
- [ ] Decided with source-parity 31: which prospectuses, and how far back (the operator's word on the requests)
- [ ] Captured and loaded; priced IPOs with a prospectus counted
- [ ] Registrations with no price read against a few filings: not stated, or missed by the reader
- [ ] Learning → skill
