# Daily prices on the Security master

Status: open

The operator asked for a daily price and a price master (2026-12-08). Prices are dated records linked to the Security
master, one per security, date and source, with one chosen price per security and date.

- [x] Free month-end price from fund filings: one local N-PORT quarter, one security, five month ends, every fund within 0.1% of the median; not compared with an exchange close (2026-12-08 21:23 ET)
- [x] Yahoo and Tiingo terms read with the operator's permission and recorded in the provider registry (2026-12-08 21:23 ET)
- [ ] Snowflake Marketplace price listing: read in a browser (its pages return no text to a fetch)
- [ ] The operator chooses the daily source
- [ ] Count the securities in the master that carry an identifier the source matches on
- [ ] Plan for approval (data-onboarding), before any code
- [ ] Learning → skill
