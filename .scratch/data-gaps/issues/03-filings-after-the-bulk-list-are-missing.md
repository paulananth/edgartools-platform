# Filings from July to November 2026 are missing

Type: task
Status: open
Kind: missing data
Blocked by: 01

Missing data: never captured. Read on the hosted store as the catalog reader, 2026-12-20.

The filing list comes from one bulk capture taken in mid 2026 and a few daily folders from 2026-11-30 to 2026-12-04. A company that filed between them and not again on those days has no filing from that time.

| | 2025 | 2026 |
|---|---|---|
| Quarterly reports listed, August | 3,970 | 1,425 |
| Quarterly reports listed, November | 3,922 | 1,409 |
| Insider filings listed, August | 21,222 | 11,346 |

3,338 companies that filed a 10-Q in April or May 2026 have none from July on. Every list built on the same capture has the hole: report filings, 13F filings, IPO filings, and the Company and person masters.

**Question asked:** How many insider ownership filings were filed in each month of 2026? AutoOntology gave the store's own count, from the filing list. The quarterly-report counts were computed on the store only.

## Checklist

- [x] The operator's word on the provider requests: one bulk submissions file and one bulk company facts file ("yes"); both downloaded once: `submissions.zip` 1,587,786,616 bytes and `companyfacts.zip` 1,432,752,181 bytes, each the size the SEC stated (2026-12-25 18:15 ET)
- [x] A downloaded bulk file is captured as a `named` folder that every company source loads (`test_a_bulk_file_is_captured_as_a_named_folder.py` failed first: `--zip` unknown, and five sources left the named folder out; each source's `inputs.yaml` states the folder itself, since that file has no way to share one) (2026-12-25 18:15 ET)
- [ ] Captured to the capture place and loaded
- [ ] August and November 2026 quarterly reports are within a tenth of 2025's, or the difference is explained
- [ ] The daily capture runs on [its schedule](../../source-parity/issues/33-capture-schedule-on-the-mac.md), so the hole does not return; [13F filing history](../../source-parity/issues/25-sec-thirteenf-filing-history.md) is the same gap before mid 2026
- [ ] ~~22 and 23 December 2026 daily company filings captured by daily requests~~ skipped: the bulk file holds their filing lists
  (4,208 and 5,138 filings dated those days); `sec.company`'s `capture.yaml` keeps the days as a known gap of the daily folders
- [ ] 24 December 2026 daily company filings: not captured, and no captured file holds that day. A SEC request, on the operator's
  word only
- [x] The bulk filing list is captured, no request sent: `sec.submissions.company/named-20261224`: 93,331 filers since 2026-07-01, individuals included, 0 with no file (2026-12-26 09:42 ET); its load is [on the load list](43-one-ordered-load-list.md)
- [ ] Learning → skill
