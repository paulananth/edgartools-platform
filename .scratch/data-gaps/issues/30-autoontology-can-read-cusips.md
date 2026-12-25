# AutoOntology's login can read CUSIPs, and an answer showed them

Status: resolved

Operator: "cusip can be stored but can't be exposed". Found grading AutoOntology (2026-12-24): when the lookup of
security names passed the chat's time limit, one answer listed the securities by CUSIP instead. The master views mask a
CUSIP; the silver holding tables, which the same login reads, do not.

## Checklist

- [x] List every column the AutoOntology login reads that holds a CUSIP (hosted store, check-digit test on samples: 13F holding
  `cusip`, N-PORT holding `security_key`, master binding `source_key` of security sources, two unit-trust holding tables) (2026-12-24 22:04 ET)
- [x] Keep those columns from that login, without losing the joins that answers need: five views in `silver_shown`, holdings join
  their Securities through the master views; queries and the feed name the views (contract and reader tests) (2026-12-24 22:04 ET)
- [x] An answer asking for a CUSIP gets none, shown by a test: the login is refused the column through the table and finds it in no
  view (tests/integration/test_autoontology_reader.py) (2026-12-24 22:04 ET)
- [x] Provision and sync the hosted reader, verify, compile, feed, apply: 120 tables confirmed, 67 leftover terms removed,
  definitions fed, 50 joins, nothing missing (2026-12-24 23:09 ET)
- [x] Run every changed reference query as the reader, scan every column it reads for CUSIPs, and ask one question for a
  CUSIP: 219 declared queries, none refused; 975 text columns, up to 200K rows each, no column of CUSIPs; the question
  for five CUSIPs answered five masks (2026-12-24 23:09 ET)
- [x] Meaning: a holding with no Security (931 of 11.9KK 13F holdings) counts as its own security in two declared queries
  (filing and line, never the CUSIP) (2026-12-24 22:10 ET)
- [x] Learning → skill: auto-ontology, "Source scope and repeatable sync": what `withheld` and `shown` do (2026-12-24 22:04 ET)
