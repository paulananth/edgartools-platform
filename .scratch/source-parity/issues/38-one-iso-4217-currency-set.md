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
- [ ] A country code set (ISO 3166-1; shared with ticket 37's rates) approved and published, since the list names countries in words and the mapping needs codes; needs the operator's permission for that list's request
- [ ] The country-to-currency mapping as crosswalk rows from each country code to its currency code (the list's 280 country entries, 3 with no currency), so a country's currency is read from RDM
- [ ] New code set version drafted from that list with ISO's names, approved by the operator in their words, published
- [ ] `code_set_usage` row for N-PORT's currency field; OpenFIGI's embedded copy and its pinning test read the new set
- [ ] `nport-filed-currencies` retired once nothing reads it; `ZWD` question answered (kept invalid or dropped with the old set)
- [ ] Learning → skill: PROVIDERS.md row for the ISO 4217 list, or "none"
