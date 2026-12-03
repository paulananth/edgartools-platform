# One ISO 4217 currency set replaces `nport-filed-currencies`

Type: task
Status: open
Blocked by:

## Question

`nport-filed-currencies` (80 codes) is a subset of ISO 4217 chosen by what N-PORT holdings filed, which fails test 5 of RDM spec 1.1 (no value taken from a data delivery). Replace it with one ISO 4217 currency set holding every current currency, authority ISO 4217 (its maintenance agency), and read the N-PORT use through a `code_set_usage` row. The OpenFIGI reading embeds the set's version 1 row for row, and a test pins that embedding.

Check made 2026-12-03 (2026-12-03 09:20 ET), read from the committed set: all 80 codes are three letters; 79 are current ISO 4217 codes by their names; `ZWD` is the withdrawn Zimbabwe dollar. No ISO list is on the machine (no package holds one), so the full list needs the request.

## Checklist

- [x] Operator's permission recorded ("I need your permission for it - approved", 2026-12-03 09:22 ET). One request: the maintenance agency's `list-one.xml` (published 2026-09-17); measured: 280 entries, 178 distinct codes, 3 entries without a code; all 79 of the set's current codes are in it with identical names; `ZWD` is not in it (withdrawn); 99 listed codes are not in the set
- [x] Scope ruled (2026-12-03 09:35 ET, operator: "Maintain country currency mapping"): all 178 codes, the testing and no-currency codes invalid, and the list's country-to-currency mapping is kept
- [ ] Finding (2026-12-03 09:38 ET): the one approved request, to the ISO 3166 page, was refused (HTTP 403, a bot challenge page); the page was not retried and no other source asked. A source for the country list needs the operator's choice and permission
- [x] Source for the country list (2026-12-03 09:45 ET, operator: "UN M49 country-code request ... Approved"): one request, the UN Statistics Division's M49 overview page; the page itself holds the table (Region, Sub-region, Intermediate Region, Country or Area, M49 code, ISO alpha-2 and alpha-3). Measured: 249 distinct ISO alpha-2 codes; the three region levels give the country set its hierarchy. Matching the ISO 4217 list's 280 country entries by name: 222 match as written; 58 do not (about 25 are the same country with a different wording, such as a trailing "(THE)", Korea, Russia, Taiwan, Tanzania; the rest are not countries: a monetary fund, the EU, a development bank group, the funds, metals, testing and no-currency codes), so the mapping needs a small checked alias list and the non-country entries stay on the currency only
- [x] Country code set `iso-3166-countries` version 1 built from the UN M49 page and published in the repo: 249 codes (248 countries, `AQ` without a region), 5 regions and 17 sub-regions as parents; `TW` is added and marked, since the UN list omits it (2026-12-03 10:54 ET)
- [x] Country-to-currency crosswalk: 246 countries carry 262 rows to 164 valid currency codes; `AQ`, `GS` and `PS` have none in the ISO list; the non-country entries (funds, the EU, a monetary fund, a bank group) stay on the currency set only (2026-12-03 10:54 ET)
- [x] `iso-4217-currencies` version 1 drafted, approved under the standing rule in the operator's words ("Complete 'tickets 37 and 38 replace them. The ISO 4217 and UN M49 files I fetched are measured but not turned into sets yet.'", 2026-12-03; it approves building both sets from the two measured files, 178 currency codes with `XTS` and `XXX` invalid, and the 249-code country set with its crosswalk) and published in a disposable RDM, bytes equal to each pin (2026-12-03 10:54 ET)
- [x] OpenFIGI's embedded currency table is the 176 valid codes of the new set, and its pinning test reads it (`test_the_currency_table_in_the_reading_is_the_published_code_set`); a ticker ending in a code the old 80 lacked now counts as a currency, which widens the listing currency rule (2026-12-03 10:54 ET)
- [ ] `code_set_usage` row for N-PORT's currency field (the set's usage names a silver column in general; N-PORT's own column row waits for its silver table)
- [x] `nport-filed-currencies` removed from the repository, its reload entry and the docs; `ZWD`, the withdrawn Zimbabwe dollar, goes with it (2026-12-03 10:54 ET)
- [x] Hosted RDM (2026-12-03 11:13 ET): `reload_rdm.py` added the two sets (each sha256 equal to its pin); `rdm retire nport-filed-currencies 1` run on the operator's word ("Shall I run rdm retire nport-filed-currencies on the hosted store? Yes"); the set now has no published version. The mirror carries the new rows at its next refresh
- [ ] Mirror read-back of the new rows (RDM `published_code` row counts equal in Snowflake) after the next refresh
- [x] Learning → skill: PROVIDERS.md rows for the two sets; security-master names the currency set (2026-12-03 10:54 ET)
