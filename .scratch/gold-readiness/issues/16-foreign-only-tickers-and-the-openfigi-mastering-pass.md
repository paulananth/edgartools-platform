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
under a key that cannot collide with a US symbol: the exchange and the ticker together. Measured on the hosted stores: 1,353,702
(exchange, ticker) pairs over all Security listings; 17,943 of them (1.3%) are held by more than one Security, which the key alone
would not fix, so the Securities sharing a pair are traced in this ticket (they may be one instrument held twice).

## What must stay true

- No evidence is lost: every listing's exchange and ticker is already kept in the Security's `details.listings` (and the venue lookup finds
  a Security by (exchange code, ticker)), so a home-market ticker stays findable without being an identifier.
- Nothing a rule, a Gold view or a source matches by `ticker` loses a case it needs.
- The OpenFIGI feed is mastered again once, on a plan, not by a full reload to find out.

## Parts

- [ ] **Who reads `ticker`, for a foreign-only Security** (what must be kept for each). List every consumer (merge rules `form4-security-ticker` and `ncen-class-ticker`, the Gold views and silver tables, the context command's `security <namespace>:<value>`, the venue lookup, any source that matches by ticker) and count, per consumer, the cases that matched a foreign-only Security's ticker. Expected: only the 227 Form 4 and the N-CEN collisions, all wrong matches. Evidence: a read-only count on the hosted stores.
- [x] **No foreign ticker is lost, and nothing is added to the contract** (2026-12-07 12:12 ET): tried first as an identifier beside `ticker` and refused by the rules change guard (a Dataset Contract's `identifiers` and `identifier_formats` are protected identity: "register a new source code"), and a cross-reference holds one value, not a list. The design already keeps every listing: each Security's `details.listings` holds every listing's exchange and ticker (1,353,702 distinct (exchange, ticker) pairs measured on the hosted stores, read-only), and the venue lookup (`detail_lookups` in `rules/mastering/engine-v1.yaml`: (exchange code, ticker) and (MIC, ticker) to the Security, lookup only) is built by `load_jobs.py --finish --lookups`. The OpenFIGI reading change of ticket 15 touches neither: a foreign listing's ticker leaves the `ticker` identifier and stays in the detail rows and the lookup.
- [ ] **Build the venue lookup on the hosted stores and prove it.** `mastering_lookup` holds 0 rows on the hosted store today (lookups are built only on request). Build it with the finish (`--finish --lookups`, needs the operator's word, since it writes the mastering store and re-derives every master), then read back: a foreign-only Security is found by its listing's (exchange code, ticker) and a US-listed one by both its US symbol and its exchange and ticker. Count what the lookup returns for the 17,943 pairs several Securities share (next part).
- [ ] **The 17,943 pairs held by several Securities.** For each (exchange, ticker) a few Securities share, read why (the same instrument under two CUSIPs or ISINs not yet merged, two share classes that write one ticker, or a reused ticker over time) and count each cause. Where it is one instrument held twice, that is a duplicate Security: write it up for mastering, never merge by the ticker.
- [ ] **Identifiers a Security already holds.** A master keeps the `ticker` an earlier delivery stated. Find out whether mastering the corrected feed drops it, keeps a stale one, or needs a steward step (read the Merge Stage's handling of an identifier a re-delivered record no longer states, on a disposable store with a few real records first), and write the rule or the one-off cleanup that makes the masters match the corrected feed, with a test that fails before it.
- [ ] **The issuer links.** The 174 `ISSUED_BY` links from foreign-only Securities to US issuers end with the corrected feed: say how they are retired (ended by the pass, or removed), and prove it on a few real Securities.
- [ ] **The mastering pass, sized.** Measure which part of the OpenFIGI feed the change reaches (the 114,982 foreign-only identifiers and 201 colliding Securities, not the 15,334 US-listed), whether the Change Journal reprocesses only those files, the time and memory of a pass on a disposable store from captured files, and the cheapest proof (the seven wastes): a small real sample first, then the one hosted pass. State the estimate and the order with the N-PORT holdings reload.
- [ ] **Run it (needs the operator's word, with the reload):** master the OpenFIGI feed again on AWS and read back: the 227 Form 4 reviews bind to the one US-listed Security, N-CEN's ticker collisions clear, the foreign-only Securities no longer hold a US symbol, and the 174 false `ISSUED_BY` links are gone.
- [ ] Learning → skill: the line the pass changes in `skills/security-master/SKILL.md` or `skills/data-operations`, or none.
