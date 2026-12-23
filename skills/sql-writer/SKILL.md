---
name: sql-writer
description: Render SQL for the database named by a connection. Use SQLAlchemy or SQLGlot so each database a store runs on gets its own dialect. Use when a skill or command must create a table, a migration statement, or a query on more than one engine. Do not paste SQL into a skill.
---

# SQL writer

Work lean: check each step against [the seven wastes](../data-platform/SKILL.md#the-seven-wastes) and drop what adds no value.

This skill renders SQL. It does not store SQL. A skill that needs a statement
for more than one database calls this skill. The statement
is compiled for the connection's dialect and then run. It is not copied into
the skill text.

## Which library

Use the library that already matches the job.

| Job | Library | Why |
|---|---|---|
| Create or alter a table from a logical spec or a SQLAlchemy model | SQLAlchemy 2 `CreateTable` / `CreateIndex`, compiled with `engine.dialect` | One model, one compiler per dialect. PostgreSQL, MySQL, and SQL Server (the `mssql` dialect) are built in. |
| Restate one standard statement from one dialect into another | [SQLGlot](https://github.com/tobymao/sqlglot) `transpile` | Dialects include `postgres`, `mysql`, and `tsql`. A statement that does not parse is refused. |

Do not add a third SQL generator. Do not keep a handwritten `CREATE TABLE` for each engine in a skill, a ticket, or a prompt.

## Render a table

1. Build the table as a SQLAlchemy `Table`: column name, a generic type (`BigInteger` for a count, `Numeric` for a decimal, `String`, `DateTime`, `Boolean`, `JSON`), nullability, and the primary key.
2. Compile it on the engine that will run it:

```python
from sqlalchemy.schema import CreateTable

str(CreateTable(table).compile(dialect=engine.dialect))
```

3. Run that string on that same engine, inside the migration command. Do not print a connection string.

The logical types from a data-profiling silver spec map onto those generic types before compilation. The compiler chooses `BIGINT` or `bigint`, `NVARCHAR` or `text`, `JSON` or `jsonb`. The skill does not list those spellings.

## Translate a statement

```python
import sqlglot

sqlglot.transpile(statement, read="postgres", write=dialect)[0]
```

`dialect` is `mysql` or `tsql`. If transpile raises, the statement is not portable. Stop. Do not repair it by editing the text.

These are not portable, and SQLGlot must not be asked to carry them:

- `LANGUAGE plpgsql` function bodies
- PostgreSQL `jsonb` operators and `jsonb_array_elements`
- `LATERAL`, `unnest(...) WITH ORDINALITY`, advisory locks, `pg_catalog` checks
- partial indexes, `GIN`, and `plan_cache_mode`

A migration holding these constructs belongs to a store module. For MDM, follow
[database-neutral merge logic](../mdm-engineering/SKILL.md#database-agnostic-merge-logic): merge computation stays in
the shared Rust and Python engine. Copying PostgreSQL functions or keeping a second database's merge algorithm is not
a translation.

Run compiled DDL through the owning migration or silver-registration path so
its checksums, registry and restricted grants remain authoritative. A table
created on its own is not an initialized store or a registered silver table.
Report the missing implementation until that complete path works.

## Engines

| Connection scheme | SQLAlchemy dialect | SQLGlot write |
|---|---|---|
| `postgresql` | `postgresql` | `postgres` |
| `mysql` | `mysql` | `mysql` |
| `mssql` | `mssql` | `tsql` |

The platform's stores run on PostgreSQL.

## What this skill does not do

This skill renders SQL. Apply it only through the owner named in [Apply store DDL](../data-platform/STORES.md#apply-store-ddl). Report statements the library cannot compile; never print a password.
