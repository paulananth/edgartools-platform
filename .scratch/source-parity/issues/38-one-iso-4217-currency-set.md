# One ISO 4217 currency set replaces `nport-filed-currencies`

Type: task
Status: open
Blocked by:

## Question

`nport-filed-currencies` (80 codes) is a subset of ISO 4217 chosen by what N-PORT holdings filed, which fails test 5 of RDM spec 1.1 (no value taken from a data delivery). Replace it with one ISO 4217 currency set holding every current currency, authority ISO 4217 (its maintenance agency), and read the N-PORT use through a `code_set_usage` row. The OpenFIGI reading embeds the set's version 1 row for row, and a test pins that embedding.

Check made 2026-12-03 (2026-12-03 09:20 ET), read from the committed set: all 80 codes are three letters; 79 are current ISO 4217 codes by their names; `ZWD` is the withdrawn Zimbabwe dollar. No ISO list is on the machine (no package holds one), so the full list needs the request.

## Checklist

- [x] Operator's permission recorded ("I need your permission for it - approved", 2026-12-03 09:22 ET). One request: the maintenance agency's `list-one.xml` (published 2026-09-17); measured: 280 entries, 178 distinct codes, 3 entries without a code; all 79 of the set's current codes are in it with identical names; `ZWD` is not in it (withdrawn); 99 listed codes are not in the set
- [ ] New code set version drafted from that list with ISO's names, approved by the operator in their words, published
- [ ] `code_set_usage` row for N-PORT's currency field; OpenFIGI's embedded copy and its pinning test read the new set
- [ ] `nport-filed-currencies` retired once nothing reads it; `ZWD` question answered (kept invalid or dropped with the old set)
- [ ] Learning → skill: PROVIDERS.md row for the ISO 4217 list, or "none"
