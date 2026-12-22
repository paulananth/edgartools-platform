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
| Silver checks | 132 | 132 | one let nine zeros through although its name says otherwise |
| What a record is (steps) | 32 | 32 | none |
| Records set aside | 23 | 23 | six stopped the whole load where the contract says the record is set aside |
| Links | 22 | 22 | none |
| Matching rules | 44 | 44 | two did not join: the N-CEN adviser's CRD and the custodian's broker-dealer number (ticket 32) |
| Which source wins | 7 orders | 7 | none |

"Work" is after the fixes below. One matching rule is not active: `gleif-issuer-lei`.

- **A limit nothing reads:** `max_per_10k: 5` on the two ticker rules. The engine reads only the namespace of `identifier_cardinality@1`;
  several holders go to review because of `on_several`.
- **Conditions that change nothing:** `evidence_present@1` on the two OpenFIGI "not found" rules (the "found" rule before them decides).

## Parts

- [x] Cases for every active rule, answers written by hand: `tests/fixtures/rule-cases/finance.yaml` (2026-12-22 13:03 ET)
- [x] The exerciser runs them through the code a load runs, and switches each matching rule and condition off to see an answer change:
  `tests/contracts/test_rules_exercised_on_cases.py`, `tests/storage_adapters/test_rules_exercised.py` (PostgreSQL and MySQL) (2026-12-22 13:03 ET)
- [x] A record no filing dates is set aside with `missing_provisional_file_date`, as its contract says, and the load goes on: an assertion's
  reason sets its record aside (`test_nport_subfund_file_date.py`, which failed first with `SourceRejected: assertion_failed`). No loaded
  record had it (2026-12-22 13:16 ET)
- [x] The underwriter's CRD check flags nine zeros, as its name says; 0 of the 3,238 rows loaded hold them (2026-12-22 13:16 ET)
- [x] The two matching rules that did not join are fixed (ticket 32) (2026-12-22 13:03 ET)
- [x] Several sources together (operator, 2026-12-22: "Test merge rules using multiple sources", "Test security master too", "Add this to the
  skills"): 20 cases over the four kinds, 13 of them on Security, each merged in every order or in the order a ruling names. All give the
  written masters on PostgreSQL and MySQL. On the hosted store no CUSIP, ISIN, FIGI or ticker is held by two Securities (2026-12-22 13:28 ET)
- [x] A case states what its reading hands on: the exerciser refuses an identifier the source only quotes (2026-12-22 13:39 ET)
- [x] A Form 4 or fund class read before OpenFIGI answers creates its own Security, which the later answer does not join, as its rule says.
  On the hosted store 2 fund classes are split so, and no Form 4 security (counted 2026-12-22). OpenFIGI loads first (2026-12-22 13:39 ET)
- [x] An address many companies use: at 25 records it still matches a name, at 26 it does not (2026-12-22 13:28 ET)
- [ ] The operator decides: a record that names two Companies already held stays in review, or merges them. Within Companies, 8 are
  reached by 36 Form ADV filings that list a CIK another holds (28 of them wait), and 4 by an N-PORT registrant's LEI (counted 2026-12-22)
- [ ] The operator decides: `gleif-issuer-lei` is switched on or goes
- [ ] The limit and the two conditions that do nothing go from the rules files, at a time their sources are read again anyway
- [x] Learning → skill: exercise-rules (new, with "sources together"), security-master's "Proving a change", and mdm-engineering's line on who reads the rules in a load (2026-12-22 13:03 ET)
