# 227 Form 4 securities wait in review because their symbol names two to four Securities

Status: open
Priority: P3
Type: research

Found while tracing the ownership-securities queue (gold-readiness data-quality guidance, 2026-12-07). `sec.ownership.security.v2` holds 227
records with two open reviews each, `binding_required` and `conflicting_identifiers`. Measured on the hosted stores, counts only. Gold is
not blocked (every Gold link test but the N-PORT holding passes).

## What the records are

Each states no identifier and no field: a Form 4 symbol (`ticker`) and the hash of the issuer and symbol (`issuer_symbol_id`), both
cross-references, lookup only. 72 distinct symbols.

## Root cause

The rule `form4-security-ticker` (rules/merge/kinds/security.yaml) finds the Security OpenFIGI gave the symbol: `on_no_match: wait`,
`on_several: review`. The symbol is held by more than one Security for all 227 records: 216 by two, 8 by three, 3 by four. A symbol alone
cannot choose among them (the rule's own comment: one ticker names several securities; a filing's issuer block states the issuer and the
symbol, not the security's title or exchange). So the record waits (`binding_required`) and the several-match goes to review
(`conflicting_identifiers`). The creating rule `form4-security-issuer-symbol` is behind it and is not reached.

## Why several Securities hold one symbol (root cause, measured)

The Security masters keep `ticker` as one flat identifier with no exchange, so one symbol string is held by every Security that lists under
it anywhere. The 227 records' 72 symbols are held by 150 Securities: 72 have a US composite listing of the symbol (exactly one per
symbol, 72 of 72) and 78 hold the same string only on non-US exchanges (India, Malaysia, Australia and others, by their exchange codes).
A Form 4 states the symbol of a US-listed issuer, so only the US-listed holder can be meant. The holders are different issuers by name
(60 symbols have two holders of one security type, 7 two types, 5 three or four holders), not duplicate Securities of one issuer. The
cause is the identifier's missing exchange, not duplicate Securities.

## Which narrowing is closer to the truth (measured 2026-12-07, hosted stores, counts only)

The record key carries the filing's issuer CIK (`[accession, issuer CIK, symbol]`), so both narrowings can be checked against it.

- **By US listing:** exactly one holder has a US composite listing of the symbol for all 227 records. Where the filing's issuer can be matched
  to a holder by name (218 of 227, all found as a Company by CIK), that holder is the US-listed one in 218 of 218; none points to a
  non-US holder. The other 9 match several holders by name (a company listed in two markets), and the US listing still decides them.
- **By issuer:** the Security-to-issuer link cannot decide. For all 227 records every holder of the symbol, the US-listed one and the
  foreign-only ones (241 foreign-only holders), carries an `ISSUED_BY` link to the filing's issuer: (2 of 2) for 216 records, (3 of 3) for 8
  and (4 of 4) for 3.
- **Why:** the OpenFIGI reading (`sources/openfigi/record.yaml`) sets a Security's `ticker` to the US composite's ticker, else the home
  composite's, else the only listing's, and derives `issuer_cik` (the `ISSUED_BY` link) from the SEC's ticker file by that string. So a
  foreign-only Security whose home ticker equals a US symbol takes the US issuer. Across the store, 201 foreign-only Securities hold a
  string a US-listed Security also holds, and 174 of them carry an `ISSUED_BY` link to that US holder's issuer.

So the US listing is the closer to truth, and the issuer path is polluted by the same cause: 174 `ISSUED_BY` links from foreign-only
Securities to US issuers are very likely false.

## Parts

- [x] Mechanism read on the real hosted data: all 227 records state a symbol held by 2 to 4 Securities (216, 8 and 3), 72 symbols. (2026-12-07)
- [x] Operator picked (b), narrow and never create ("B, no duplicates", 2026-12-07). (2026-12-07 10:26 ET)
- [x] The fix, as the operator accepted it ("Accept recommendation", 2026-12-07): the OpenFIGI reading states `ticker`, and derives the issuer link from it, from the US composite's ticker only (`sources/openfigi/record.yaml`); a ticker asked whose answer OpenFIGI found, with any number of listings and no US composite, carries no ticker; a Security listed on a US venue with no US composite loses its ticker (21 of the 114,899 foreign-only holders have a listing on a venue code starting with U, measured); no merge rule changed and nothing is created. Tests that failed before: the ISIN chain test (the Japanese composite's `EXH` was an identifier), the ticker-asked test (`('EXM', 'EXM') != ('EXM', None)`, and for an answer with two abroad listings `('EXN', 'EXN') != ('EXN', None)`, which the first form of the fallback, keyed on a single listing, missed) and the issuer test (now also asserting the SEC file's issuer for the US composite's ticker) (the home ticker `EXA` gave an `ISSUED_BY` link); 18 passed after, 139 related mdm and integration tests passed. (2026-12-07 11:05 ET)
- [ ] Master OpenFIGI again and read the result, planned in ticket 16 (needs the operator's word, with the reload; the fix is proved on the reading, not yet on the masters: whether mastering drops a `ticker` a master already holds is ticket 16's part 3): the 227 Form 4 reviews bind to the one US-listed Security, N-CEN's ticker collisions clear, about 115,000 foreign-only Securities lose their `ticker`, and the 174 `ISSUED_BY` links from foreign-only Securities to US issuers end.
- [x] Learning → skill (2026-12-07 11:05 ET): `skills/security-master/SKILL.md`, "Keys and identifiers" (the ticker is the US composite's alone).
