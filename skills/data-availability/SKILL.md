---
name: data-availability
description: Checks whether the data someone asks about is held in MDM, RDM or Silver, by searching the stores' table and column names and definitions and reading whether they hold values. Use when asked "do we have X", "is X available" or "is X loaded", and before writing a question, a view or a ticket that needs X. A figure or a list is auto-ontology-product-query; what is missing across every table is data-gap-audit.
---

# Data availability

From a checkout, with `DATA_URL` set to a read-only login of the data store ([connection setup](../data-platform/CONNECTIONS.md)):

```sh
uv run --extra mdm python <this skill's folder>/scripts/data_available.py <words>...
```

A match holds every word, in its schema, table, column or definition. Add `--count` for rows and filled values;
it reads whole tables. The stores searched are the ones `infra/catalog-sources.json` names.

## Answer in three states, for each store

| The output | Say |
|---|---|
| A match with `held: true` | Held, with where and, with `--count`, how much |
| Matches, all `held: false` | Declared and empty: nothing is loaded for it |
| No match | No name or definition holds the words |

A store with no match is not yet a "no": the business word may differ from the name. Try the glossary's word
(`CONTEXT.md`), a shorter stem and the standard's own term before saying the platform does not hold it.

- **A code or a code list** is in RDM: a code set's view is named for it.
- **A type of golden record** (a company, a fund) is a row, not a table. Ask AutoOntology how many there are.
- **Held is not complete.** How much should be there is [data-gap-audit](../data-gap-audit/SKILL.md)'s question.
- **A held item with no load behind the question** (one period, one company) is a figure: ask
  [auto-ontology-product-query](../auto-ontology-product-query/SKILL.md).

## Handshake

Reads names, definitions and counts; changes nothing and prints no value. An empty or missing item goes to
[data-gap-audit](../data-gap-audit/SKILL.md) for its cause and ticket.
