# Insider transactions are a sample of the filings

Type: task
Status: open
Kind: missing data
Blocked by: 01

Missing data: never captured. Read on the hosted store as the catalog reader, 2026-12-20.

The filing list names 3,302,896 insider filings; 5,614 have their positions and transactions loaded, nearly all from August and September 2026. A question on insider buying is answered from that sample without saying so.

**Question asked:** How many insider ownership filings were filed in each month of 2026? AutoOntology gave the store's own count: almost all in August and September.

## Checklist

- [x] SEC requests for the 84 business days not yet held (August to November, and December 22 to 24, 2026) permitted: "approved 06, 09, 21" (operator), recorded (2026-12-25 20:36 ET)
- [ ] The operator decides how far back, and the capture: the provider's quarterly insider data sets or filing by filing
- [ ] Captured and loaded; filings listed and filings loaded agree for each quarter in the chosen range
- [ ] Until then the AutoOntology description of the insider tables says which months they hold
- [ ] 2026-11-30 is captured again: its folder holds a copy of each filing per company it names, so every load leaves it out
- [x] One stuck filing no longer stops its day (2026-12-22 12:07 ET). 34 of the 2026 days ended incomplete: 27 on a filing the SEC's server failed on for
  over three minutes, 7 on a listed filing the SEC has no file for (each asked again the next day: 27 answered, 7 gave 404). A failed filing is
  asked again after the others; a missing one is counted, as every other filing source does (`test_one_stuck_filing_does_not_stop_its_day.py`:
  4 of 5 failed first, `ValueError: A named document has no response body` and `Unanswered`)
- [x] An empty answer leaves its day open (2026-12-22 13:06 ET). It was counted as a filing the SEC does not have, and the day ended complete
  without it. Every request that gets one is asked again as after a server error, listings included, and still empty it leaves the day open
  (`test_a_capture_outlasts_a_passing_server_error.py`: 2 failed first, `assert b'' == b'{}'` and `DID NOT RAISE`)
- [ ] The 34 days are captured again
- [ ] Learning → skill
