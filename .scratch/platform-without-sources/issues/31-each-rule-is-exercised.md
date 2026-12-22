# Each rule is exercised on invented cases

Type: task
Status: open
Owner: claude

## Question

Does every rule do what it says (operator, 2026-12-22: "Can you exercise each rule if they are working as expected and write this as a skill")?

## Answer

| Rules | Active | Work | Found |
|---|---|---|---|
| Identifier types | 17 | 17 | none |
| Value fixes and master-record checks | 32 | 32 | none |
| Silver checks | 132 | 132 | none |
| What a record is (steps) | 32 | 32 | none |
| Records set aside | 11 | 11 | none |
| Links | 22 | 22 | none |
| Matching rules | 44 | 44 | two did not join until ticket 32: the N-CEN adviser's CRD and the custodian's broker-dealer number |
| Which source wins | 7 orders | 7 | none |

- **Not active:** `gleif-issuer-lei` is declared and never switched on.
- **A limit nothing reads:** `max_per_10k: 5` on the two ticker rules. The engine skips `identifier_cardinality@1` whole; several holders
  go to review because of `on_several`, whatever that condition says.
- **Conditions that change nothing:** `holds_no_other_identifier@1` (the engine always answers yes; its own conflict check sends the
  record to review) and `evidence_present@1` on the two OpenFIGI "not found" rules (the "found" rule before them already decides).

## Parts

- [x] Cases for every active rule, answers written by hand: `tests/fixtures/rule-cases/finance.yaml` (2026-12-22 13:03 ET)
- [x] The exerciser runs them through the code a load runs, and switches each matching rule and condition off to see an answer change:
  `tests/contracts/test_rules_exercised_on_cases.py`, `tests/storage_adapters/test_rules_exercised.py` (PostgreSQL and MySQL) (2026-12-22 13:03 ET)
- [x] The two matching rules that did not join are fixed (ticket 32) (2026-12-22 13:03 ET)
- [ ] The operator decides: `gleif-issuer-lei` is switched on or goes
- [ ] The limit and conditions that do nothing go from the rules files, at a time their sources are read again anyway
- [x] Learning → skill: exercise-rules (new), and mdm-engineering's line on who reads the rules in a load (2026-12-22 13:03 ET)
