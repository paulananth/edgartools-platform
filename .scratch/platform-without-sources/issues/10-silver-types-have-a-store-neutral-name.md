# The silver specs' types have a store-neutral name

Type: task
Status: open
Blocked by: none

## Question

The silver spec's logical types are checked and mapped by `spec.postgres_type` and its `POSTGRES` table
(`edgar_warehouse/silver_writer/spec.py`): a PostgreSQL name for a store-neutral job, found under the database-neutral
rule on the config-only-tables map. Give the check a store-neutral name and each store its own mapping, without changing
any table (each store's created tables compared before and after).

## Parts

- [ ] The logical types checked under a store-neutral name; one mapping per store; every store's tables unchanged
- [ ] Learning → skill: data-platform (a silver type maps once per store), or "none"
