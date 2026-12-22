# An LEI that fund filings state

Type: task
Status: open
Owner: unassigned

## Question

Ticket 33 merges an adviser and its LEI's Company from Form ADV. Two cases of fund filings stay open.

## Parts

- [ ] N-CEN's advisers: about 151 that Form ADV does not list state an LEI. The operator decides whether they get the same rule
- [ ] N-CEN's registrants: 168 pairs agree by LEI and name; 132 differ, mostly an insurer's separate account stating the insurer's LEI. The
  operator decides whether they get the rule, and whether the 132 go to a steward
- [ ] A new trust that files its adviser's LEI as its own joins the Company holding that LEI when the Company has no CIK (rule
  `nport-registrant-lei`). Count the cases, then decide whether that rule needs an agreeing name
- [ ] Learning → skill
