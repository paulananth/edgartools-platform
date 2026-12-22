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

- [ ] The lookup table, its build step in the finish, its searches and its two engine settings removed; an install drops the table
- [ ] On the hosted store, with no load running: the two lookup tables dropped by `mdm init`, read back, the space recorded
- [ ] Rules files no target, product code or test names removed, each checked first
- [ ] Learning → skill
