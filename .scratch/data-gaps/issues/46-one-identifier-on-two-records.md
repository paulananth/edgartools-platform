# One identifier sits on two golden records

Status: ready-for-agent

Hosted store, read only, 2026-12-26: values held by two or more live golden records of one entity type.

| Identifier | Values | What the records show |
|---|---|---|
| ISIN (Security) | 21 | every pair's names share a word; 13 pairs were made hours or days apart |
| LoanX (Security) | 60 | 59 pairs have one side keyed by the LoanX alone |
| SEDOL (Security) | 17 | 15 pairs have one side keyed by the SEDOL or the ISIN alone |
| CRD number (Company) | 1 | both records from N-CEN |

**ISIN, the cause.** An ISIN another Security holds is not added (operator, 2026-10-25). Only a join withheld it: a
Security already mastered that filed the ISIN in a later record, and two records of one batch, gained it unchecked.

**LoanX and SEDOL are another defect.** A value filed beside a CUSIP or an ISIN is stored and never matched, so a
Security keyed by the value alone and one keyed by a CUSIP can both hold it. Joining them is a new ruling.

## Parts

- [x] The values traced on the hosted store, counts only (2026-12-26 15:41 ET)
- [x] GoF consult: one function beside the existing withholding, no pattern (2026-12-26 15:41 ET)
- [x] An ISIN stays on one Security: `held_once` on its Identifier Contract; `tests/integration/test_filed_cusip_first_postgres.py`. Before the fix `test_two_cusips_filing_one_isin_in_one_batch_leave_it_on_one_security` (both held it) and `test_a_security_already_mastered_never_gains_an_isin_another_holds` (the Security already mastered showed the ISIN too) failed (2026-12-26 15:41 ET)
- [x] Review: decided at each write, never stored; counts only current records; a holder that stops stating it frees it:
  `test_an_isin_its_holder_stops_stating_goes_to_the_record_that_states_it`,
  `test_an_isin_refused_to_two_securities_reaches_one_once_its_holder_stops_stating_it`. A freed ISIN reaches the other
  Security at that Security's next record, not before (2026-12-26 15:47 ET)
- [ ] The 21 hosted pairs: each newer Security loses the ISIN at its next N-PORT record; the forced load is row 9 of ticket 43
- [ ] LoanX and SEDOL: a both-orders case, the maturity dates of the two sides counted, then the operator's ruling on
  whether a Security known only by one joins the single CUSIP or ISIN Security that states it
- [ ] The CRD number on two Companies traced
- [x] Learning → skill: security-master, "Hard stops" (an ISIN stays on one Security however it arrives) (2026-12-26 15:41 ET)
