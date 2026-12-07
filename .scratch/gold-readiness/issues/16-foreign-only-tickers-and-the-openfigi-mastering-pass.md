# Losing the foreign-only tickers loses no evidence, and the OpenFIGI mastering pass is planned and proved small

Status: open
Priority: P2
Type: feature

Operator, 2026-12-07: "Need a new ticket to solve this: it costs about 115,000 foreign-only Securities their ticker and a new mastering
pass of the OpenFIGI feed." Follows ticket 15, whose fix (the OpenFIGI reading states `ticker`, and the issuer link, from the US
composite's ticker only; PR #2477) has this cost. Measured on the hosted stores, counts only: 130,316 `ticker` identifiers are held;
114,982 of them (88%) have no US listing of that ticker; 191 distinct such strings equal a US-listed Security's ticker; 201 foreign-only
Securities hold one of those strings and 174 of them carry an `ISSUED_BY` link to the US holder's issuer.

## Operator ruling (2026-12-07): "I don't want duplicates, I don't want to lose it, they are unique"

No foreign ticker is lost and no Security is duplicated. The US-only `ticker` of ticket 15 stays; each listing's ticker is kept besides it
under a key that cannot collide with a US symbol: the exchange and the ticker together. Measured on the hosted stores (read-only, counts
only): 1,353,702 distinct (exchange, ticker) pairs over all Security listings. The 17,943 held by more than one Security are almost
all listings with no exchange code (17,938 pairs: a bond's or a note's description, which no key can make unique); of the 1,073,262
pairs that have an exchange code only 5 are held by two Securities, so the exchange and ticker together are unique but for those 5.

## What must stay true

- No evidence is lost: every listing's exchange and ticker is already kept in the Security's `details.listings` (and the venue lookup finds
  a Security by (exchange code, ticker)), so a home-market ticker stays findable without being an identifier.
- Nothing a rule, a Gold view or a source matches by `ticker` loses a case it needs.
- The OpenFIGI feed is mastered again once, on a plan, not by a full reload to find out.

## Parts

- [x] **Who reads `ticker`, for a foreign-only Security** (2026-12-07 12:15 ET, read in the rules, sources and silver specs): the identifier is read by two merge rules, `form4-security-ticker` and `ncen-class-ticker`, and by two silver links, `sec.registration` and `sec.prospectus` `offering.ticker` (a Security "found by it once exactly one Security holds it as its ticker"). All four look up a US-listed security's US symbol, so a foreign-only holder was only ever a wrong or ambiguous match; the US-only `ticker` makes each lookup likelier to find exactly one. Nothing a Gold view or another source reads is lost.
- [ ] **Every listing's ticker is kept as a unique key.** The OpenFIGI reading states, for each listing, an identifier of the exchange and the ticker together (one namespace for all listings, lookup only, a Security may hold many), beside the US composite's `ticker`; the Security contract names it, no merge rule matches by it, and nothing is dropped from `details.listings`. A test on the real chain: a foreign-only listing keeps its ticker under its exchange and no longer under `ticker`; a US listing keeps both. Find a Security by it through the context command.
- [x] **The 17,943 pairs held by several Securities** (2026-12-07 12:17 ET, read-only on the hosted stores): 17,938 are listings with no exchange code (280,440 such pairs, 17,938 of them shared, up to 39 Securities); of the 1,073,262 pairs with an exchange code, 5 are held by two Securities each, on venue labels of bond trading (a regional exchange label and TRACE): in 4 of the 5 the two Securities state one issuer name and different CUSIPs and listing FIGIs, so two instruments of one issuer, not a duplicate; in the fifth the issuer names differ. No Security is shown to be held twice.
- [x] **Identifiers a Security already holds** (2026-12-07 12:15 ET, real PG16, `tests/integration/test_openfigi_security.py`): re-delivered as a later revision without its ticker, a Security stops holding it and keeps its ISIN and its composite cross-reference (the test passes). The same revision with the corrected content is refused by the Stage ("Source native revision has contradictory publications") and the master keeps what it held, so the reload is given a revision above the last load's (`load --revision N`, as the data-operations skill says); no cleanup rule is needed. Both are tests now.
- [ ] **The issuer links.** The 174 `ISSUED_BY` links from foreign-only Securities to US issuers end with the corrected feed: say how they are retired (ended by the pass, or removed), and prove it on a few real Securities.
- [ ] **The mastering pass, sized.** Measure which part of the OpenFIGI feed the change reaches (the 114,982 foreign-only identifiers and 201 colliding Securities, not the 15,334 US-listed), whether the Change Journal reprocesses only those files, the time and memory of a pass on a disposable store from captured files, and the cheapest proof (the seven wastes): a small real sample first, then the one hosted pass. State the estimate and the order with the N-PORT holdings reload.
- [ ] **Run it (needs the operator's word, with the reload):** master the OpenFIGI feed again on AWS and read back: the 227 Form 4 reviews bind to the one US-listed Security, N-CEN's ticker collisions clear, the foreign-only Securities no longer hold a US symbol, and the 174 false `ISSUED_BY` links are gone.
- [ ] Learning → skill: the line the pass changes in `skills/security-master/SKILL.md` or `skills/data-operations`, or none.
