# The master store keeps JSON text in columns

Status: open

Operator, 2026-12-24: "we already said no json columns", "kiss design not acceptable which fool designed json colums".
Five tables of the `mdm` schema hold a `body` of JSON text: `golden_record`, `golden_record_role`, `source_record`,
`match_decision`, `deferred_record`. Ticket 31 (slow security names) is one effect.

The design: every fact a reader or the merge uses is a column, or a row of a child table where a record holds many. No
table holds a `body`. All five tables, not the golden record alone.

## Checklist

- [ ] What each of the five bodies holds, from the code that writes it: every key, one or many, and who reads it
- [ ] The tables and columns, one design for all five, shown to the operator before code
- [ ] The merge stage writes and reads them; the master views, Gold and the held-back report read columns
- [ ] Every existing store brought to the new tables
- [ ] Learning → skill: MASTER-FIELDS.md holds "no JSON text column" in place of its stored-text rule
