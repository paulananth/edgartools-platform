# The platform's own records are not in `silver`

Status: open

`silver` holds what the sources say. The records the platform keeps to do its work go to schemas of their own in the `data`
database (operator, 2026-12-23: "table_spec should be in a separate config scheme under data db", "changed_partition goes to
change journal schema or similar").

| Table | Schema |
|---|---|
| `table_spec`, and its view `table_context` | `config` |
| `changed_partition` | `silver_change_journal` (the Change Journal's own schema is in the `control` database, where a delivery cannot commit it with its rows) |

## Checklist

- [ ] `table_spec` and `table_context` in `config`: init, grants, adoption check, reset, hosted provisioning, readers, copies, tests
- [ ] `changed_partition` in `silver_change_journal` (a registered silver table today: its spec must be able to name its schema)
- [ ] The name `changed_partition`: `pending_recalculation` is proposed, not approved
- [ ] Hosted and shared local stores moved by the owner, no load running, row counts equal before and after
- [ ] AutoOntology synced: none of the three is read
- [ ] Learning → skill
