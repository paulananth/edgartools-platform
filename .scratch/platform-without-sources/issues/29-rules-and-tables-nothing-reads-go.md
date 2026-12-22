# Rules and tables nothing reads go

Type: task
Status: open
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
- [ ] On the hosted store, with no load running: the two lookup tables dropped by `mdm init`, read back, the space recorded
- [ ] Rules files no target, product code or test names removed, each checked first
- [ ] Learning → skill: mdm-engineering, "Build a derived table only for a named reader" (written with the removal)
