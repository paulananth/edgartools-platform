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

- [x] **Who reads `ticker`, for a foreign-only Security** (2026-12-07 12:52 ET, read in the rules, sources and silver specs): the identifier is read by two merge rules, `form4-security-ticker` and `ncen-class-ticker`, and by two silver links, `sec.registration` and `sec.prospectus` `offering.ticker` (a Security "found by it once exactly one Security holds it as its ticker"). All four look up a US-listed security's US symbol, so a foreign-only holder was only ever a wrong or ambiguous match; the US-only `ticker` makes each lookup likelier to find exactly one. Nothing a Gold view or another source reads is lost.
- [x] **No foreign ticker is lost, and nothing is added to the contract** (2026-12-07 12:12 ET): tried first as an identifier beside `ticker` and refused by the rules change guard (a Dataset Contract's `identifiers` and `identifier_formats` are protected identity: "register a new source code"), and a cross-reference holds one value, not a list. The design already keeps every listing: each Security's `details.listings` holds every listing's exchange and ticker (1,353,702 distinct (exchange, ticker) pairs measured on the hosted stores, read-only), and the venue lookup (`detail_lookups` in `rules/mastering/engine-v1.yaml`: (exchange code, ticker) and (MIC, ticker) to the Security, lookup only) is built by `load_jobs.py --finish --lookups`. The OpenFIGI reading change of ticket 15 touches neither: a foreign listing's ticker leaves the `ticker` identifier and stays in the detail rows and the lookup.
- [ ] **Build the venue lookup on the hosted stores and prove it.** `mastering_lookup` holds 0 rows on the hosted store today (lookups are built only on request). Build it with the finish (`--finish --lookups`, needs the operator's word, since it writes the mastering store and re-derives every master), then read back: a foreign-only Security is found by its listing's (exchange code, ticker) and a US-listed one by both its US symbol and its exchange and ticker. Count what the lookup returns for the 17,943 pairs several Securities share (next part).
- [x] **The 17,943 pairs held by several Securities** (2026-12-07 12:52 ET, read-only on the hosted stores): 17,938 are listings with no exchange code (280,440 such pairs, up to 39 Securities each); of the 1,073,262 pairs with an exchange code, 5 are held by two Securities each, on venue labels of bond trading (a regional exchange label and TRACE): in 4 of the 5 the two Securities state one issuer name and different CUSIPs and listing FIGIs, so two instruments of one issuer, not a duplicate; in the fifth the issuer names differ. No Security is shown to be held twice.
- [x] **Identifiers a Security already holds** (2026-12-07 12:52 ET, real PG16, `tests/integration/test_openfigi_security.py`): re-delivered as a later revision without its ticker, a Security stops holding it and keeps its ISIN and its composite cross-reference (the test passes). The same revision with the corrected content is refused by the Stage ("Source native revision has contradictory publications") and the master keeps what it held, so the reload is given a revision above the last load's (`load --revision N`, as the data-operations skill says); no cleanup rule is needed. Both are tests now.
- [ ] **The issuer links.** The 174 `ISSUED_BY` links from foreign-only Securities to US issuers end with the corrected feed: say how they are retired (ended by the pass, or removed), and prove it on a few real Securities.
- [x] **The mastering pass, sized** (2026-12-07 12:52 ET; read-only counts on the hosted stores and the shipped load jobs file; the time is an estimate, not a measurement of this change): the reading changed, so every OpenFIGI file is read again, not only the changed answers. The stage holds 771,819 OpenFIGI records (387,607 asked by ISIN, 383,612 by CUSIP, 600 by ticker) at revisions 0 to 2, so the reload is given `--revision 3` or higher. The subpipelines are `openfigi-answers` (4 workers, a 420-minute budget, 111 minutes of chain measured in the first full load), `openfigi-tickers` and `openfigi-registration-tickers`; the ones that wait on them and clear are `ownership` (454 open reviews, 227 records) and `ncen-class` (38, 19 records), then the finish (links and `master_binding`, about 3 minutes). Estimate on AWS: about two to three hours. The content that changes is the foreign-only tickers (114,899 identifiers) and their issuer links; the 15,416 US-composite tickers do not change.
- **Deploy first, in this order:** (1) an image of a main commit holding the reading change in ECR (`publish_image.py <commit>`, then `aws-image.sh <commit>`); (2) `rules deploy` of that commit's policy: the `ticker` authority text changed, so its digest differs from the deployed one (`d28ce038...` against `8532852b...` at the time of writing, and it moves with every rules change), and a load of an image whose policy is not deployed stops; (3) `load_jobs.py --plan` for the three subpipelines (changes nothing, prints what would load), then the run. Cheapest proof first: the reading, the re-delivery and the issuer link are already tests on the real chain with invented answers; the real-data proof is the run itself, read back by counts.
- [ ] **Run it (needs the operator's word, with the reload):** master the OpenFIGI feed again on AWS and read back: the 227 Form 4 reviews bind to the one US-listed Security, N-CEN's ticker collisions clear, the foreign-only Securities no longer hold a US symbol, and the 174 false `ISSUED_BY` links are gone.
- [ ] Learning → skill: the line the pass changes in `skills/security-master/SKILL.md` or `skills/data-operations`, or none.
