# Losing the foreign-only tickers loses no evidence, and the OpenFIGI mastering pass is planned and proved small

Status: open
Priority: P2
Type: feature

Operator, 2026-12-07: "Need a new ticket to solve this: it costs about 115,000 foreign-only Securities their ticker and a new mastering
pass of the OpenFIGI feed." Follows ticket 15, whose fix (the OpenFIGI reading states `ticker`, and the issuer link, from the US
composite's ticker only; PR #2477) has this cost. Measured on the hosted stores, counts only: 130,316 `ticker` identifiers are held;
114,982 of them (88%) have no US listing of that ticker; 191 distinct such strings equal a US-listed Security's ticker; 201 foreign-only
Securities hold one of those strings and 174 of them carry an `ISSUED_BY` link to the US holder's issuer.

## What must stay true

- No evidence is lost: every listing's exchange and ticker is already kept in the Security's `details.listings` (and the venue lookup finds
  a Security by (exchange code, ticker)), so a home-market ticker stays findable without being an identifier.
- Nothing a rule, a Gold view or a source matches by `ticker` loses a case it needs.
- The OpenFIGI feed is mastered again once, on a plan, not by a full reload to find out.

## Parts

- [ ] **Who reads `ticker`, for a foreign-only Security.** List every consumer (merge rules `form4-security-ticker` and `ncen-class-ticker`, the Gold views and silver tables, the context command's `security <namespace>:<value>`, the venue lookup, any source that matches by ticker) and count, per consumer, the cases that matched a foreign-only Security's ticker. Expected: only the 227 Form 4 and the N-CEN collisions, all wrong matches. Evidence: a read-only count on the hosted stores.
- [ ] **A home-market ticker stays findable.** Prove on the real data that the venue lookup (exchange code, ticker) finds a foreign-only Security by its listing's ticker after the change, so nothing a person or an agent did with that ticker is lost. If the lookup misses a case, say which and why.
- [ ] **Identifiers a Security already holds.** A master keeps the `ticker` an earlier delivery stated. Find out whether mastering the corrected feed drops it, keeps a stale one, or needs a steward step (read the Merge Stage's handling of an identifier a re-delivered record no longer states, on a disposable store with a few real records first), and write the rule or the one-off cleanup that makes the masters match the corrected feed, with a test that fails before it.
- [ ] **The issuer links.** The 174 `ISSUED_BY` links from foreign-only Securities to US issuers end with the corrected feed: say how they are retired (ended by the pass, or removed), and prove it on a few real Securities.
- [ ] **The mastering pass, sized.** Measure which part of the OpenFIGI feed the change reaches (the 114,982 foreign-only identifiers and 201 colliding Securities, not the 15,334 US-listed), whether the Change Journal reprocesses only those files, the time and memory of a pass on a disposable store from captured files, and the cheapest proof (the seven wastes): a small real sample first, then the one hosted pass. State the estimate and the order with the N-PORT holdings reload.
- [ ] **Run it (needs the operator's word, with the reload):** master the OpenFIGI feed again on AWS and read back: the 227 Form 4 reviews bind to the one US-listed Security, N-CEN's ticker collisions clear, the foreign-only Securities no longer hold a US symbol, and the 174 false `ISSUED_BY` links are gone.
- [ ] Learning → skill: the line the pass changes in `skills/security-master/SKILL.md` or `skills/data-operations`, or none.
