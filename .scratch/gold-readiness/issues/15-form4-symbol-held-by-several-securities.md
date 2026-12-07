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

## Parts

- [x] Mechanism read on the real hosted data: all 227 records state a symbol held by 2 to 4 Securities (216, 8 and 3), 72 symbols. (2026-12-07)
- [ ] Decide, with the operator, what the symbol should do when several Securities hold it. Options: (a) stay in review for a steward (small and bounded: 227 records, 72 symbols; recommended); (b) narrow by the filing's issuer, binding where exactly one of the Securities holding the symbol is the issuer's (needs the Form 4 issuer on the record and a way for the rule to compare it with a Security's issuer; read whether the rules language can say it first); (c) create by issuer and symbol when several hold it (it would make a second Security beside OpenFIGI's, so not recommended).
- [ ] Learning → skill: the line the decision changes in `skills/security-master/SKILL.md`, or none.
