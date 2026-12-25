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

## Design, awaiting the operator

One rule: a fixed key is a column; a list or an open set of names is a child table, one value a row, `value` and
`value_type` (text, integer, decimal, boolean), a nested name written with dots (`address.city`), a list member with its
position. Every record's id is a hash of its content, so a record read back from the rows must hash the same.

| Table | Columns gained | Child tables |
|---|---|---|
| `golden_record` | none | `golden_record_field`: entity, field, rank (0 wins, the rest conflict), value, cleared, source, record key, record id, effective time |
| `golden_record_role` | role columns already there | `golden_record_role_field` |
| `source_record` | publication key, revision, schema version, mapping version, effective time, entity type | `_field` (with its operation), `_identifier` (matching or lookup only), `_relationship`, `_profile`, `_detail`, `_provenance` |
| `match_decision` | actor, reason, time | `match_decision_value` |
| `deferred_record` | publication key, record locator, schema version, probable entity type | `deferred_record_value` (the raw record and its provenance) |

Cost, not measured: these child tables hold tens of millions of rows, and a merge writes many rows where it writes one.
