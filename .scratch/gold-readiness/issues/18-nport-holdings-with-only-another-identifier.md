# N-PORT holdings that name a security only by another identifier find no Security

Status: open
Priority: P2
Type: task
Blocked by: none

## Question

Of 5,347,869 N-PORT holdings in the hosted silver, 973,834 carry no security key (the key is the CUSIP, else the ISIN), so
Gold gives them the unknown Security; the link's test counts only holdings that carry a key (99.65% of them resolve, against
0.99). Which of them name their security by another identifier the N-PORT Security contract already joins by (a SEDOL, a
LoanX), and should the holding's key take it?

## What is known

- Measured on the hosted silver as the reader, 2026-12-10, by unit: principal amount 706,063, contracts 201,957, other units
  41,365, shares 24,447 (and 2 with none). Payoff: long 720,468, not applicable 236,705, short 7,730, none 8,931.
- A contract (a derivative) or a repurchase agreement often has no security identifier at all: those are the unknown Security
  by nature. A loan or a foreign share often has only a LoanX or a SEDOL.

## Parts

- [ ] Count, from the captured N-PORT files on the machine (no request to SEC), the holdings with no CUSIP or ISIN by the
  other identifiers they name and by asset category
- [ ] If a share names an identifier the Security contract joins by: the holding's key takes it (configuration), proved on a
  disposable store; else the ticket records why they stay unknown
- [ ] Learning → skill: data-modeling (a holding's key and the identifiers its Security joins by)
