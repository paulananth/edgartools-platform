# Rules and tables nothing reads go

Type: task
Status: resolved
Owner: claude
Blocked by: 28

## Question

What is built, stored or kept in the rules and read by nothing, and how does it go?

## Decisions

- The master lookup table goes, with its build and the name, listing and cross-reference searches of `bezalel context` (operator,
  2026-12-22: "Remove all of it (Recommended)"). It holds 9.4 GB on the hosted store, and no load, Gold view or question reads it.

## Parts

- [x] The lookup table, its build step in the finish, its searches and its two engine settings removed; an install drops the table and
  keeps the masters (`test_installing_again_drops_a_mastering_table_no_code_reads_and_keeps_the_masters`, failed first on the kept
  table; PostgreSQL and MySQL). A shown name keeps its one setting, `name_fields`. No target's identity moves: counted on the 122
  real targets against `main` (2026-12-22 11:55 ET)
- [x] On the hosted store, with no load running: the two lookup tables dropped by `mdm init` in 3 s, as the deployment login (2026-12-22 12:11 ET).
  Read back: the other 11 mastering tables hold the rows they held; the database went from 104.2 GB to 94.3 GB
- [x] Merged in #2946, ticket 30 (2026-12-22 13:03 ET). The GLEIF publication proof goes whole: `attest_publication` and `bezalel/mdm/publication.py`, its two qualification scripts, their
  tests, `publication.yaml` and the eight readings only they use (`level1-fields`, `level1-xml`, `relationships-*`,
  `reporting-exceptions-*`, 987 lines). No load calls it (its callers searched, 2026-12-22): only tests and those scripts do. The
  files alone cannot go: the code builds their names, and 44 engine tests fail without them (found in review)
- [x] Learning → skill: mdm-engineering, "Build a derived table only for a named reader", with what reads the rules (operator, 2026-12-22:
  "Only the source extract and merge process needs to read the" rules) (2026-12-22 12:21 ET)
