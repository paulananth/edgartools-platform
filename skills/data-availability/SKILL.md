---
name: data-availability
description: Checks whether the data someone asks about is held in MDM, RDM or Silver, by searching the stores' table and column names and definitions and reading whether they hold values. Use when asked "do we have X", "is X available" or "is X loaded", and before writing a question, a view or a ticket that needs X. A figure or a list is auto-ontology-product-query; what is missing across every table is data-gap-audit.
---

# Data availability

From a checkout, with the data store's read-only duty file sourced ([connection setup](../data-platform/CONNECTIONS.md)):

```sh
uv run --extra mdm python <this skill's folder>/scripts/data_available.py <words>...
```

Each word matches the start of a word in a table's or column's name or definition. A column with no value can
take a full read; `--count` reads every match whole. The stores searched are the ones `infra/catalog-sources.json`
names: MDM is its master views and RDM its published code-set views.

## Answer for each store

| The output | Say |
|---|---|
| A match with `held: true` | Held, with where and, with `--count`, how much |
| Matches, all `held: false` | Declared and empty: nothing is loaded for it |
| A match with `held: null` | Not read: give the reason, and ask again with fewer words or later |
| No match | Not found by name. This is not yet a "no" |

A table held says it has rows, not that each column is filled: read its column matches.

**Only names and definitions are searched.** What a store keeps as a value in a row is not found: a golden
record's fields, an identifier type, a code list's title, a type of golden record. Before saying "we do not have
it", try the glossary's word (`CONTEXT.md`) and the standard's own term, then ask
[auto-ontology-product-query](../auto-ontology-product-query/SKILL.md), which reads the values. Where two meanings of a word remain, Claude asks which is meant through the built-in AskUserQuestion tool.

**Held is not complete.** How much should be there is [data-gap-audit](../data-gap-audit/SKILL.md)'s question.

## Handshake

Reads names, definitions and counts; changes nothing and prints no value. An empty or missing item goes to
[data-gap-audit](../data-gap-audit/SKILL.md) for its cause and ticket.
